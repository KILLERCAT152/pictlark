"""Read only model headers, never deserialize executable checkpoints."""
from collections import Counter
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from . import model_headers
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
    return model_headers.inspect(path)[1]


def compatible(path):
    return incompatibility(path) is None


def _key(path):
    return hashlib.sha256(os.path.normcase(str(path)).encode()).hexdigest()[:20]


def _entries(roots, category, skipped):
    visited = set()
    for number, root in enumerate(roots, 1):
        if not root.is_dir():
            continue
        root = root.resolve()
        for file in root.rglob("*.safetensors", case_sensitive=False):
            try:
                path = file.resolve()
                if (not path.is_relative_to(root) or path in visited or not path.is_file()
                        or path.suffix.lower() != ".safetensors"):
                    continue
                visited.add(path)
                labels, reason = model_headers.inspect(path, category)
                if reason:
                    skipped[reason] += 1
                    continue
                size = round(path.stat().st_size / (1024**2))
                entry = dict(id=_key(path), name=path.stem, path=str(path), size_mb=size)
                # A local-only disambiguator. Never include a full path in a model name or PNG.
                relative = path.parent.relative_to(root)
                entry["source"] = f"#{number} · {(Path(root.name) / relative).as_posix()}"
                if category == "checkpoints":
                    entry["name"] = {"dreamshaper_8_pruned": "DreamShaper 8",
                                     "anything-v5-prtre": "Anything V5"}.get(path.stem.lower(), path.stem)
                    anime = re.search("anything|anime|waifu|toonyou|pony|illustrious|noobai", path.stem, re.I)
                    entry.update(architecture=labels[0], kind="anime" if anime else "general")
                else:
                    entry["roles" if category == "encoders" else "architectures"] = labels
                yield entry
            except (OSError, RuntimeError):
                skipped["unreadable"] += 1


def _unique(items):
    duplicate = Counter(item["name"].casefold() for item in items)
    seen = set()
    for item in items:
        name = item["name"]
        if duplicate[name.casefold()] < 2 and not item.get("duplicate"):
            item.pop("source", None)
        elif "source" in item:
            item["duplicate"] = True
        i = 1
        while item["name"].casefold() in seen:
            i += 1
            item["name"] = f"{name} · {i}"
        seen.add(item["name"].casefold())
    return items


def scan(roots):
    skipped = Counter()
    items = sorted(_entries(roots, "checkpoints", skipped), key=lambda x: (
        x["architecture"] != "sd15", x["kind"] != "general", x["name"].casefold(), x["path"]))
    return _unique(items), {"total": sum(skipped.values()), "reasons": dict(skipped)}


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


def folders(data, key):
    values = data.get(key, [])
    if not isinstance(values, list) or len(values) > 12:
        raise ValueError("最多支持 12 个模型目录。")
    paths = list(dict.fromkeys(p for f in values if (p := local(f))))
    if any(p.parent == p for p in paths):
        raise ValueError("请选择具体的模型目录，不能选择整个磁盘。")
    return paths


def model_folders(data, comfy):
    paths = folders(data, "checkpoint_dirs")
    if not paths and comfy and (comfy / "models/checkpoints").is_dir():
        paths = [comfy / "models/checkpoints"]
    return paths


def roots_for(data):
    comfy = local(data.get("comfy_dir", ""))
    single = model_folders(data, comfy)
    bases = folders(data, "model_dirs")
    if comfy:
        bases.append(comfy / "models")
        # A common shared store next to the ComfyUI installation.
        shared = comfy.parent / "comfy-models"
        if comfy_ok(comfy) and shared.is_dir():
            bases.append(shared)
    bases.extend(p.parent for p in single if p.name.lower() == "checkpoints" and p.parent.parent != p.parent)
    roots = {"checkpoints": list(single)}
    for kind, names in (("checkpoints", ("checkpoints",)), ("main", ("diffusion_models", "unet")),
                        ("encoders", ("text_encoders", "clip")), ("vae", ("vae",))):
        paths = roots.get(kind, []) + [p / n for p in bases for n in names if (p / n).is_dir()]
        roots[kind] = list(dict.fromkeys(paths))
    return roots


def protected_output(output, data):
    """Resolve current targets again on use, including a redirected output folder."""
    protected = [d for group in roots_for(data).values() for d in group]
    protected.extend(folders(data, "model_dirs"))
    if comfy := local(data.get("comfy_dir", "")):
        protected.extend((comfy, comfy.parent / "comfy-models"))
    if python := interpreter(data.get("python_exe", "")):
        protected.append(python.parent)
    path = output.resolve()
    return any(path.is_relative_to(p.resolve()) for p in protected)


def combinations(data):
    from .profiles import PROFILES
    combos = data.get("combinations", [])
    error = "模型组合格式不正确，请重新选择组件。"
    if not isinstance(combos, list) or len(combos) > 64:
        raise ValueError(error)
    normalized = []
    for item in combos:
        if not isinstance(item, dict):
            raise ValueError(error)
        arch = item.get("architecture")
        encoders = item.get("encoders")
        name = item.get("name", "")
        if (not isinstance(arch, str) or arch not in PROFILES or not PROFILES[arch]["roles"]
                or not isinstance(encoders, list) or len(encoders) != len(PROFILES[arch]["roles"])
                or not isinstance(name, str) or len(name) > 80 or re.search(r'[/\\:\x00-\x1f]', name)):
            raise ValueError(error)
        ids = [item.get("main"), *encoders, item.get("vae")]
        if not all(isinstance(k, str) and re.fullmatch("[0-9a-f]{20}", k) for k in ids):
            raise ValueError(error)
        normalized.append(dict(name=name.strip(), architecture=arch, main=ids[0], encoders=encoders, vae=ids[-1]))
    return normalized


def _assemble(main, encoders, vae, name=""):
    arch = main["architectures"][0]
    parts = [main, *encoders, vae]
    key = hashlib.sha256("|".join([arch] + [e["id"] for e in parts]).encode()).hexdigest()[:20]
    entry = dict(id=key, name=name or main["name"], path=main["path"], architecture=arch, kind="general",
                 encoders=[e["path"] for e in encoders], vae=vae["path"], size_mb=sum(e["size_mb"] for e in parts))
    if main.get("source"):
        entry.update(source=main["source"], duplicate=True)
    return entry


def inventory(data):
    """Resolve only scanned, type-compatible IDs. Never take component paths from a client."""
    from .profiles import PROFILES
    roots = roots_for(data)
    models, skipped = scan(roots.pop("checkpoints"))
    reasons = Counter(skipped["reasons"])
    groups = {k: _unique(sorted(_entries(dirs, k, reasons), key=lambda x: (x["name"].casefold(), x["path"])))
              for k, dirs in roots.items()}
    index = {k: {e["id"]: e for e in entries} for k, entries in groups.items()}
    mapped, invalid, missing = {}, [], []
    manual = set()
    for i, combo in enumerate(combinations(data)):
        arch = combo["architecture"]
        main = index["main"].get(combo["main"])
        vae = index["vae"].get(combo["vae"])
        enc = [index["encoders"].get(e) for e in combo["encoders"]]
        roles = PROFILES[arch]["roles"]
        if (not main or arch not in main["architectures"] or not vae or arch not in vae["architectures"]
                or any(not e or role not in e["roles"] for role, e in zip(roles, enc, strict=True))):
            invalid.append(i)
            continue
        model = _assemble(main, enc, vae, combo["name"])
        if model["id"] in mapped:
            invalid.append(i)
            continue
        manual.add(main["id"])
        mapped[model["id"]] = model
    for main in groups["main"]:
        if main["id"] in manual:
            continue
        arch = main["architectures"][0]
        options = {role: [e for e in groups["encoders"] if role in e["roles"]]
                   for role in PROFILES[arch]["roles"]}
        options["VAE"] = [v for v in groups["vae"] if arch in v["architectures"]]
        parts = [role for role, files in options.items() if len(files) != 1]
        # The same tensor shapes can be used by base weights and a Turbo distillation.
        if arch.endswith("_turbo") and "turbo" not in main["name"].casefold():
            parts.append("Turbo")
        if parts:
            missing.append(dict(name=main["name"], architecture=arch, parts=parts))
            continue
        vae = options.pop("VAE")[0]
        model = _assemble(main, [e[0] for e in options.values()], vae)
        mapped[model["id"]] = model
    models.extend(mapped.values())
    return dict(models=_unique(models), components=groups, missing=missing, invalid=invalid,
                skipped={"total": sum(reasons.values()), "reasons": dict(reasons)})


def verify(model, roots):
    """Recheck all files, including the header and symlink target, immediately before a job."""
    from .profiles import PROFILES
    arch = model["architecture"]
    roles = PROFILES[arch]["roles"]
    files = [("main" if roles else "checkpoints", model["path"], arch)]
    if roles:
        files += [("encoders", p, r) for p, r in zip(model["encoders"], roles, strict=True)]
        files.append(("vae", model["vae"], arch))
    try:
        for kind, file, label in files:
            path = Path(file)
            if (path.resolve(strict=True) != path or not path.is_file()
                    or not any(path.is_relative_to(p.resolve()) for p in roots[kind])
                    or label not in model_headers.inspect(path, kind)[0]):
                return False
        return True
    except (OSError, RuntimeError):
        return False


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
    single = model_folders(data, comfy)
    bases = folders(data, "model_dirs")
    combos = combinations(data)
    output = local(data.get("output_dir", ""))
    if not output or output.parent == output or (output.exists() and not output.is_dir()):
        raise ValueError("请选择存放作品的文件夹。")
    issue = ""
    if not comfy_ok(comfy):
        issue = "请选择含 main.py 和 nodes.py 的 ComfyUI 文件夹。"
    elif not python or not python.is_file():
        issue = "请选择 ComfyUI 的 Python 解释器。"
    elif any(not p.is_dir() for p in bases + [p for p in single if p != comfy / "models/checkpoints"]):
        issue = "请检查模型目录，确保文件夹存在。"
    elif protected_output(output, data):
        issue = "作品目录不能放在模型、ComfyUI 或 Python 目录内。"
    result = inventory(data)
    models, skipped = result["models"], result["skipped"]
    if result["invalid"]:
        issue = issue or "模型组合已失效或重复，请在图片模型中重新选择组件。"
    default = data.get("default_model", "")
    if not isinstance(default, str) or len(default) > 60:
        raise ValueError("模型标识无效。")
    if not issue and not models:
        issue = "未找到可用模型，请检查完整模型或添加图片模型组合。"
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
                 checkpoint_dirs=list(map(str, single)), model_dirs=list(map(str, bases)),
                 combinations=combos, output_dir=str(output),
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
