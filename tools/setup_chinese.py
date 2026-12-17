"""Enable optional offline Chinese prompt translation with a trusted Python runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

SOURCE = Path(__file__).resolve().parents[1]
DEFAULT = SOURCE.parent if SOURCE.name == "01-Source" else SOURCE / "local"
NAME = "translate-zh_en-1_9"
URL = f"https://argos-net.com/v1/{NAME}.argosmodel"
SHA256 = "62e7af5a3a48b530e47b7b3e5c78c2de79073ecd815750d2bf3ab35b4a67da2d"
FILES = ("README.md", "metadata.json", "sentencepiece.model",
         "model/config.json", "model/model.bin", "model/shared_vocabulary.json")


def install(archive, python, root):
    if python.name.lower() not in {"python.exe", "python", "python3"} or not python.is_file():
        raise ValueError("Select a Python executable. / 请选择 Python 解释器。")
    with archive.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA256:
            raise ValueError("SHA-256 mismatch. / 校验不符，请检查翻译模型文件。")
    folder = root / "02-Runtime" / "translation"
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        staging = Path(work)
        model = folder / NAME
        if not model.exists():
            model = staging / NAME
            with zipfile.ZipFile(archive) as z:
                for name in FILES:
                    out = model / name
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(f"{NAME}/{name}") as src, out.open("xb") as dest:
                        shutil.copyfileobj(src, dest)
        worker = SOURCE / "pictlark" / "translate.py"
        test = subprocess.run([str(python), "-I", "-B", "-X", "utf8", str(worker), str(model)],
                              input=json.dumps(["一只小猫"]).encode(), stdout=subprocess.PIPE,
                              timeout=40, check=True, cwd=staging)
        if not json.loads(test.stdout)[0].strip():
            raise ValueError("No translation returned. / 翻译自检未通过。")
        if model.parent == staging:
            model.rename(folder / NAME)
        profile = staging / "profile.json"
        profile.write_text(json.dumps({"python": str(python)}, indent=2), encoding="utf-8")
        profile.replace(folder / "profile.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--archive", type=Path, help="Local translate-zh_en-1_9.argosmodel")
    mode.add_argument("--download", action="store_true", help="Fetch the 74.5 MB Argos model once")
    parser.add_argument("--python", type=Path, default=Path(sys.executable),
                        help="Trusted Python with ctranslate2 and sentencepiece")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT)
    args = parser.parse_args()
    root = args.data_dir.resolve()
    python = args.python.absolute()
    if args.download:
        tmp = root / "02-Runtime" / "temp"
        tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=tmp) as work:
            archive = Path(work) / "translation.zip"
            with urllib.request.urlopen(URL, timeout=90) as response, archive.open("xb") as dest:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    if dest.tell() + len(chunk) > 80_000_000:
                        raise ValueError("Unexpected download size. / 下载大小异常。")
                    dest.write(chunk)
            install(archive, python, root)
    else:
        install(args.archive, python, root)
    print("Translation ready. Restart PictLark. / 已启用本地翻译，请重启工作台。")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        raise SystemExit(f"Setup failed / 配置失败 — {error}") from error
