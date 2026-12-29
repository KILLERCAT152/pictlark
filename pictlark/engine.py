"""Local image generation over private pipes to a ComfyUI Python process."""

from __future__ import annotations

import base64
from collections.abc import Callable
import json
import os
from pathlib import Path
import queue
import struct
import subprocess
import threading
import time

from .profiles import PROFILES
from .reference import INVALID as _INVALID_REFERENCE, MAX_PIXELS


_WORKER = Path(__file__).resolve().with_name("engine_worker.py")
_IDLE_SECONDS = 90
_STALL_SECONDS = 300
_MISMATCH = "模型组件不匹配，请检查架构、文本编码器和 VAE。"
_STALLED = "本地绘图引擎长时间无响应，请查看 engine.log。"


def _send(stream, job, reference, cancel):
    """One JSON line, followed by exactly width*height*3 raw bytes for img2img."""
    # A Windows anonymous pipe can fill after only 4 KiB. Use the unbuffered
    # writer in nonblocking mode so even a hung child cannot trap cancellation.
    writer = stream.raw
    os.set_blocking(writer.fileno(), False)
    deadline = time.monotonic() + _STALL_SECONDS
    for block in ((json.dumps(job) + "\n").encode(), reference):
        if block is None:
            continue
        rest = memoryview(block)
        retries = 0
        while rest:
            if cancel.is_set():
                raise RuntimeError("已取消生成。")
            try:
                sent = writer.write(rest)
            except BlockingIOError:
                sent = None
            if sent:
                rest = rest[sent:]
                retries = 0
            elif time.monotonic() >= deadline:
                raise RuntimeError(_STALLED)
            else:
                # Yield to the reader before resorting to timed polling.
                retries += 1
                time.sleep(0 if retries <= 128 else 0.001)


def _messages(stream, events):
    try:
        with stream:
            for line in stream:
                try:
                    message = json.loads(line)
                except ValueError:
                    continue  # native modules can write directly to stdout
                if isinstance(message, dict):
                    events.put(message)
    finally:
        events.put(None)


def _environment(root: Path) -> dict[str, str]:
    cache = root / "cache"
    temp = str(root / "temp")
    for directory in ("input", "output", "temp", "user", "cache"):
        (root / directory).mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for key in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):
        env.pop(key, None)
    env.update(
        TEMP=temp, TMP=temp, TMPDIR=temp,
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
        HF_HOME=str(cache / "hf"), TORCH_HOME=str(cache / "torch"),
        XDG_CACHE_HOME=str(cache), CUDA_CACHE_PATH=str(cache / "cuda"),
        TRITON_CACHE_DIR=str(cache / "triton"), TORCHINDUCTOR_CACHE_DIR=str(cache / "inductor"),
        MPLCONFIGDIR=str(cache / "mpl"), NUMBA_CACHE_DIR=str(cache / "numba"),
        PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
    )
    return env


class Engine:
    """Serialize renders, reuse a model between calls and release it after idle."""

    def __init__(self, runtime: Path, comfy_dir: Path, python_exe: Path,
                 checkpoint_dirs: list[Path]):
        self.runtime = Path(runtime).resolve()
        self.comfy_dir = Path(comfy_dir).resolve()
        self.python_exe = Path(python_exe).absolute()  # preserve virtualenv symlinks
        self.checkpoint_dirs = [Path(p).resolve() for p in checkpoint_dirs]
        self._state = threading.RLock()
        self._render = threading.Lock()
        self._process = None
        self._timer = None
        self._low_vram = None

    def _start(self, low_vram):
        if not self.python_exe.is_file():
            raise RuntimeError("找不到绘图环境的 Python，请检查设置中的 Python 路径。")
        if not (self.comfy_dir / "nodes.py").is_file():
            raise RuntimeError("找不到 ComfyUI 内置节点，请选择包含 nodes.py 的目录。")
        if not _WORKER.is_file():
            raise RuntimeError("缺少 engine_worker.py，请检查应用文件是否完整。")
        env = _environment(self.runtime)
        command = [str(self.python_exe), "-I", "-B", "-u", "-X", "utf8",
                   str(_WORKER), str(self.comfy_dir), "low" if low_vram else "normal"]
        with (self.runtime / "engine.log").open("wb") as log:
            self._process = subprocess.Popen(
                command, cwd=self.runtime, env=env, stderr=log,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self._low_vram = low_vram
        self._events = queue.Queue()
        threading.Thread(target=_messages, args=(self._process.stdout, self._events),
                         daemon=True).start()

    def _release_idle(self):
        with self._state:
            if self._timer is threading.current_thread():
                self.close()

    def close(self) -> None:
        """Stop this engine's process only. Closing stdin reaches the venv child."""
        with self._state:
            if self._timer is not None:
                self._timer.cancel()
                self._timer = None
            process, self._process = self._process, None
            if process is None:
                return
            try:
                process.stdin.close()
            except OSError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    def _weight(self, file):
        try:
            path = Path(file)
            if (path.is_absolute() and not path.anchor.startswith(("//", "\\\\"))
                    and path.suffix.lower() == ".safetensors"):
                path = path.resolve()
                if (path.suffix.lower() == ".safetensors"
                        and any(path.is_relative_to(root) for root in self.checkpoint_dirs)
                        and path.is_file()):
                    return str(path)
        except (OSError, RuntimeError, TypeError, ValueError):
            pass  # Do not surface a path or a filesystem exception in the client.
        raise RuntimeError("请在已配置的模型目录中选择有效的 .safetensors 文件。")

    def generate(self, checkpoint: Path, prompt: str, negative: str, width: int,
                 height: int, steps: int, cfg: float, seed: int, low_vram: bool,
                 progress: Callable[[int, str], None], cancel: threading.Event, *,
                 architecture="sd15", encoders=(), vae=None, guidance=None,
                 reference: bytes | None = None, denoise: float | None = None) -> bytes:
        if not self._render.acquire(blocking=False):
            raise RuntimeError("本地绘图引擎正在工作，请等待当前任务完成。")
        try:
            if cancel.is_set():
                raise RuntimeError("已取消生成。")
            profile = PROFILES.get(architecture) if isinstance(architecture, str) else None
            if (not profile or not isinstance(encoders, (tuple, list))
                    or len(encoders) != len(profile["roles"]) or bool(vae) != bool(encoders)):
                raise RuntimeError(_MISMATCH)
            path = self._weight(checkpoint)
            encoders = [self._weight(file) for file in encoders]
            vae = self._weight(vae) if vae else None
            if encoders and len({path, *encoders, vae}) != 2 + len(encoders):
                raise RuntimeError(_MISMATCH)
            if (type(width) is not int or type(height) is not int or width < 16 or height < 16
                    or width % 8 or height % 8):
                raise RuntimeError("图片宽高需为 8 的倍数，且至少为 16。")
            if profile["roles"] and (width % 16 or height % 16):
                raise RuntimeError("不支持该分辨率。")
            if guidance is None:
                guidance = profile["guidance"]
            if not (type(steps) is int and 1 <= steps <= 60
                    and type(cfg) in (int, float) and 1 <= cfg <= 15
                    and (not profile["fixed_cfg"] or cfg == profile["cfg"])
                    and type(seed) is int and 0 <= seed < 2**64
                    and (guidance is None or (profile["guidance"] is not None
                         and type(guidance) in (int, float) and 0 <= guidance <= 15))):
                raise RuntimeError("请检查采样步数、提示词引导强度和种子。")
            job = dict(checkpoint=path, prompt=prompt, negative=negative, architecture=architecture,
                       encoders=encoders, vae=vae, guidance=guidance,
                       width=width, height=height, steps=steps, cfg=cfg, seed=seed)
            if reference is not None or denoise is not None:
                if (not profile["img2img"] or type(reference) is not bytes
                        or max(width, height) > 1536 or width * height > MAX_PIXELS
                        or len(reference) != width * height * 3
                        or type(denoise) not in (int, float) or not 0.10 <= denoise <= 1.0):
                    raise RuntimeError(_INVALID_REFERENCE)
                job["denoise"] = denoise
            progress(0, "正在准备绘图")
            with self._state:
                if self._timer is not None:
                    self._timer.cancel()
                    self._timer = None
                if (self._process is None or self._process.poll() is not None
                        or self._low_vram != low_vram):
                    self.close()
                    self._start(low_vram)
                process, events = self._process, self._events
            _send(process.stdin, job, reference, cancel)
            last = time.monotonic()
            while True:
                if cancel.is_set():
                    raise RuntimeError("已取消生成。")
                try:
                    event = events.get(timeout=0.1)
                except queue.Empty:
                    if time.monotonic() - last > _STALL_SECONDS:
                        raise RuntimeError(_STALLED)
                    continue
                last = time.monotonic()
                if event is None:
                    raise RuntimeError("本地绘图引擎已退出，请检查 Python 环境和 engine.log。")
                if "error" in event:
                    detail = event["error"]
                    if detail == "missing_nodes":
                        raise RuntimeError("当前 ComfyUI 缺少此模型所需的内置节点，请升级 ComfyUI 或切换模型。")
                    if detail == "reference_encoding":
                        raise RuntimeError("参考图编码失败，请检查 VAE 是否与模型匹配。")
                    if "out of memory" in detail.lower():
                        raise RuntimeError("显存不足，请开启低显存模式或降低分辨率。")
                    raise RuntimeError("本地模型加载或生成失败，请检查模型组合和 engine.log。")
                if "progress" in event:
                    progress(event["progress"], event["text"])
                if "png" in event:
                    png = base64.b64decode(event["png"], validate=True)
                    if (not png.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                            or not png.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")
                            or png[16:24] != struct.pack(">II", width, height)):
                        raise RuntimeError("引擎未返回指定尺寸的 PNG 图像。")
                    with self._state:
                        if process is not self._process or cancel.is_set():
                            raise RuntimeError("已取消生成。")
                        self._timer = threading.Timer(_IDLE_SECONDS, self._release_idle)
                        self._timer.daemon = True
                        self._timer.start()
                    progress(100, "生成完成")
                    return png
        except Exception as exc:
            self.close()
            if isinstance(exc, RuntimeError):
                raise
            raise RuntimeError("本地绘图引擎出错，请检查 Python 环境和 engine.log。") from exc
        finally:
            self._render.release()
