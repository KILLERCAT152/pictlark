"""Explicit, isolated Argos installation. Never invoke pip in a host environment."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from . import catalog

NAME = "translate-zh_en-1_9"
URL = f"https://argos-net.com/v1/{NAME}.argosmodel"
SHA256 = "62e7af5a3a48b530e47b7b3e5c78c2de79073ecd815750d2bf3ab35b4a67da2d"
FILES = ("README.md", "metadata.json", "sentencepiece.model",
         "model/config.json", "model/model.bin", "model/shared_vocabulary.json")
PYTHON_HELP = "请选择或安装包含 venv 和 ensurepip 的常规 Python 3.12 或更高版本，请避开 ComfyUI 环境。"
CHECK_FAILED = "离线翻译自检失败，请重新配置。"
OFFLINE_HELP = "缺少离线依赖，请在 translation/wheels 放入兼容的依赖包，或确认联网配置。"
PYTHON = Path("Scripts/python.exe" if os.name == "nt" else "bin/python")


class SetupError(ValueError):
    """Only these public messages may be returned by the installation worker."""


def options(data):
    download = data.get("download", False)
    archive = catalog.local(data.get("archive", ""))
    if type(download) is not bool or (archive is None and not download):
        raise SetupError("请选择本地翻译模型，或确认联网配置。")
    if archive and (archive.suffix.lower() != ".argosmodel" or not archive.is_file()):
        raise SetupError("请选择有效的本地 .argosmodel 文件。")
    try:
        python = catalog.interpreter(data.get("python", ""))
    except ValueError:
        raise SetupError(PYTHON_HELP) from None
    return dict(archive=archive, python=python, download=download)


def _candidates():
    yield Path(sys.executable)
    if os.name == "nt":
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, r"Software\Python\PythonCore") as key:
                    for i in range(winreg.QueryInfoKey(key)[0]):
                        version = winreg.EnumKey(key, i)
                        try:
                            folder = winreg.QueryValue(key, version + r"\InstallPath")
                            yield Path(folder) / "python.exe"
                        except OSError:
                            continue
            except OSError:
                continue
    for name in ("python3.12", "python3.13", "python3.14", "python3", "python"):
        if path := shutil.which(name):
            yield Path(path)


def _run(exe, *args, cwd, timeout=30, stdin=None):
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PIP_", "PYTHON", "VIRTUAL_ENV", "CONDA_"))}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1", TEMP=str(cwd),
               TMP=str(cwd), TMPDIR=str(cwd), PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([str(exe), "-I", "-B", "-X", "utf8", *args],
                          cwd=cwd, env=env, timeout=timeout, check=True, input=stdin or b"",
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def _system_python(selected, runtime, settings, work):
    blocked = [Path(settings[k]).resolve() for k in ("python_exe", "comfy_dir") if settings.get(k)]
    bundled = Path(__file__).resolve().parents[2] / "02-Runtime"
    blocked.extend((runtime.resolve(), (bundled / "python").resolve(), (bundled / "translation").resolve()))
    seen = set()
    for exe in ([selected] if selected else _candidates()):
        try:
            path = exe.resolve()
            if (path in seen or not exe.is_file() or "windowsapps" in str(path).lower()
                    or any(path.is_relative_to(p) for p in blocked)
                    or any((p / "pyvenv.cfg").exists() for p in (exe.parent, exe.parent.parent))):
                continue
            seen.add(path)
            probe = ("import sys, venv, ensurepip; "
                     "print(int(sys.version_info >= (3,12) and sys.prefix == sys.base_prefix))")
            if _run(path, "-S", "-c", probe, cwd=work, timeout=8).strip() == b"1":
                return path
        except (OSError, RuntimeError, subprocess.SubprocessError):
            continue
    raise SetupError(PYTHON_HELP)


def _extract(archive, work, progress):
    target = work / "archive"
    try:
        with (archive.open("rb") if archive else urllib.request.urlopen(URL, timeout=60)) as src, \
                target.open("xb") as out:
            digest = hashlib.sha256()
            while chunk := src.read(1024 * 1024):
                if out.tell() + len(chunk) > 80_000_000:
                    raise SetupError("翻译模型校验失败，请使用官方中译英 1.9 文件。")
                digest.update(chunk)
                out.write(chunk)
                progress(5 + min(40, out.tell() * 40 // 74_481_402),
                         "正在校验本地模型。" if archive else "正在下载并校验翻译模型。")
    except OSError:
        raise SetupError("读取翻译模型失败，请检查文件或网络。") from None
    if digest.hexdigest() != SHA256:
        raise SetupError("翻译模型校验失败，请使用官方中译英 1.9 文件。")
    model = work / NAME
    with zipfile.ZipFile(target) as z:
        for name in FILES:
            out = model / name
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(f"{NAME}/{name}") as src, out.open("xb") as dest:
                shutil.copyfileobj(src, dest)
    return model


def _create(system, env, work, download):
    wheels = env.parent / "wheels"
    if not download and not wheels.is_dir():
        raise SetupError(OFFLINE_HELP)
    try:
        _run(system, "-m", "venv", "--copies", str(env), cwd=work, timeout=120)
    except (OSError, subprocess.SubprocessError):
        raise SetupError(PYTHON_HELP) from None
    python = env / PYTHON
    if not (env / "pyvenv.cfg").is_file() or not python.is_file() or not python.resolve().is_relative_to(env):
        raise SetupError(PYTHON_HELP)
    index = ["--index-url", "https://pypi.org/simple"] if download else ["--no-index", "--find-links", str(wheels)]
    try:
        _run(python, "-m", "pip", "--isolated", "--require-virtualenv", "--disable-pip-version-check",
             "--no-cache-dir", "install", "--no-input", "--only-binary=:all:", *index,
             "ctranslate2>=4.6.2,<5", "sentencepiece>=0.2.1,<0.3", cwd=work, timeout=480)
    except (OSError, subprocess.SubprocessError):
        raise SetupError("安装翻译依赖失败，请检查网络和 Python 版本。" if download else OFFLINE_HELP) from None
    return python


def _self_test(python, model, work):
    try:
        result = json.loads(_run(python, str(Path(__file__).with_name("translate.py")),
                                 str(model), cwd=work, timeout=45, stdin=json.dumps(["一只小猫"]).encode()))
        if (isinstance(result, list) and len(result) == 1 and isinstance(result[0], str)
                and re.search("[A-Za-z]", result[0]) and not re.search(r"[\u3400-\u9fff]", result[0])):
            return
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    raise SetupError(CHECK_FAILED)


def managed(folder, profile):
    name = profile.get("environment", "")
    if not isinstance(name, str) or not re.fullmatch(r"env-[a-z0-9_]{8,32}", name):
        return None
    env = folder / name
    if ((env / "pyvenv.cfg").is_file() and (env / PYTHON).is_file()
            and (env / PYTHON).resolve().is_relative_to(folder.resolve())):
        return env
    return None


def install(runtime, settings, *, python, archive, download, progress):
    """Publish a new profile only after a real, offline translation succeeds."""
    if archive is None and download is not True:
        raise SetupError("请选择本地翻译模型，或确认联网配置。")
    folder = runtime / "translation"
    if folder.resolve() != runtime.resolve() / "translation":
        raise SetupError("配置失败，请检查目录权限和剩余空间。")
    folder.mkdir(parents=True, exist_ok=True)
    current = folder / "profile.json"
    previous = None
    if not python and not download:
        try:
            previous = managed(folder, json.loads(current.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError, AttributeError):
            pass
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        work = Path(temp)
        system = None if previous else _system_python(python, runtime, settings, work)
        progress(5, "正在校验本地模型。" if archive else "正在下载并校验翻译模型。")
        model = _extract(archive, work, progress)
        progress(50, "正在准备独立翻译环境。")
        env = previous or Path(tempfile.mkdtemp(prefix="env-", dir=folder))
        try:
            if not previous:
                progress(60, "正在安装翻译依赖。")
                _create(system, env, work, download)
            progress(90, "正在自检离线翻译。")
            _self_test(env / PYTHON, model, work)
            if not previous:
                model.rename(env / NAME)
            else:
                # Keep a known working environment intact, including its verified weights.
                _self_test(env / PYTHON, env / NAME, work)
            catalog.save(current, {"environment": env.name})
        except Exception:
            # Only remove a fresh private venv created in this call, never a user-selected folder.
            if not previous and env.resolve().parent == folder.resolve() and env.name.startswith("env-"):
                shutil.rmtree(env, ignore_errors=True)
            raise
        progress(100, "离线翻译已启用。")
