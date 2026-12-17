"""Synthetic safetensors headers and mocked environment diagnostics only."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pictlark import catalog, probe


def checkpoint(file, channels=768, vae=True):
    shapes = {
        "model.diffusion_model.input_blocks.0.0.weight": [1,4],
        "cond_stage_model.transformer.text_model.embeddings.token_embedding.weight": [1,channels],
        "transformer.attn2.to_k.weight": [1,channels],
    }
    if vae:
        shapes["first_stage_model.encoder.conv_in.weight"] = [1]
    h = json.dumps({name:{"data_offsets":[0,1],"shape":shape} for name,shape in shapes.items()}).encode()
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_bytes(struct.pack("<Q",len(h)) + h + b"x")


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def test_skips_are_counted_once_per_path(self):
        folder = self.root / "nested"
        checkpoint(folder/"good.safetensors")
        checkpoint(folder/"xl.safetensors",2048)
        checkpoint(folder/"vae-less.SAFETENSORS",vae=False)
        (folder/"corrupt.safetensors").write_bytes(b"not a header")
        (folder/"ignore.ckpt").touch()
        models, summary = catalog.scan([self.root, folder, self.root])
        self.assertEqual([m["name"] for m in models], ["good"])
        self.assertEqual(summary, {"total":3,"reasons":{"not_sd15":1,"missing_vae":1,"invalid_file":1}})
        self.assertNotIn(str(self.root),str(summary))

    def test_all_unsupported_and_unreadable(self):
        checkpoint(self.root/"xl.safetensors",1280)
        self.assertEqual(catalog.scan([self.root])[1],{"total":1,"reasons":{"not_sd15":1}})
        with patch.object(Path,"open",side_effect=PermissionError):
            self.assertEqual(catalog.scan([self.root])[1]["reasons"],{"unreadable":1})
        self.assertEqual(catalog.scan([]),([],{"total":0,"reasons":{}}))

    def test_aki_single_and_double_wrapped_folders(self):
        for count in (1,2):
            base = self.root / str(count)
            aki = base.joinpath(*(["ComfyUI-aki-v3.2"]*count))
            comfy = aki/"ComfyUI"
            (comfy/"comfy").mkdir(parents=True)
            for name in ("nodes.py","main.py","comfy/model_detection.py"):
                (comfy/name).touch()
            python = aki/"python"/"python.exe"
            python.parent.mkdir()
            python.touch()
            with patch.dict(os.environ,COMFYUI_HOME=str(base)):
                cfg = catalog.initial(self.root)
                self.assertEqual(cfg["comfy_dir"],str(comfy))
                self.assertEqual(cfg["python_exe"],str(python))
                self.assertEqual(cfg["checkpoint_dirs"],[str(comfy/"models/checkpoints")])

    def test_nvidia_smi_fallback(self):
        tool = self.root / "NVIDIA Corporation/NVSMI/nvidia-smi.exe"
        tool.parent.mkdir(parents=True)
        tool.touch()
        with patch.dict(os.environ,ProgramFiles=str(self.root)), patch("pictlark.catalog.shutil.which",return_value=None):
            self.assertEqual(catalog.Hardware().exe,str(tool))

    def test_probe_explains_python_torch_and_cuda(self):
        exe = self.root/"python.exe"
        self.assertEqual(probe.inspect_python(exe)["issue"],"missing_python")
        exe.touch()
        for minor, torch, cuda, issue in [(11,False,False,"old_python"),(12,False,False,"no_torch"),
                                          (12,True,False,"no_cuda"),(13,True,True,"")]:
            with self.subTest(issue=issue), patch("pictlark.probe.subprocess.run") as run:
                run.return_value.stdout = json.dumps({"version":[3,minor,1],"torch":torch,"cuda":cuda}).encode()
                result = probe.inspect_python(exe)
                self.assertEqual(result["issue"],issue)
                self.assertEqual(result["version"],f"3.{minor}.1")
                self.assertIn("-B",run.call_args.args[0])
                self.assertIn("-I",run.call_args.args[0])
                self.assertNotIn(str(exe),str(result))
        with patch("pictlark.probe.subprocess.run",side_effect=subprocess.TimeoutExpired("test",1)):
            self.assertEqual(probe.inspect_python(exe)["issue"],"timeout")
        with patch("pictlark.probe.subprocess.run",side_effect=OSError("private-path")):
            self.assertEqual(probe.inspect_python(exe)["issue"],"python_failed")

    def test_probe_rejects_writes(self):
        probe._readonly("open", ("test", "r", os.O_RDONLY))
        for event, args in [("open",("test","w",os.O_WRONLY|os.O_CREAT)), ("os.mkdir",("test",)),
                            ("os.remove",("test",)), ("socket.connect",())]:
            with self.assertRaises(PermissionError):
                probe._readonly(event,args)


if __name__ == "__main__":
    unittest.main()
