"""Exercise the wire format, isolated worker and image-to-image sampling without weights."""

import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from pictlark import engine, engine_worker, workflows
from pictlark.profiles import PROFILES
from test_workflows import request


class ReferenceWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.nodes, self.sd, self.utils = Mock(), Mock(), Mock()
        self.nodes.common_ksampler.return_value = ("output",)
        self.nodes.CLIPTextEncode.return_value.encode.return_value = ("positive",)
        self.nodes.ConditioningZeroOut.return_value.zero_out.return_value = ("zero",)
        self.sd.load_checkpoint_guess_config.return_value = (1, 2, 3)
        self.utils.load_torch_file.return_value = ({"fake": 1}, {})

        self.extras = Mock()
        self.extras.CLIPTextEncodeSDXL.return_value = ("dual",)
        self.extras.FluxGuidance.return_value = ("guided",)
        self.extras.ModelSamplingAuraFlow.return_value = ("shifted",)
        self.extras.TextEncodeQwenImage21.return_value = ("pos", "neg", {})
        self.extras.Flux2Scheduler.side_effect = lambda n, w, h: (list(range(n + 1)),)
        self.extras.SamplerCustomAdvanced.return_value = ("output",)
        for name in ("KSamplerSelect", "RandomNoise", "BasicGuider", "CFGGuider"):
            getattr(self.extras, name).return_value = (name,)
        self.enterContext(patch.object(workflows, "_extra",
                                       side_effect=lambda module, name: getattr(self.extras, name)))
        self.enterContext(patch.object(workflows, "_builtin",
                                       return_value=NS(SAMPLERS=["res_multistep"])))

    def build(self, job):
        return workflows.Workflow(job, self.nodes, self.sd, self.utils)

    def test_all_profiles_encode_rgb_and_keep_selected_size_and_steps(self):
        for arch, profile in PROFILES.items():
            self.assertIs(profile["img2img"], True)
            workflow = self.build(request(arch))
            for w, h in profile["sizes"]:
                with self.subTest(architecture=arch, width=w, height=h):
                    job = request(arch, width=w, height=h, denoise=0.5)
                    self.assertEqual(workflow.key, workflows.model_key(job))
                    shape = (1, 16, h // 8, w // 8)
                    if arch in ("sd15", "sdxl"):
                        shape = (1, 4, h // 8, w // 8)
                    elif arch == "qwen_image":
                        shape = (1, 16, 1, h // 8, w // 8)
                    elif arch == "qwen_image_21_turbo":
                        shape = (1, 64, h // 16, w // 16)
                    elif arch.startswith("flux2_"):
                        shape = (1, 128, h // 16, w // 16)
                    pixels = object()
                    expected = {"samples": NS(shape=shape)}
                    encoder = self.nodes.VAEEncode.return_value.encode
                    encoder.return_value = (expected,)
                    latent = workflow.encode_reference(job, pixels)
                    encoder.assert_called_with(workflow.vae, pixels)
                    self.assertIs(latent, expected)
                    self.assertEqual(workflow.sample(job, latent), "output")
                    steps = job["steps"]
                    if arch.startswith("flux2_"):
                        self.extras.Flux2Scheduler.assert_called_with(2 * steps, w, h)
                        call = self.extras.SamplerCustomAdvanced.call_args
                        self.assertEqual(call.args[-2], list(range(steps, 2 * steps + 1)))
                    else:
                        call = self.nodes.common_ksampler.call_args
                        self.assertEqual(call.args[2], steps)
                        self.assertEqual(call.kwargs, {"denoise": 0.5})
                    self.assertIs(call.args[-1], expected)
        self.extras.EmptyFlux2LatentImage.assert_not_called()
        self.extras.EmptySD3LatentImage.assert_not_called()
        self.nodes.EmptyLatentImage.assert_not_called()
        # Uses image-to-image strength instead of resizing the image as a VL prompt.
        self.assertNotIn("images", self.extras.TextEncodeQwenImage21.call_args.kwargs)

    def test_flux2_boundary_strengths_still_sample_all_four_steps(self):
        flow = self.build(request("flux2_klein_4b"))
        for strength, total in ((0.1, 40), (0.55, 7), (1, 4)):
            flow.sample(request("flux2_klein_4b", denoise=strength), {"samples": 1})
            self.extras.Flux2Scheduler.assert_called_with(total, 1248, 832)
            sigmas = self.extras.SamplerCustomAdvanced.call_args.args[-2]
            self.assertEqual(sigmas, list(range(total - 4, total + 1)))

    def test_bad_vae_or_missing_input_never_falls_back_to_text(self):
        job = request("sd15", width=512, height=512)
        flow = self.build(job)
        encode = self.nodes.VAEEncode.return_value.encode
        for shape in ((1, 16, 64, 64), (2, 4, 64, 64), (1, 4, 64, 63)):
            encode.return_value = ({"samples": NS(shape=shape)},)
            with self.assertRaises(workflows.ReferenceEncodingError):
                flow.encode_reference(job, object())
        encode.side_effect = RuntimeError("CUDA out of memory")
        with self.assertRaisesRegex(RuntimeError, "out of memory"):
            flow.encode_reference(job, object())
        with self.assertRaises(workflows.ReferenceEncodingError):
            flow.sample(job | dict(denoise=0.5))
        with self.assertRaises(workflows.ReferenceEncodingError):
            flow.sample(job, {"samples": 1})
        self.nodes.common_ksampler.assert_not_called()


class PipeTests(unittest.TestCase):
    def test_fragmented_header_raw_newlines_and_adjacent_text(self):
        header = b'{"width":16,"height":16,"denoise":0.5}\n'
        rgb = bytes(range(256)) * 3
        chunks = [header[:8], header[8:] + rgb[:4], rgb[4:500], rgb[500:] + b'{"seed":7}\n']
        with patch.object(engine_worker, "_read", side_effect=chunks):
            stream = engine_worker._requests(0)
            self.assertEqual(next(stream)["reference"], rgb)
            self.assertEqual(next(stream), {"seed": 7})

    def test_receiver_rejects_paths_and_malformed_frames(self):
        valid = {"denoise": 0.5, "width": 1024, "height": 1024}
        for job in ({"reference": "/photo.png"}, valid | {"width": 1025}, valid | {"height": -8},
                    valid | {"width": True}, valid | {"denoise": False}, valid | {"denoise": 0}):
            with patch.object(engine_worker, "_read", return_value=json.dumps(job).encode() + b"\n"):
                with self.assertRaises(ValueError):
                    next(engine_worker._requests(0))
        with patch.object(engine_worker, "_read", return_value=b" " * 131073 + b"{}\n"):
            with self.assertRaises(ValueError):
                next(engine_worker._requests(0))

    def test_partial_frame_ends_without_rendering_and_stalled_writer_times_out(self):
        prefix = b'{"width":16,"height":16,"denoise":0.5}\nRGB'
        with patch.object(engine_worker, "_read", side_effect=[prefix, EOFError()]):
            with self.assertRaises(EOFError):
                next(engine_worker._requests(0))
        stream = Mock()
        stream.raw.write.side_effect = BlockingIOError()
        with patch.object(engine.os, "set_blocking"), patch.object(engine, "_STALL_SECONDS", 0):
            with self.assertRaisesRegex(RuntimeError, "长时间无响应"):
                engine._send(stream, {}, b"RGB", threading.Event())

    def test_can_cancel_mid_frame_even_when_pipe_is_full(self):
        cancel = threading.Event()
        stream = Mock()

        def write(data):
            if data[0] == ord("{"):
                return len(data)
            cancel.set()
            return None

        stream.raw.write.side_effect = write
        with patch.object(engine.os, "set_blocking"), self.assertRaisesRegex(RuntimeError, "取消"):
            engine._send(stream, {"denoise": 0.5}, b"RGB", cancel)
        self.assertEqual(stream.raw.write.call_count, 2)


class ReferenceWorkerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.checkpoint = self.root / "test.safetensors"
        self.checkpoint.touch()
        self.runtime = self.root / "private"
        self.engine = engine.Engine(self.runtime, self.root, Path(sys.executable), [self.root])
        self.addCleanup(self.engine.close)
        self.progress = []
        self.args = dict(checkpoint=self.checkpoint, architecture="sdxl", width=1024, height=1024,
                         seed=5, cfg=6, steps=4, prompt="test", negative="", low_vram=True,
                         cancel=threading.Event(), progress=lambda n, text: self.progress.append(text))

    def test_validation_precedes_startup(self):
        rgb = bytes(3 * 1024**2)
        for wrong in (None, "", b"", rgb[:-1], rgb + b"x", str(self.checkpoint), memoryview(rgb)):
            with self.assertRaisesRegex(RuntimeError, "参考图"):
                self.engine.generate(**self.args, reference=wrong, denoise=0.5)
        for bad in (None, False, True, -1, 0, 0.099, 1.1, float("nan"), float("inf"), "0.5"):
            with self.assertRaisesRegex(RuntimeError, "参考图"):
                self.engine.generate(**self.args, reference=rgb, denoise=bad)
        with patch.dict(PROFILES["sdxl"], img2img=False), self.assertRaisesRegex(RuntimeError, "参考图"):
            self.engine.generate(**self.args, reference=rgb, denoise=0.5)
        self.assertFalse(self.runtime.exists())

    def test_actual_worker_with_max_frame_and_legacy_nodes(self):
        # Import the real isolated worker with small stand-ins for GPU libraries.
        (self.root / "comfy").mkdir()
        modules = {
            "comfy/__init__.py": "",
            "comfy/cli_args.py": "from types import SimpleNamespace; args = SimpleNamespace()",
            "comfy/model_management.py": "",
            "comfy/sd.py": "def load_checkpoint_guess_config(*a, **kw): return (1, 2, 3)",
            "comfy/utils.py": "def set_progress_bar_global_hook(callback): pass",
            "torch.py": """
from contextlib import nullcontext as inference_mode
uint8 = object()
class Tensor:
    def reshape(self, *shape):
        assert shape == (1, 1024, 1024, 3)
        return self
    def float(self): return self
    def div_(self, scale):
        assert scale == 255
        return "rgb"
def frombuffer(data, dtype):
    assert data == bytes(range(256)) * 12288 and dtype is uint8
    return Tensor()
""",
            "nodes.py": """
from types import SimpleNamespace
class CLIPTextEncode:
    def encode(self, clip, text): return (text,)
class EmptyLatentImage:
    def generate(self, w, h): return ("empty",)
class VAEEncode:
    def encode(self, vae, pixels):
        assert vae == 3 and pixels == "rgb"
        return ({"samples": SimpleNamespace(shape=(1, 4, 128, 128))},)
def common_ksampler(*args, **kw):
    if args[-1] == "empty":
        assert not kw
    else:
        assert kw == {"denoise": 0.55} and "samples" in args[-1]
    return (None,)
class VAEDecode:
    def decode(self, vae, samples): return ([self],)
    def identity(self, *args): return self
    float = cpu = clamp = __mul__ = round = byte = numpy = identity
""",
            "PIL.py": r"""
import struct, zlib
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
class Image:
    def fromarray(data): return Image()
    def save(self, out, **kwargs):
        out.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
                  + chunk(b"IDAT", zlib.compress(bytes(3073 * 1024))) + chunk(b"IEND", b""))
""",
        }
        for name, code in modules.items():
            (self.root / name).write_text(code, encoding="utf-8")
        original = bytes(range(256)) * 12288
        self.assertTrue(self.engine.generate(**self.args, reference=original, denoise=0.55))
        self.assertIn("正在编码参考图", self.progress)
        first = self.engine._process
        self.progress.clear()
        self.assertTrue(self.engine.generate(**self.args))
        self.assertIs(first, self.engine._process)
        self.assertNotIn("正在编码参考图", self.progress)
        self.engine.close()
        for file in self.runtime.rglob("*"):
            if file.is_file():
                self.assertNotIn(original[:256], file.read_bytes())
        (self.root / "nodes.py").write_text("class VAEDecode: pass", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "内置节点"):
            self.engine.generate(**self.args, reference=original, denoise=0.55)
