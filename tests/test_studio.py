"""Small synthetic headers and fixture images only; no GPU or model needed."""
from http.client import HTTPConnection
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from pictlark import catalog, prompts
from pictlark.httpd import Server
from pictlark.studio import Studio, WEB


def fake_checkpoint(path, dimensions=768):
    shapes = {
        "first_stage_model.encoder.conv_in.weight":[1],
        "model.diffusion_model.input_blocks.0.0.weight":[1,4],
        "cond_stage_model.transformer.text_model.embeddings.token_embedding.weight":[1,dimensions],
        "transformer_blocks.0.attn2.to_k.weight":[1,dimensions],
    }
    h = json.dumps({k:dict(shape=v, data_offsets=[0,2]) for k,v in shapes.items()}).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<Q",len(h)) + h + b"00")


class DummyEngine:
    def __init__(self,*_):
        self.seeds = []

    def generate(self, file, prompt, negative,w,h,steps,cfg,seed,low,progress,cancel):
        self.seeds.append(seed)
        progress(50,"正在绘制 1/2")
        return (WEB/"examples/fox.png").read_bytes()

    def close(self):
        pass


class ServerTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.root = root
        self.app = Studio(root, engine_class=DummyEngine)
        self.addCleanup(self.app.close)
        self.api = Server(self.app)
        self.addCleanup(self.api.server_close)
        self.thread = threading.Thread(target=self.api.serve_forever,args=(.02,),daemon=True)
        self.thread.start()
        self.addCleanup(self.api.shutdown)

    def prepare(self):
        self.comfy = self.root/"ComfyUI 测试"
        (self.comfy/"comfy").mkdir(parents=True)
        for name in ("nodes.py","main.py","comfy/model_detection.py"):
            (self.comfy/name).touch()
        python = self.root/"environment"/"python.exe"
        python.parent.mkdir()
        python.touch()
        self.checkpoint = self.comfy/"models"/"checkpoints"/"example.safetensors"
        fake_checkpoint(self.checkpoint)
        self.app.setup(dict(comfy_dir=str(self.comfy),python_exe=str(python),
                            checkpoint_dirs=[str(self.checkpoint.parent)],output_dir=str(self.root/"gallery")))
        self.data = dict(session="demo-1",prompt="海边的白猫",style="illustration",seed=42,
                         model=self.app.models[0]["id"])

    def call(self,route,data=None,code=200,**headers):
        h = {"Content-Type":"application/json","X-PictLark":"1","Accept-Language":"en"}
        h.update(headers)
        conn = HTTPConnection("127.0.0.1",self.api.server_port,timeout=5)
        try:
            conn.request("GET" if data is None else "POST",route,None if data is None else json.dumps(data),h)
            r=conn.getresponse()
            content=r.read()
            self.assertEqual(r.status,code,(route,content[:200]))
            return json.loads(content) if "json" in r.getheader("Content-Type") else content
        finally:
            conn.close()

    def test_no_settings_onboarding(self):
        data=self.call("/api/status")
        self.assertFalse(data["ready"])
        self.assertIn("ComfyUI",data["message"])
        self.assertIn("请选择",self.call("/api/status",**{"Accept-Language":"zh-CN"})["message"])

    def test_ui_language_persists(self):
        self.call("/api/language",{"language":"en"})
        s=Studio(self.root)
        self.assertEqual(s.language,"en")
        self.call("/api/language",{"language":"fr"},400)
        self.assertEqual(self.call("/api/examples")["items"][0]["title"],"Above the clouds")
        self.assertEqual(self.call("/api/examples",**{"Accept-Language":"zh"})["items"][0]["title"],"日出云海")

    def test_loopback_origin_and_static_allowlist(self):
        self.call("/api/status",code=403,Host="untrusted.invalid")
        self.call("/api/language",{},403,Origin="https://untrusted.invalid")
        self.call("/api/settings",{},403,**{"X-PictLark":""})
        self.call("/api/settings",{},403,**{"Content-Type":"text/plain"})
        self.call("/api/activate",{"key":"wrong"},403)
        self.assertTrue(self.call("/api/activate",{"key":self.api.token, "mode":"ping"})["ok"])
        for path in ["/../pictlark/engine.py","/examples/../../main.py","/api/settings","/images/../setup.py"]:
            self.call(path,code=404)
        self.assertIn(b"PictLark",self.call("/"))

    def test_unsupported_model_and_duplicate_names(self):
        self.prepare()
        other = self.root/"models2"/self.checkpoint.name
        fake_checkpoint(other)
        fake_checkpoint(other.parent/"xl.safetensors", 2048)
        (other.parent/"broken.safetensors").write_bytes(b"\x00" * 128)
        found=catalog.discover([self.checkpoint.parent,other.parent,self.checkpoint.parent])
        self.assertEqual(len(found),2)
        self.assertNotEqual(found[0]["id"],found[1]["id"])
        self.assertNotEqual(found[0]["name"],found[1]["name"])
        self.checkpoint.unlink()
        self.call("/api/generate", self.data,400)

    def test_model_selection_persists_and_requires_explicit_replacement(self):
        self.prepare()
        other = self.root / "another folder" / self.checkpoint.name
        fake_checkpoint(other)
        cfg = dict(self.app.settings, checkpoint_dirs=[str(other.parent), str(self.checkpoint.parent)])
        self.app.setup(cfg)
        chosen = next(m["id"] for m in self.app.models if m["path"] == str(other))
        self.app.setup(dict(cfg, default_model=chosen))
        restarted = Studio(self.root)
        self.addCleanup(restarted.close)
        self.assertEqual(restarted.settings["default_model"], chosen)
        other.unlink()
        missing = Studio(self.root)
        self.addCleanup(missing.close)
        self.assertFalse(missing.status()["ready"])
        self.assertIn("找不到", missing.issue)
        with self.assertRaises(ValueError):
            missing.start(self.data)
        with self.assertRaises(ValueError):
            missing.setup(missing.settings)
        missing.setup(dict(missing.settings, default_model=""))
        self.assertEqual(missing.settings["default_model"], self.data["model"])
        self.assertTrue(missing.status()["ready"])

    def test_never_write_artwork_inside_code_or_runtime(self):
        self.prepare()
        for folder in [WEB.parent, WEB/"examples", self.app.runtime, self.app.runtime/"python"]:
            rejected = self.call("/api/settings", dict(self.app.settings, output_dir=str(folder)), 400)
            self.assertIn("outside",rejected["error"])
        self.assertEqual(self.app.settings["output_dir"], str(self.root/"gallery"))

    def test_invalid_inputs_keep_last_good_configuration(self):
        self.prepare()
        self.call("/api/settings",dict(self.app.settings, output_dir=str(self.comfy/"my images")),400)
        for delta in [dict(seed=True),dict(seed=2**32),dict(steps=99),dict(prompt=" "),
                      dict(count=8),dict(width=900),dict(height=600),dict(low_vram=0),
                      dict(style="ignored"),dict(model="other"),dict(cfg=float("nan"))]:
            self.call("/api/generate",dict(self.data,**delta),400)
        self.assertEqual(self.app.job,None)
        self.assertTrue(self.app.status()["ready"])

    def test_gallery_batch_favorites_and_followups(self):
        self.prepare()
        self.call("/api/generate",dict(self.data,count=2),202)
        self.app.task.join(5)
        self.assertEqual(self.app.job["status"],"completed")
        self.assertEqual(self.app.engine.seeds,[42,43])
        item=self.call("/api/history")["items"][0]
        self.assertEqual(item["prompt"],self.data["prompt"])
        self.assertIn("white cat",item["english"])
        self.assertTrue(self.call(item["url"]).startswith(b"\x89PNG"))
        key=item["id"]
        self.call("/api/favorite",{"id":key,"favorite":True})
        self.assertTrue(self.call("/api/history")["items"][0]["favorite"])
        self.call("/api/generate",dict(self.data,session="not-same",parent_id=key),400)
        self.call("/api/generate",dict(self.data,prompt="a pine tree",parent_id=key),202)
        self.app.task.join(5)
        newest=self.call("/api/history")["items"][0]
        self.assertIn("white cat",newest["english"])
        self.assertIn("a pine tree",newest["english"])
        self.call("/api/remove",{"id":key})
        self.assertEqual(len(self.app.gallery.items()),2)
        self.assertEqual(len(list((self.root/"gallery").rglob("*.png"))),3)

    def test_dictionary_flag_preview_job_status_and_history(self):
        self.prepare()
        prompt = "一只猫恬静地依偎在缀满银杏的藤椅旁"
        self.assertTrue(self.call("/api/prompt-check",{"prompt":prompt})["dictionary_warning"])
        self.assertFalse(self.call("/api/prompt-check",{"prompt":"橘猫"})["dictionary_warning"])
        self.assertIsNone(self.app.engine)
        response = self.call("/api/generate",dict(self.data,prompt=prompt),202)
        self.assertTrue(response["dictionary_warning"])
        self.app.task.join(4)
        self.assertTrue(self.call("/api/status")["job"]["dictionary_warning"])
        self.assertTrue(self.call("/api/history")["items"][0]["dictionary_warning"])

    def test_skip_counts_available_on_save_and_rejection(self):
        self.prepare()
        fake_checkpoint(self.checkpoint.parent/"other.safetensors",2048)
        report = {"total":1,"reasons":{"not_sd15":1}}
        settings = self.app.settings.copy()
        self.assertEqual(self.call("/api/settings",settings)["skipped"],report)
        self.assertEqual(self.call("/api/status")["skipped"],report)
        self.checkpoint.unlink()
        failed = self.call("/api/settings",settings,400)
        self.assertEqual(failed["skipped"],report)
        self.assertNotIn(str(self.root), str(failed))

    def test_unsaved_environment_check_is_read_only(self):
        self.prepare()
        config = self.app.settings_path.read_bytes()
        data = dict(self.app.settings, comfy_dir=str(self.root/"absent"))
        before = set(self.root.rglob("*"))
        with patch("pictlark.probe.inspect_python", return_value=dict(
                python=True,version="3.12.5",torch=True,cuda=False,issue="no_cuda")):
            result = self.call("/api/test-environment",data)
            self.assertFalse(result["comfy"])
            self.assertFalse(result["ok"])
            self.assertEqual(result["compatible"],1)
            self.assertNotIn(str(self.root), str(result))
        self.call("/api/test-environment",dict(data,python_exe="random"),400)
        self.assertFalse(self.app.checking)
        self.assertEqual(before, set(self.root.rglob("*")))
        self.assertEqual(config, self.app.settings_path.read_bytes())
        self.assertIsNone(self.app.engine)
        self.assertIsNone(self.app.job)

    def test_no_network_translation_fallback(self):
        self.assertEqual(prompts.dictionary("cute red fox"),"cute red fox")
        pos=self.app.assistant.compose("一只小猫，赛博朋克","模糊","none")
        self.assertIn("kitten",pos[1])
        self.assertIn("cyberpunk",pos[1])
        self.assertIn("blurry",pos[2])
        self.assertEqual(pos[3],"dictionary")
        with self.assertRaises(ValueError):
            self.app.assistant.compose("一二三四五六七","","none")


if __name__=="__main__":
    unittest.main()
