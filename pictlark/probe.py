"""Read-only diagnostic. Run this file in the selected interpreter, never import ComfyUI."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def _readonly(event, args):
    if event == "open":
        path, _, flags = args
        if path != os.devnull and flags & (os.O_CREAT | os.O_WRONLY | os.O_RDWR | os.O_TRUNC | os.O_APPEND):
            raise PermissionError("Read-only check")
    if event in {"os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.link", "os.symlink",
                 "os.chmod", "os.truncate", "socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise PermissionError("Read-only check")


def worker():
    # Avoid tempfile's writable-directory trial and prevent Python cache writes.
    tempfile.tempdir = os.environ.get("TEMP") or os.environ.get("TMPDIR") or os.getcwd()
    sys.addaudithook(_readonly)
    info = {"version": list(sys.version_info[:3]), "torch": False, "cuda": False}
    if sys.version_info >= (3, 12):
        try:
            import torch
            info["torch"] = True
            info["cuda"] = bool(torch.cuda.is_available())
        except Exception:
            pass
    print(json.dumps(info))


def inspect_python(python):
    result = {"python": False, "version": "", "torch": False, "cuda": False, "issue": ""}
    if not python or not python.is_file():
        return dict(result, issue="missing_python")
    env = os.environ.copy()
    env.update(CUDA_CACHE_DISABLE="1", PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
               TORCH_COMPILE_DISABLE="1", HF_HUB_DISABLE_TELEMETRY="1")
    try:
        proc = subprocess.run(
            [str(python), "-I", "-B", "-X", "utf8", str(Path(__file__).resolve())],
            env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=30, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(proc.stdout.splitlines()[-1])
        version = data["version"]
        if (not isinstance(version, list) or len(version) != 3 or
                any(type(v) is not int or v < 0 for v in version) or
                type(data["torch"]) is not bool or type(data["cuda"]) is not bool):
            raise ValueError("Invalid result")
    except subprocess.TimeoutExpired:
        return dict(result, issue="timeout")
    except (IndexError, KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
        return dict(result, issue="python_failed")
    result["version"] = ".".join(map(str, version))
    if version[:2] < [3, 12]:
        return dict(result, issue="old_python")
    result.update(python=True, torch=data["torch"], cuda=data["cuda"])
    if not result["torch"]:
        result["issue"] = "no_torch"
    elif not result["cuda"]:
        result["issue"] = "no_cuda"
    return result


if __name__ == "__main__":
    worker()
