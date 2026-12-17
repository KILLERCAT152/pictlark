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


_WORKER = Path(__file__).resolve().with_name("engine_worker.py")
_IDLE_SECONDS = 90
_STALL_SECONDS = 300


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

    def generate(self, checkpoint: Path, prompt: str, negative: str, width: int,
                 height: int, steps: int, cfg: float, seed: int, low_vram: bool,
                 progress: Callable[[int, str], None], cancel: threading.Event) -> bytes:
        if not self._render.acquire(blocking=False):
            raise RuntimeError("本地绘图引擎正在工作，请等待当前任务完成。")
        try:
            if cancel.is_set():
                raise RuntimeError("已取消生成。")
            path = Path(checkpoint).resolve()
            if (path.suffix.lower() != ".safetensors" or not path.is_file()
                    or not any(path.is_relative_to(root) for root in self.checkpoint_dirs)):
                raise RuntimeError("请在已配置的模型目录中选择有效的 .safetensors 文件。")
            if width < 16 or height < 16 or width % 8 or height % 8:
                raise RuntimeError("图片宽高需为 8 的倍数，且至少为 16。")
            if not (1 <= steps <= 10000 and 0 <= cfg <= 100 and 0 <= seed < 2**64):
                raise RuntimeError("请检查采样步数、提示词引导强度和种子。")
            job = dict(checkpoint=str(path), prompt=prompt, negative=negative,
                       width=width, height=height, steps=steps, cfg=cfg, seed=seed)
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
            process.stdin.write((json.dumps(job) + "\n").encode())
            process.stdin.flush()
            last = time.monotonic()
            while True:
                if cancel.is_set():
                    raise RuntimeError("已取消生成。")
                try:
                    event = events.get(timeout=0.1)
                except queue.Empty:
                    if time.monotonic() - last > _STALL_SECONDS:
                        raise RuntimeError("本地绘图引擎长时间无响应，请查看 engine.log。")
                    continue
                last = time.monotonic()
                if event is None:
                    raise RuntimeError("本地绘图引擎已退出，请检查 Python 环境和 engine.log。")
                if "error" in event:
                    detail = event["error"]
                    if "out of memory" in detail.lower():
                        raise RuntimeError("显存不足，请开启低显存模式或降低分辨率。")
                    raise RuntimeError(f"本地模型加载或生成失败：{detail[:350]}")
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
            raise RuntimeError(f"本地绘图引擎出错：{exc}") from exc
        finally:
            self._render.release()
