"""Private ComfyUI worker. Run only in the configured ComfyUI Python environment."""

import base64
import gc
import io
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
import traceback


def _offline(event, args):
    if event in {"socket.connect", "socket.sendto", "socket.getaddrinfo"}:
        address = args[0] if event == "socket.getaddrinfo" else args[1]
        host = address[0] if isinstance(address, tuple) else address
        if host not in ("localhost", "::1", "127.0.0.1", None):
            raise PermissionError("PictLark runs offline")


def _private_writes(root):
    """Limit Python-side cache writes to the private worker directory."""
    def guard(event, args):
        if event == "open":
            if not args[2] & (os.O_CREAT | os.O_WRONLY | os.O_RDWR | os.O_TRUNC | os.O_APPEND):
                return
            paths = args[:1]
        elif event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.utime", "os.truncate"}:
            paths = args[:1]
        elif event in {"os.rename", "os.link", "os.symlink"}:
            paths = args[:2]
        else:
            return
        for name in paths:
            if isinstance(name, (str, bytes)) and os.fsdecode(name) != os.devnull:
                if not Path(os.fsdecode(name)).resolve().is_relative_to(root):
                    raise PermissionError("Worker writes must stay in its private directory")
    return guard


def _read(fd, active):
    retries = 0
    while True:
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            retries += 1
            delay = 0 if retries <= 128 else 0.001
            time.sleep(delay if active else 0.08)
            continue
        if not chunk:
            raise EOFError
        return chunk


def _requests(fd):
    """Parse headers separately from pixels; RGB bytes may include newlines."""
    max_header = 128 * 1024
    pending = bytearray()
    while True:
        while b"\n" not in pending:
            if len(pending) > max_header:
                raise ValueError("Oversized worker header")
            pending.extend(_read(fd, bool(pending)))
        line, _, pending = pending.partition(b"\n")
        if len(line) > max_header:
            raise ValueError("Oversized worker header")
        job = json.loads(line)
        if not isinstance(job, dict) or "reference" in job:
            raise ValueError("Only binary reference data is supported")
        if "denoise" in job:
            width, height, strength = job.get("width"), job.get("height"), job["denoise"]
            if (type(width) is not int or type(height) is not int or not 16 <= width <= 1536
                    or not 16 <= height <= 1536 or width * height > 1024**2
                    or type(strength) not in (float, int) or not 0.10 <= strength <= 1):
                raise ValueError("Invalid reference frame")
            size = width * height * 3
            while len(pending) < size:
                pending.extend(_read(fd, True))
            # Only one render is in flight. Hand ownership of the buffer to
            # torch.frombuffer without copying a complete frame.
            if len(pending) == size:
                job["reference"], pending = pending, bytearray()
            else:
                job["reference"], pending = pending[:size], pending[size:]
        yield job
        del job


def _receive(jobs):
    # Closing the app's pipe also stops inference behind a Windows venv launcher.
    # Never block an fd lock while NumPy's Windows DLLs initialize.
    try:
        fd = sys.stdin.fileno()
        os.set_blocking(fd, False)
        for job in _requests(fd):
            jobs.put(job)
            del job
    finally:
        os._exit(0)


def _run():
    output = sys.stdout
    sys.stdout = sys.stderr  # keep library messages out of the protocol

    def send(**fields):
        print(json.dumps(fields), file=output, flush=True)

    def progress(value, text):
        send(progress=value, text=text)

    def step(current, total, *_args, **_kwargs):
        if total:
            progress(18 + int(74 * current / total), f"正在绘制 {current}/{total}")

    jobs = queue.Queue()
    threading.Thread(target=_receive, args=(jobs,), daemon=True).start()
    sys.addaudithook(_offline)
    sys.addaudithook(_private_writes(Path.cwd().resolve()))
    # -I omits the script directory; import our isolated adapter before ComfyUI.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from pictlark import workflows
    sys.path.pop(0)
    sys.path.insert(0, sys.argv[1])
    low_vram = sys.argv[2] == "low"
    sys.argv = [sys.argv[0]]
    try:
        progress(3, "正在启动本地绘图引擎")
        from comfy.cli_args import args

        args.base_directory = str(Path.cwd())
        args.disable_all_custom_nodes = True
        args.offline = True
        args.disable_dynamic_vram = True
        args.lowvram = low_vram
        args.cpu_vae = low_vram

        import torch
        import nodes
        import comfy.model_management
        import comfy.sd
        import comfy.utils
        from PIL import Image

        workflow = None
        with torch.inference_mode():
            while True:
                job = jobs.get()
                if "reference" in job and not hasattr(nodes, "VAEEncode"):
                    raise workflows.MissingNodes("VAEEncode")
                if workflow is None or workflow.key != workflows.model_key(job):
                    progress(8, "正在加载本地模型")
                    if workflow is not None:
                        del workflow
                        comfy.model_management.unload_all_models()
                        gc.collect()
                    workflow = workflows.Workflow(job, nodes, comfy.sd, comfy.utils)

                latent = None
                if "reference" in job:
                    progress(11, "正在编码参考图")
                    rgb = torch.frombuffer(job.pop("reference"), dtype=torch.uint8)
                    pixels = rgb.reshape(1, job["height"], job["width"], 3).float().div_(255)
                    del rgb
                    latent = workflow.encode_reference(job, pixels)
                    del pixels
                progress(14, "正在理解提示词")
                comfy.utils.set_progress_bar_global_hook(step)
                try:
                    samples = workflow.sample(job, latent)
                    del latent
                finally:
                    comfy.utils.set_progress_bar_global_hook(None)
                progress(94, "正在解码图像")
                image = nodes.VAEDecode().decode(workflow.vae, samples)[0][0]
                rgb = (image.float().cpu().clamp(0, 1) * 255).round().byte().numpy()
                del samples, image
                with io.BytesIO() as png:
                    Image.fromarray(rgb).save(png, format="PNG", compress_level=4)
                    send(png=base64.b64encode(png.getvalue()).decode("ascii"))
                del rgb
    except Exception as exc:
        traceback.print_exc()
        if isinstance(exc, workflows.MissingNodes):
            send(error="missing_nodes")
        elif isinstance(exc, MemoryError) or "out of memory" in str(exc).lower():
            send(error="out of memory")
        elif isinstance(exc, workflows.ReferenceEncodingError):
            send(error="reference_encoding")
        else:
            send(error="generation_failed")
        os._exit(1)


if __name__ == "__main__":
    _run()
