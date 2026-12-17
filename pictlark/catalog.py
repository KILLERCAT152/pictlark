"""Read only model headers, never deserialize executable checkpoints."""
from collections import Counter
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import threading
import time


def save(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def local(value):
    if not isinstance(value, str) or len(value) > 1024 or "\0" in value:
        raise ValueError("路径不正确。")
    if not value.strip():
        return None
    p = Path(value.strip().strip('"'))
    if not p.is_absolute() or p.drive.startswith("\\\\") or str(p).startswith("//"):
        raise ValueError("请选择本机的绝对路径。")
    return p.absolute()


def incompatibility(path):
    """Return a stable, path-free reason from the header alone."""
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            length, = struct.unpack("<Q", f.read(8))
            if not 8 <= length <= min(size - 8, 16 * 1024**2):
                return "invalid_file"
            h = json.loads(f.read(length))
        if max(v["data_offsets"][1] for k,v in h.items() if k != "__metadata__") != size-length-8:
            return "invalid_file"
        unet = h.get("model.diffusion_model.input_blocks.0.0.weight")
        clip = h.get("cond_stage_model.transformer.text_model.embeddings.token_embedding.weight")
        if (not unet or not clip or unet["shape"][1] != 4 or clip["shape"][-1] != 768 or
                not any(k.endswith("attn2.to_k.weight") and v["shape"][-1] == 768 for k,v in h.items())):
            return "not_sd15"
        if "first_stage_model.encoder.conv_in.weight" not in h:
            return "missing_vae"
        return None
    except OSError:
        return "unreadable"
    except (KeyError, ValueError, IndexError, TypeError, AttributeError, struct.error, RecursionError):
        return "invalid_file"


def compatible(path):
    return incompatibility(path) is None


def scan(roots):
    models = {}
    visited = set()
    skipped = Counter()
    for root in roots:
        if not root.is_dir():
            continue
        root = root.resolve()
        for file in root.rglob("*.safetensors", case_sensitive=False):
            try:
                path = file.resolve()
                if not path.is_relative_to(root) or path in visited or path.is_dir():
                    continue
                visited.add(path)
                reason = incompatibility(path)
                if reason:
                    skipped[reason] += 1
                    continue
                key = hashlib.sha256(os.path.normcase(str(path)).encode()).hexdigest()[:20]
                name = {"dreamshaper_8_pruned":"DreamShaper 8",
                        "anything-v5-prtre":"Anything V5"}.get(path.stem.lower(), path.stem)
                kind = "anime" if re.search("anything|anime|waifu|toonyou", name, re.I) else "general"
                models[key] = dict(id=key, name=name, path=str(path), kind=kind,
                                   size_mb=round(path.stat().st_size / (1024**2)))
            except (OSError, RuntimeError):
                skipped["unreadable"] += 1
    items = sorted(models.values(), key=lambda x: (x["kind"] != "general", x["name"].lower(), x["path"]))
    seen = {}
    for m in items:
        name = m["name"]
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            m["name"] += f" · {seen[name]}"
    return items, {"total": sum(skipped.values()), "reasons": dict(skipped)}


def discover(roots):
    return scan(roots)[0]


def comfy_ok(folder):
    return bool(folder and all((folder / name).is_file() for name in
                               ("comfy/model_detection.py", "main.py", "nodes.py")))


def candidates(base):
    yield from (base / "ComfyUI_windows_portable" / "ComfyUI", base / "ComfyUI", base)
    # Aki releases sometimes nest two identically named distribution folders.
    if base.parent != base and base.is_dir():
        for pattern in ("ComfyUI-aki-*", "ComfyUI-aki-*/ComfyUI-aki-*"):
            for bundle in sorted(base.glob(pattern, case_sensitive=False), reverse=True):
                yield bundle / "ComfyUI"
                yield bundle


def initial(root):
    bases = [root, root.parent, Path.home()]
    if os.getenv("COMFYUI_HOME"):
        bases.insert(0, Path(os.environ["COMFYUI_HOME"]))
    c = next((p for b in bases for p in candidates(b) if comfy_ok(p)), None)
    p = None
    if c:
        p = next((f for f in [
            c.parent / "python_embeded" / "python.exe", c.parent / "python" / "python.exe",
            c.parent / "python_embedded" / "python.exe", c / "python" / "python.exe",
            c / "python_embeded" / "python.exe", c.parent / "venv" / "Scripts" / "python.exe",
            c / ".venv" / "Scripts" / "python.exe", c / "venv" / "Scripts" / "python.exe",
            c / ".venv" / "bin" / "python",
        ] if f.is_file()), None)
    return dict(comfy_dir=str(c or ""), python_exe=str(p or ""),
                checkpoint_dirs=[str(c / "models" / "checkpoints")] if c else [],
                output_dir=str(root / "03-Output"), default_model="")


def model_folders(data, comfy):
    extras = data.get("checkpoint_dirs", [])
    if not isinstance(extras, list) or len(extras) > 12:
        raise ValueError("最多支持 12 个模型目录。")
    folders = list(dict.fromkeys(p for f in extras if (p := local(f))))
    if not folders and comfy:
        folders = [comfy / "models" / "checkpoints"]
    if any(p.parent == p for p in folders):
        raise ValueError("请选择具体的模型目录，不能选择整个磁盘。")
    return folders


def interpreter(value):
    python = local(value)
    if python and not re.fullmatch(r"python(?:3(?:\.\d+)?)?(?:\.exe)?", python.name, re.I):
        raise ValueError("请选择 ComfyUI 的 Python 解释器。")
    return python


class SettingsError(ValueError):
    def __init__(self, message, skipped):
        super().__init__(message)
        self.skipped = skipped


def configure(data, strict=True):
    if not isinstance(data, dict):
        raise ValueError("路径不正确。")
    comfy = local(data.get("comfy_dir", ""))
    python = interpreter(data.get("python_exe", ""))
    folders = model_folders(data, comfy)
    output = local(data.get("output_dir", ""))
    if not output or output.parent == output or (output.exists() and not output.is_dir()):
        raise ValueError("请选择存放作品的文件夹。")
    issue = ""
    if not comfy_ok(comfy):
        issue = "请选择含 main.py 和 nodes.py 的 ComfyUI 文件夹。"
    elif not python or not python.is_file():
        issue = "请选择 ComfyUI 的 Python 解释器。"
    elif not folders or any(not p.is_dir() for p in folders):
        issue = "请检查模型目录，确保文件夹存在。"
    elif any(output.resolve().is_relative_to(p.resolve()) for p in folders + [comfy, python.parent]):
        issue = "作品目录不能放在模型、ComfyUI 或 Python 目录内。"
    models, skipped = scan(folders)
    default = data.get("default_model", "")
    if not isinstance(default, str) or len(default) > 60:
        raise ValueError("模型标识无效。")
    if not issue and not models:
        issue = "未找到完整的 SD 1.5 文生图模型。"
    if strict and issue:
        raise SettingsError(issue, skipped)
    if not default and models:
        default = models[0]["id"]
    if default and models and not any(m["id"] == default for m in models):
        if strict:
            raise SettingsError("原模型已找不到，请指定新模型，或选择「自动选择」后保存。", skipped)
        else:
            issue = issue or "默认模型已找不到，请检查并重新选择。"
    return (dict(comfy_dir=str(comfy or ""), python_exe=str(python or ""),
                 checkpoint_dirs=list(map(str, folders)), output_dir=str(output),
                 default_model=default), models, issue, skipped)


def memory_mb():
    if os.name == "nt":
        info = (ctypes.c_uint64 * 8)()
        info[0] = ctypes.sizeof(info)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
            return info[2] // (1024**2)
    return 0


class Hardware:
    def __init__(self):
        self.exe = shutil.which("nvidia-smi")
        if not self.exe:
            fallback = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "NVIDIA Corporation/NVSMI/nvidia-smi.exe"
            if fallback.is_file():
                self.exe = str(fallback)
        self.data = dict(name="", total_mb=0, free_mb=0)
        self.checked = -10
        self.lock = threading.Lock()

    def snapshot(self):
        if self.exe and time.monotonic() - self.checked > 4 and self.lock.acquire(False):
            self.checked = time.monotonic()
            try:
                out = subprocess.check_output(
                    [self.exe, "--query-gpu=name,memory.total,memory.free",
                     "--format=csv,noheader,nounits", "--id=0"],
                    timeout=3, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                ).decode("utf-8", "replace")
                name, total, free = out.strip().splitlines()[0].rsplit(",", 2)
                self.data = dict(name=name, total_mb=int(total), free_mb=int(free))
            except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                self.data = dict(name="", total_mb=0, free_mb=0)
            finally:
                self.lock.release()
        return self.data.copy()
