"""Private ComfyUI worker. Run only in the configured ComfyUI Python environment."""

import base64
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


def _receive(jobs):
    # Closing the app's pipe also stops inference behind a Windows venv launcher.
    # Never block an fd lock while NumPy's Windows DLLs initialize.
    try:
        fd = sys.stdin.fileno()
        os.set_blocking(fd, False)
        pending = bytearray()
        while True:
            try:
                chunk = os.read(fd, 65536)
            except BlockingIOError:
                time.sleep(0.08)
                continue
            if not chunk:
                return
            pending.extend(chunk)
            while b"\n" in pending:
                line, _, pending = pending.partition(b"\n")
                jobs.put(json.loads(line))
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

        loaded = None
        with torch.inference_mode():
            while True:
                job = jobs.get()
                path = job["checkpoint"]
                if loaded != path:
                    progress(8, "正在加载本地模型")
                    if loaded:
                        del model, clip, vae
                        comfy.model_management.unload_all_models()
                    model, clip, vae = comfy.sd.load_checkpoint_guess_config(
                        path, output_vae=True, output_clip=True, embedding_directory=[]
                    )[:3]
                    loaded = path

                progress(14, "正在理解提示词")
                encode = nodes.CLIPTextEncode().encode
                positive = encode(clip, job["prompt"])[0]
                negative = encode(clip, job["negative"])[0]
                latent = nodes.EmptyLatentImage().generate(job["width"], job["height"])[0]
                comfy.utils.set_progress_bar_global_hook(step)
                samples = nodes.common_ksampler(
                    model, job["seed"], job["steps"], job["cfg"],
                    "dpmpp_2m", "karras", positive, negative, latent,
                )[0]
                comfy.utils.set_progress_bar_global_hook(None)
                progress(94, "正在解码图像")
                image = nodes.VAEDecode().decode(vae, samples)[0][0]
                rgb = (image.float().cpu().clamp(0, 1) * 255).round().byte().numpy()
                del samples, latent, image, positive, negative
                with io.BytesIO() as png:
                    Image.fromarray(rgb).save(png, format="PNG", compress_level=4)
                    send(png=base64.b64encode(png.getvalue()).decode("ascii"))
    except Exception as exc:
        traceback.print_exc()
        send(error=f"{type(exc).__name__}: {exc}")
        os._exit(1)


if __name__ == "__main__":
    _run()
