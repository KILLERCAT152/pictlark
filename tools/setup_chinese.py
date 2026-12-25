"""Configure the optional offline Chinese translator in a private environment."""
import argparse
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[1]
DEFAULT = SOURCE.parent if SOURCE.name == "01-Source" else SOURCE / "local"
sys.path.insert(0, str(SOURCE))

from pictlark import translation_setup
from pictlark.i18n import tr


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--archive", type=Path, help="Local translate-zh_en-1_9.argosmodel")
    mode.add_argument("--download", action="store_true", help="Download Argos (74.5 MB) and dependencies")
    parser.add_argument("--allow-dependencies", action="store_true", help="Allow PyPI downloads with --archive")
    parser.add_argument("--python", type=Path, help="Regular Python 3.12+ with venv and ensurepip")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT)
    args = parser.parse_args()
    runtime = args.data_dir.resolve() / "02-Runtime"
    config = runtime / "settings.json"
    settings = json.loads(config.read_text(encoding="utf-8-sig")) if config.is_file() else {}
    options = translation_setup.options(dict(archive=str(args.archive.absolute()) if args.archive else "",
                                             python=str(args.python.absolute()) if args.python else "",
                                             download=args.download or args.allow_dependencies))
    translation_setup.install(runtime, settings, **options,
                              progress=lambda n, m: print(f"{n}% {tr(m, True)} / {m}", flush=True))
    print("Reopen PictLark if already running. / 工作台如已打开，请重新启动。")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"{tr(str(error), True)} / {error}") from None
    except OSError:
        raise SystemExit("Check directory access and free space. / 请检查目录权限和剩余空间。") from None
