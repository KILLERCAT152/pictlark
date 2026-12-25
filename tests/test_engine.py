"""Offline subprocess and validation tests, with no GPU or external dependencies."""

import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from pictlark import engine
from pictlark.engine_worker import _offline, _private_writes


# These fixtures never load weights or render an image.
_FAKE_PNG = r'''
import base64, json, os, struct, sys, zlib
from pathlib import Path
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(bytes(16 * 49))) + chunk(b"IEND", b""))
'''

_TEST_WORKER = _FAKE_PNG + r'''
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
    if job["prompt"] == "detail":
        print(json.dumps({"error": "invalid file " + job["checkpoint"]}), flush=True)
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
        self.real_worker = engine._WORKER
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

    def test_exact_split_components_and_default_guidance(self):
        vae = self.models[0] / "vae.safetensors"
        vae.touch()
        encoder = self.models[0] / self.model.name
        self.render(architecture="flux2_dev", encoders=[encoder], vae=vae, cfg=1)
        job = json.loads((self.runtime / "request.json").read_text())
        self.assertEqual(job["architecture"], "flux2_dev")
        self.assertEqual(job["guidance"], 4)
        self.assertEqual(job["checkpoint"], str(self.model))
        self.assertEqual(job["encoders"], [str(encoder)])
        self.assertEqual(job["vae"], str(vae))

    def test_split_validation_before_launch(self):
        vae = self.models[0] / "vae.safetensors"
        vae.touch()
        encoder = self.models[0] / self.model.name
        outside = self.root / "other.safetensors"
        outside.touch()
        params = dict(architecture="flux2_dev", encoders=[encoder], vae=vae, cfg=1)
        for change in (dict(architecture="unknown"), dict(architecture="sdxl"),
                       dict(architecture="flux1_dev"), dict(vae=None), dict(encoders=[]),
                       dict(encoders=[outside]), dict(vae=outside), dict(vae=encoder),
                       dict(encoders=[self.model]), dict(guidance=float("nan")), dict(guidance=-1),
                       dict(cfg=2), dict(width=24), dict(steps=61)):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                self.render(**(params | change))
        self.assertFalse(self.runtime.exists())

    def test_isolated_worker_recovers_with_sd_on_an_old_installation(self):
        # The actual -I worker must locate its packaged adapter, fail before
        # loading the unsupported split weights and still run legacy SD jobs.
        (self.root / "comfy").mkdir()
        (self.root / "comfy_extras").mkdir()
        files = {
            "torch.py": "from contextlib import nullcontext as inference_mode",
            "PIL.py": _FAKE_PNG + """
class Image:
    def fromarray(data): return Image()
    def save(self, out, **kwargs): out.write(png)
""",
            "nodes.py": """
class CLIPTextEncode:
    def encode(self, clip, text): return (text,)
class EmptyLatentImage:
    def generate(self, w, h): return (None,)
class VAEDecode:
    def decode(self, vae, samples): return ([self],)
    def identity(self, *args): return self
    float = cpu = clamp = __mul__ = round = byte = numpy = identity
def common_ksampler(*args): return (None,)
""",
            "comfy/__init__.py": "",
            "comfy/cli_args.py": "from types import SimpleNamespace; args = SimpleNamespace()",
            "comfy/model_management.py": "def unload_all_models(): pass",
            "comfy/sd.py": ("class CLIPType: QWEN_IMAGE = 1\n"
                            "class VAE: throw_exception_if_invalid = None\n"
                            "def load_diffusion_model(*a, **kw): assert False\n"
                            "load_clip = load_diffusion_model\n"
                            "def load_checkpoint_guess_config(*a, **kw): return (1, 2, 3)"),
            "comfy/utils.py": "def set_progress_bar_global_hook(callback): pass",
            "comfy_extras/__init__.py": "",
        }
        for name, contents in files.items():
            (self.root / name).write_text(contents, encoding="utf-8")
        vae = self.models[0] / "vae.safetensors"
        vae.touch()
        with patch.object(engine, "_WORKER", self.real_worker):
            with self.assertRaisesRegex(RuntimeError, "缺少此模型所需的内置节点"):
                self.render(architecture="qwen_image_21_turbo", cfg=1, vae=vae,
                            encoders=[self.models[0] / self.model.name])
            self.assertIsNone(self.engine._process)
            self.assertTrue(self.render(architecture="sd15").startswith(b"\x89PNG"))
            self.assertTrue(self.render(architecture="sdxl").startswith(b"\x89PNG"))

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
        with self.assertRaisesRegex(RuntimeError, "engine.log") as error:
            self.render(prompt="detail")
        self.assertNotIn(str(self.root), str(error.exception))

    def test_private_write_guard(self):
        import os
        inside, outside = self.root / "cache", self.root.parent / "models"
        guard = _private_writes(self.root.resolve())
        guard("open", (str(outside), "r", os.O_RDONLY))
        guard("open", (str(inside), "w", os.O_CREAT))
        guard("os.rename", (str(inside), str(self.root / "new")))
        for event, args in [("open", (str(outside), "r+", os.O_RDWR)), ("os.mkdir", (str(outside),)),
                            ("os.rename", (str(outside), str(inside))), ("os.remove", (str(outside),))]:
            with self.assertRaises(PermissionError):
                guard(event, args)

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
