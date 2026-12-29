"""Guards against publishing partial source and portable copies."""
import importlib.util
from pathlib import Path
import unittest

from pictlark import __version__
from pictlark.i18n import EN

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("pictlark_package", ROOT / "tools/package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


class ReleaseTests(unittest.TestCase):
    def test_manifest_has_all_modules_tests_and_license_files(self):
        files = [relative for _, relative in package.source_files()]
        self.assertEqual(len(files), len(set(files)))
        for part in ("pictlark", "tests", "tools"):
            for path in (ROOT / part).glob("*.py"):
                self.assertIn(path.relative_to(ROOT).as_posix(), files)
        for part in ("web", "docs"):
            for path in (ROOT / part).rglob("*"):
                if path.is_file() and path.suffix.lower() in {".js", ".html", ".css", ".svg", ".png", ".json", ".md"}:
                    self.assertIn(path.relative_to(ROOT).as_posix(), files)
        for name in ("EXCEPTION", "LICENSE", "THIRD_PARTY_NOTICES.md", ".github/workflows/ci.yml"):
            self.assertIn(name, files)
        for file in files:
            self.assertNotIn(".git", Path(file).parts)
            self.assertNotIn("02-Runtime", Path(file).parts)
            self.assertNotIn(Path(file).suffix, {".db", ".log", ".safetensors", ".argosmodel", ".pyc"})

    def test_release_versions_and_workflow_links_match(self):
        rc = (ROOT / "desktop/app.rc").read_text(encoding="utf-8")
        version_number = __version__.replace(".", ",") + ",0"
        self.assertIn("FILEVERSION " + version_number, rc)
        self.assertIn("PRODUCTVERSION " + version_number, rc)
        self.assertIn(f'"FileVersion", "{__version__}"', rc)
        self.assertIn(f'"ProductVersion", "{__version__}"', rc)
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("windows-latest", workflow)
        self.assertIn("ubuntu-latest", workflow)
        self.assertIn("python -B -m unittest discover -s tests -v", workflow)
        for file in ("README.md", "README.zh-CN.md"):
            readme = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn(f"PictLark-{__version__}-Windows-x64.zip", readme)
            self.assertIn("/actions/workflows/ci.yml/badge.svg", readme)
            self.assertIn("/issues)", readme)
            self.assertIn("/releases)", readme)

    def test_error_messages_are_localized(self):
        import ast
        import re
        for path in (ROOT / "pictlark").glob("*.py"):
            for expr in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not (isinstance(expr, ast.Raise) and isinstance(expr.exc, ast.Call) and expr.exc.args):
                    continue
                message = expr.exc.args[0]
                if isinstance(message, ast.Constant) and isinstance(message.value, str):
                    if re.search(r"[\u3400-\u9fff]", message.value):
                        self.assertIn(message.value, EN, (path.name, expr.lineno))
