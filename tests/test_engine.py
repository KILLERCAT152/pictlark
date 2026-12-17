"""Offline subprocess and validation tests, with no GPU or external dependencies."""

import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from pictlark import engine
from pictlark.engine_worker import _offline


# This fixture only emulates pipe messages. It never loads a model.
_TEST_WORKER = r'''
import base64, json, os, struct, sys, zlib
from pathlib import Path
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(bytes(16 * 49))) + chunk(b"IEND", b""))
for line in sys.stdin:
    job = json.loads(line)
    job.update(mode=sys.argv[2], offline=os.environ["HF_HUB_OFFLINE"],
               cache=os.environ["TORCH_HOME"], bytecode=sys.dont_write_bytecode)
    Path("request.json").write_text(json.dumps(job))
    print(json.dumps({"progress": 25, "text": "sampling"}), flush=True)
    if job["prompt"] == "wait":
        continue
    if job["prompt"] == "oom":
        print(json.dumps({"error": "CUDA out of memory"}), flush=True)
        continue
    print(json.dumps({"png": base64.b64encode(png).decode()}), flush=True)
'''


class EngineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.runtime = self.root / "runtime"
        self.models = [self.root / "one", self.root / "模型 B"]
        for directory in self.models:
            directory.mkdir()
            (directory / "same.safetensors").touch()
        self.model = self.models[1] / "same.safetensors"
        (self.root / "nodes.py").touch()
        worker = self.root / "fixture.py"
        worker.write_text(_TEST_WORKER, encoding="utf-8")
        self.enterContext(patch.object(engine, "_WORKER", worker))
        self.engine = engine.Engine(self.runtime, self.root, Path(sys.executable), self.models)
        self.addCleanup(self.engine.close)
        self.progress = []
        self.cancel = threading.Event()

    def render(self, **changes):
        params = dict(checkpoint=self.model, prompt="雨\n云", negative="", width=16,
                      height=16, steps=5, cfg=6.5, seed=7, low_vram=False,
                      progress=lambda p, text: self.progress.append(p), cancel=self.cancel)
        return self.engine.generate(**(params | changes))

    def test_exact_path_and_isolated_worker(self):
        self.assertTrue(self.render().startswith(b"\x89PNG"))
        job = json.loads((self.runtime / "request.json").read_text())
        self.assertEqual(Path(job["checkpoint"]), self.model)
        self.assertEqual(job["prompt"], "雨\n云")
        self.assertTrue(job["bytecode"])
        self.assertEqual(job["offline"], "1")
        self.assertTrue(Path(job["cache"]).is_relative_to(self.runtime))
        self.assertEqual(self.progress, [0, 25, 100])

    def test_reuse_restart_and_close(self):
        self.render()
        first = self.engine._process
        self.render()
        self.assertIs(first, self.engine._process)
        self.render(low_vram=True)
        self.assertIsNotNone(first.poll())
        self.assertEqual(json.loads((self.runtime / "request.json").read_text())["mode"], "low")
        second = self.engine._process
        self.engine.close()
        self.engine.close()
        self.assertIsNotNone(second.poll())

    def test_idle_release(self):
        with patch.object(engine, "_IDLE_SECONDS", 0.1):
            self.render()
        self.engine._timer.join(5)
        self.assertIsNone(self.engine._process)

    def test_invalid_input_before_launch(self):
        outside = self.root / "outside.safetensors"
        outside.touch()
        unsafe = self.models[0] / "bad.ckpt"
        unsafe.touch()
        for change in (dict(checkpoint=outside), dict(checkpoint=unsafe),
                       dict(width=17), dict(seed=-1), dict(steps=0), dict(cfg=float("nan"))):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                self.render(**change)
        self.assertFalse(self.runtime.exists())

    def test_cancel_before_launch(self):
        self.cancel.set()
        with self.assertRaisesRegex(RuntimeError, "取消"):
            self.render()
        self.assertIsNone(self.engine._process)

    def test_cancel_while_running(self):
        def progress(value, _text):
            if value == 25:
                self.cancel.set()
        with self.assertRaisesRegex(RuntimeError, "取消"):
            self.render(prompt="wait", progress=progress)
        self.assertIsNone(self.engine._process)

    def test_worker_error_and_bad_dimensions(self):
        with self.assertRaisesRegex(RuntimeError, "显存不足"):
            self.render(prompt="oom")
        with self.assertRaisesRegex(RuntimeError, "PNG"):
            self.render(width=24)

    def test_offline_guard(self):
        for event, args in [
            ("socket.connect", (None, ("192.0.2.1", 443))),
            ("socket.getaddrinfo", ("example.org", 443)),
            ("socket.sendto", (None, ("192.0.2.1", 53))),
        ]:
            with self.assertRaises(PermissionError):
                _offline(event, args)
        _offline("socket.connect", (None, ("127.0.0.1", 1234)))


if __name__ == "__main__":
    unittest.main()
