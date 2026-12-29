"""Build source and portable archives from a reviewed list. Never walk the data root."""
import hashlib
from pathlib import Path
import secrets
import sys
from zipfile import ZipFile, ZIP_DEFLATED

SOURCE = Path(__file__).resolve().parents[1]
ROOT = SOURCE.parent
sys.path.insert(0, str(SOURCE))
from pictlark import __version__ as VERSION

MANIFEST = {
    "": [".gitattributes", ".gitignore", "CHANGELOG.md", "CONTRIBUTING.md", "LICENSE", "main.py",
         "README.md", "README.zh-CN.md", "THIRD_PARTY_NOTICES.md", "EXCEPTION",
         "CODE_OF_CONDUCT.md", "SECURITY.md"],
    ".github": ["PULL_REQUEST_TEMPLATE.md"],
    ".github/ISSUE_TEMPLATE": ["bug.md", "feature.md"],
    ".github/workflows": ["ci.yml"],
    "desktop": ["app.ico", "app.rc", "build.ps1", "PictLark Web.cmd", "main.cpp", "runtime.py"],
    "docs": ["build.md", "guide.md", "guide.zh-CN.md", "studio-en.png", "studio-zh.png",
             "licenses/WebView2.txt", "licenses/WebView2-NOTICE.txt"],
    "pictlark": ["__init__.py", "catalog.py", "engine.py", "engine_worker.py", "httpd.py",
                 "i18n.py", "model_headers.py", "png_metadata.py", "probe.py", "profiles.py",
                 "prompts.py", "reference.py", "studio.py", "translate.py", "translation_setup.py", "workflows.py"],
    "tests": ["model_fixtures.py", "test_catalog.py", "test_combinations.py", "test_engine.py",
              "test_png_metadata.py", "test_profiles.py", "test_prompts.py", "test_release.py", "test_studio.py",
              "test_reference.py", "test_reference_workflows.py", "test_translation_setup.py", "test_workflows.py"],
    "tools": ["setup_chinese.py", "package.py"],
    "web": ["app.js", "reference.js", "favicon.svg", "index.html", "style.css"],
    "web/examples": ["cat.png", "catalog.json", "fox.png", "landscape.png"],
}
WELCOME = """PictLark | Local Image Studio

Extract the entire folder to a writable location. Open PictLark.exe or PictLark Web.cmd.
Choose Local settings and point to your existing ComfyUI folder, its Python 3.12+
and your SD 1.5 / SDXL checkpoint folder or a split model root (FLUX, Qwen-Image,
Z-Image-Turbo). Supply your own AI dependencies and weights. For low VRAM,
start with one 512 x 512 SD 1.5 image. Review the compatibility notes first.
For image to image, drop a local picture into the studio and describe the result.
Try 55% strength first. A lower value preserves more of the original.
English instructions in 01-Source/README.md. The top bar switches languages.

请完整解压到可写目录。双击 PictLark.exe 打开桌面版，或用 PictLark Web.cmd 打开网页版。
点左下角的本机设置，选择已有的 ComfyUI、对应的 Python 3.12 或更高版本及模型目录。
请自备 SD 1.5、SDXL 完整模型或 FLUX、Qwen-Image、Z-Image-Turbo 分离组件。
请先查看兼容性说明。低显存电脑建议用 SD 1.5 从一张 512 x 512 的图片开始。
想试图生图时，把本地图片拖进工作台，再描述想要的画面。重绘强度先用 55%，想更像原图就调低。
中文说明在 01-Source/README.zh-CN.md。点击顶部的“中文”或“EN”即可切换语言。

Keep 02-Runtime and 03-Output private. 请勿上传运行数据和个人作品。
Source and license / 源码及许可    01-Source/LICENSE, 01-Source/EXCEPTION, 01-Source/THIRD_PARTY_NOTICES.md
Python license / Python 许可       02-Runtime/python/LICENSE.txt
"""


def source_files():
    for folder, names in MANIFEST.items():
        for name in names:
            relative = Path(folder) / name
            file = SOURCE / relative
            if not file.is_file() or file.resolve() != file:
                raise ValueError(f"Missing or redirected source file: {relative}")
            yield file, relative.as_posix()


def runtime_files():
    runtime = ROOT / "02-Runtime" / "python"
    allowed = {"python.exe", "pythonw.exe", "python3.dll", "python312.dll", "vcruntime140.dll",
               "vcruntime140_1.dll", "license.txt"}
    for required in ["pythonw.exe", "python.exe", "python312.dll", "LICENSE.txt", "Lib/os.py", "DLLs/_sqlite3.pyd"]:
        if not (runtime / required).is_file():
            raise ValueError(f"Expected a clean Windows CPython 3.12 runtime, missing {required}")
    for file in sorted(runtime.rglob("*")):
        if file.is_dir():
            continue
        name = file.relative_to(runtime)
        if (file.resolve() != file or
            (name.parts[0] not in {"DLLs", "Lib", "tcl"} and name.as_posix().lower() not in allowed) or
            any(p.lower() in {"site-packages", "__pycache__", ".git", ".env"} for p in name.parts) or
            file.suffix.lower() in {".db", ".pyc", ".pyo", ".pth", ".log", ".json", ".zip", ".safetensors", ".ckpt"}):
            raise ValueError(f"Unexpected runtime file: {name}")
        yield file, name.as_posix()


def package():
    if SOURCE.name != "01-Source":
        raise SystemExit("See docs/build.md for the portable directory layout.")
    out = ROOT / "04-Releases"
    out.mkdir(exist_ok=True)
    source_name = f"pictlark-{VERSION}"
    # A private Windows temporary directory can give moved ZIPs owner-only ACLs.
    # Stage beside the published files so each inherits the release folder's ACL.
    work = out / (".build-" + secrets.token_hex(12))
    work.mkdir()
    clean = work / (source_name + ".zip")
    portable = work / f"PictLark-{VERSION}-Windows-x64.zip"
    checksums = work / "SHA256SUMS.txt"
    try:
        with ZipFile(clean, "w", ZIP_DEFLATED, compresslevel=6) as src, \
                ZipFile(portable, "w", ZIP_DEFLATED, compresslevel=6) as app:
            for file, name in source_files():
                src.write(file, f"{source_name}/{name}")
                app.write(file, f"PictLark/01-Source/{name}")
            app.writestr("PictLark/README.txt", WELCOME.encode("utf-8-sig"))
            for name in ["PictLark.exe", "PictLark Web.cmd"]:
                file = ROOT / name
                if file.resolve() != file:
                    raise ValueError(f"Redirected launcher: {name}")
                app.write(file, f"PictLark/{name}")
            for file, name in runtime_files():
                app.write(file, f"PictLark/02-Runtime/python/{name}")
        lines = []
        for path in [portable, clean]:
            with ZipFile(path) as z:
                bad = z.testzip()
                if bad is not None:
                    raise ValueError(f"Invalid entry: {bad}")
            with path.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            lines.append(f"{digest}  {path.name}\n")
            print(path.name, path.stat().st_size, "bytes")
        checksums.write_text("".join(lines), encoding="ascii", newline="\n")
        for path in [clean, portable, checksums]:
            path.replace(out / path.name)
    finally:
        for path in [clean, portable, checksums]:
            path.unlink(missing_ok=True)
        work.rmdir()


if __name__ == "__main__":
    package()
