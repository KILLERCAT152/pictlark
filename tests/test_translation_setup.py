"""Offline tests. No external executables, internet access, wheels or model weights."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from pictlark import translation_setup as setup
from pictlark.i18n import tr
from pictlark.prompts import Assistant


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.runtime = self.root / "02-Runtime"
        self.folder = self.runtime / "translation"
        self.folder.mkdir(parents=True)
        self.profile = self.folder / "profile.json"
        self.python = self.root / "system/python.exe"
        self.python.parent.mkdir()
        self.python.touch()
        self.archive = self.root / "model.argosmodel"
        with zipfile.ZipFile(self.archive, "w") as z:
            for f in setup.FILES:
                z.writestr(f"{setup.NAME}/{f}", "example")
            z.writestr("../escape", "no")
        self.enterContext(patch.object(setup, "SHA256", hashlib.sha256(self.archive.read_bytes()).hexdigest()))
        self.url = self.enterContext(patch("urllib.request.urlopen", side_effect=AssertionError))
        self.calls = []
        self.events = []

    def run_fake(self, exe, *args, **kwargs):
        self.calls.append((exe, args, kwargs))
        if args[0] == "-S":
            return b"1"
        if args[:2] == ("-m", "venv"):
            env = Path(args[-1])
            (env / setup.PYTHON).parent.mkdir(parents=True)
            (env / setup.PYTHON).touch()
            (env / "pyvenv.cfg").touch()
        elif args[:2] == ("-m", "pip"):
            self.assertNotEqual(exe, self.python)
            self.assertTrue(exe.is_relative_to(self.folder))
        else:
            self.assertTrue(args[0].endswith("translate.py"))
            return b'["a kitten"]'

    def install(self, **opts):
        data = dict(download=False, archive=self.archive, python=self.python)
        data.update(opts)
        setup.install(self.runtime, {}, progress=lambda p, m: self.events.append((p, m)), **data)

    def test_explicit_consent_and_path_validation(self):
        for data in ({}, {"download": 1}, {"download": "true"}, {"archive": str(self.python)},
                     {"download": True, "python": "relative"}, {"archive": "https://example.invalid/foo"}):
            with self.assertRaises(ValueError):
                setup.options(data)
        self.assertFalse(setup.options({"archive": str(self.archive)})["download"])
        self.assertEqual(setup.options({"download": True})["archive"], None)
        self.url.assert_not_called()

    def test_exclude_comfy_embedded_and_virtualenv(self):
        for path in (self.python, self.runtime / "python/python.exe", self.root / "ComfyUI/env/python.exe",
                     self.root / "venv/Scripts/python.exe"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        (self.root / "venv/pyvenv.cfg").touch()
        cfg = dict(comfy_dir=str(self.root / "ComfyUI"), python_exe=str(self.python))
        with patch.object(setup, "_candidates", return_value=list(self.root.rglob("python.exe"))), \
                patch.object(setup, "_run", side_effect=AssertionError):
            with self.assertRaisesRegex(setup.SetupError, "3.12"):
                setup._system_python(None, self.runtime, cfg, self.root)
        self.assertIn("venv", tr(setup.PYTHON_HELP, True))

    def test_automatic_python_detection_and_isolated_invocation(self):
        with patch.object(setup, "_candidates", return_value=[self.python]), \
                patch.object(subprocess, "run") as run:
            run.return_value.stdout = b"1\n"
            self.assertEqual(setup._system_python(None, self.runtime, {}, self.root), self.python)
            self.assertIn("-I", run.call_args.args[0])
            self.assertIn("-B", run.call_args.args[0])
            run.return_value.stdout = b"0\n"
            with self.assertRaises(setup.SetupError):
                setup._system_python(self.python, self.runtime, {}, self.root)

    def test_no_network_during_local_setup_and_reuse(self):
        (self.folder / "wheels").mkdir()
        with patch.object(setup, "_run", side_effect=self.run_fake):
            self.install()
            self.assertTrue(Assistant(self.runtime, []).python.is_relative_to(self.folder))
            self.assertFalse(list(self.root.rglob("escape")))
            pip, = [args for _, args, _ in self.calls if args[:2] == ("-m", "pip")]
            self.assertIn("--no-index", pip)
            self.assertIn("--require-virtualenv", pip)
            self.assertIn("--only-binary=:all:", pip)
            self.calls.clear()
            self.install(python=None)
            self.assertFalse(any(args[0] == "-m" for _, args, _ in self.calls))
        self.assertEqual(self.events[-1][0], 100)
        self.url.assert_not_called()

    def test_local_archive_never_fetched_when_dependencies_allowed(self):
        with patch.object(setup, "_run", side_effect=self.run_fake):
            self.install(download=True)
        self.url.assert_not_called()
        self.assertTrue(any("--index-url" in args for _, args, _ in self.calls))
        self.assertTrue(Assistant(self.runtime, []).model.is_dir())

    def test_confirmed_download_only_uses_fixed_source(self):
        self.url.side_effect = None
        self.url.return_value = io.BytesIO(self.archive.read_bytes())
        with patch.object(setup, "_run", side_effect=self.run_fake):
            self.install(archive=None, download=True)
        self.assertEqual(self.url.call_args.args, (setup.URL,))
        self.assertEqual([p for p, _ in self.events], sorted(p for p, _ in self.events))
        self.assertTrue(all("Operation failed" not in tr(msg, True) for _, msg in self.events))

    def test_corrupt_archive_failure_or_missing_wheels_preserves_profile(self):
        self.profile.write_bytes(b"{}")
        with patch.object(setup, "_run", side_effect=self.run_fake):
            with self.assertRaisesRegex(setup.SetupError, "wheels"):
                self.install()
            self.archive.write_bytes(b"bad checksum")
            with self.assertRaisesRegex(setup.SetupError, "校验"):
                self.install(download=True)
        self.assertEqual(self.profile.read_bytes(), b"{}")
        self.assertFalse(list(self.folder.glob("env-*")))
        self.url.assert_not_called()

    def test_failing_self_test_rolls_back_and_does_not_leak_paths(self):
        self.profile.write_bytes(b"{}")
        with patch.object(setup, "_run", side_effect=self.run_fake), \
                patch.object(setup, "_self_test", side_effect=setup.SetupError(setup.CHECK_FAILED)):
            with self.assertRaises(setup.SetupError) as err:
                self.install(download=True)
        self.assertNotIn(str(self.root), str(err.exception))
        self.assertEqual(json.loads(self.profile.read_bytes()), {})
        self.assertFalse(list(self.folder.glob("env-*")))
        self.assertIsNone(setup.managed(self.folder, {"environment": "../escaped"}))
