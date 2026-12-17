"""Build a project-private copy of an existing Windows CPython. No pip packages."""
import argparse
import sys
import shutil
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
dest = parser.parse_args().output.resolve()
src = Path(sys.base_prefix).resolve()
if sys.platform != "win32" or sys.version_info < (3,12) or dest == src or dest.is_relative_to(src):
    raise SystemExit("Use a stand-alone CPython 3.12+ on Windows and a separate output folder")
dest.mkdir(exist_ok=True, parents=True)
skip = shutil.ignore_patterns("site-packages","__pycache__", "*.pyc", "*.pyo", "ensurepip","idlelib",
                              "test","tests","turtledemo","_test*.pyd","_ctypes_test.pyd","venv","*.pdb")
for name in ("Lib","DLLs","tcl"):
    shutil.copytree(src/name,dest/name,dirs_exist_ok=True,ignore=skip)
for pat in ("LICENSE.txt","pythonw.exe","python.exe","python*.dll","vcruntime*.dll"):
    for f in src.glob(pat):
        shutil.copy2(f,dest/f.name)
