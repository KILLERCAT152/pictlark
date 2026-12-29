"""Small synthetic headers and fixture images only; no GPU or model needed."""
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from pictlark import catalog, prompts
from pictlark.httpd import Server
from pictlark.studio import Studio, WEB


from model_fixtures import checkpoint as fake_checkpoint, split


class DummyEngine:
    def __init__(self,*_):
        self.seeds = []

    def generate(self, file, prompt, negative,w,h,steps,cfg,seed,low,progress,cancel,**extras):
        self.last = dict(file=file, prompt=prompt, negative=negative, size=(w, h), cfg=cfg, steps=steps, **extras)
        self.seeds.append(seed)
        progress(50,"正在绘制 1/2")
        return (WEB/"examples/fox.png").read_bytes()

    def close(self):
        pass


class ServerCase(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.root = root
        # Test environments should not discover a contributor's real models or GPU.
        self.enterContext(patch.object(catalog, "candidates", return_value=()))
        self.enterContext(patch.object(catalog.Hardware, "snapshot",
                                       return_value=dict(name="Test", total_mb=8192, free_mb=6500)))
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


class PreviewConnectionTests(ServerCase):
    def connect(self):
        conn = HTTPConnection(self.api.host, timeout=5)
        self.addCleanup(conn.close)
        return conn

    def test_shared_reads_have_a_limit_and_an_exact_length(self):
        conn = self.connect()
        paths = ("/api/history", "/examples/cat.png", "/api/examples", "/favicon.svg")
        with patch.object(self.api.RequestHandlerClass, "max_reads", len(paths)):
            conn.connect()
            first = conn.sock
            for path in paths:
                conn.request("GET", path, headers={"Connection": "keep-alive"})
                self.assertIs(conn.sock, first)
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(response.getheader("Cache-Control"), "no-store")
                self.assertEqual(len(response.read()), int(response.getheader("Content-Length")))
                self.assertEqual(response.will_close, path == paths[-1])
        self.assertIsNone(conn.sock)

    def test_every_read_gets_its_own_language_and_origin_check(self):
        conn = self.connect()
        conn.connect()
        first = conn.sock
        for lang, title in (("en", "Above the clouds"), ("zh", "日出云海")):
            conn.request("GET", "/api/examples", headers={"Accept-Language": lang})
            self.assertIs(conn.sock, first)
            self.assertEqual(json.loads(conn.getresponse().read())["items"][0]["title"], title)
        conn.request("GET", "/api/examples", headers={"Origin": "https://untrusted.invalid"})
        self.assertIs(conn.sock, first)
        response = conn.getresponse()
        self.assertEqual(response.status, 403)
        self.assertTrue(response.will_close)
        response.read()

    def test_ambiguous_requests_errors_and_explicit_close_are_never_pooled(self):
        for path, headers, code in (
            ("/", [("Content-Length", "1")], 400),
            ("/", [("Content-Length", "0"), ("Content-Length", "0")], 400),
            ("/", [("Transfer-Encoding", "chunked")], 400),
            ("/", [("Expect", "100-continue")], 417),
            ("/", [("Host", self.api.host)], 403),
            ("/", [("Connection", "close")], 200),
            ("/", [("Connection", "keep-alive"), ("Connection", "close")], 200),
            ("/unknown", [], 404),
        ):
            with self.subTest(path=path, headers=headers):
                conn = self.connect()
                conn.putrequest("GET", path)
                for key, value in headers:
                    conn.putheader(key, value)
                conn.endheaders()
                response = conn.getresponse()
                self.assertEqual(response.status, code)
                self.assertTrue(response.will_close)
                response.read()

    def test_post_closes_shared_connection_and_starts_one_job(self):
        self.prepare()
        conn = self.connect()
        conn.request("GET", "/api/status")
        first = conn.sock
        conn.getresponse().read()
        conn.request("POST", "/api/generate", json.dumps(self.data),
                     {"Content-Type": "application/json", "X-PictLark": "1"})
        self.assertIs(conn.sock, first)
        response = conn.getresponse()
        self.assertEqual(response.status, 202)
        self.assertTrue(response.will_close)
        response.read()
        self.app.task.join(5)
        self.assertEqual(self.app.engine.seeds, [42])

    def test_idle_browser_connection_expires(self):
        conn = self.connect()
        with patch.object(self.api.RequestHandlerClass, "timeout", 0.3):
            conn.request("GET", "/favicon.svg")
            response = conn.getresponse()
            self.assertFalse(response.will_close)
            response.read()
            self.assertEqual(conn.sock.recv(1), b"")

    def test_duplicate_write_headers_are_rejected_before_upload(self):
        for field in ("X-PictLark", "Content-Type"):
            with self.subTest(field=field):
                conn = self.connect()
                conn.putrequest("POST", "/api/generate")
                headers = {"Content-Type": "application/json", "X-PictLark": "1", "Content-Length": "2"}
                for key, value in headers.items():
                    conn.putheader(key, value)
                conn.putheader(field, headers[field])
                conn.endheaders()
                response = conn.getresponse()
                self.assertEqual(response.status, 403)
                self.assertTrue(response.will_close)
                response.read()
        self.assertIsNone(self.app.job)


class ServerTest(ServerCase):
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
        report = {"total":1,"reasons":{"missing_encoder":1}}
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

    def test_sdxl_defaults_switch_and_quality_negatives(self):
        self.prepare()
        fake_checkpoint(self.checkpoint.parent / "illustration.safetensors", 2048, xl=True)
        report = self.call("/api/settings", self.app.settings)
        xl = next(m for m in report["models"] if m["architecture"] == "sdxl")
        data = dict(self.data, model=xl["id"])
        for error in (dict(width=512, height=512), dict(png_metadata=1), dict(auto_negative="true"),
                      dict(guidance=2.5)):
            self.call("/api/generate", dict(data, **error), 400)
        for delta, neg in (({}, prompts.QUALITY_NEGATIVE), (dict(negative="fog"), "fog"),
                           (dict(auto_negative=False), "")):
            self.call("/api/generate", dict(data, **delta), 202)
            self.app.task.join(5)
            actual = self.app.engine.last
            self.assertEqual(actual["architecture"], "sdxl")
            self.assertEqual(actual["size"], (1024, 1024))
            self.assertEqual(actual["negative"], neg)
        self.call("/api/generate", self.data, 202)
        self.app.task.join(5)
        self.assertEqual(self.app.engine.last["size"], (512, 512))

    def test_chinese_native_and_private_scan(self):
        self.prepare()
        split(self.root / "more", "qwen_image_21_turbo", alias=True)
        cfg = dict(self.app.settings, model_dirs=[str(self.root / "more")])
        before = self.app.settings_path.read_bytes()
        result = self.call("/api/scan-models", cfg)
        self.assertEqual(before, self.app.settings_path.read_bytes())
        self.assertNotIn(str(self.root), str(result))
        self.assertEqual(len(result["models"]), 2)
        with patch("pictlark.catalog.memory_mb", return_value=3200):
            report = self.call("/api/settings", cfg)
        model = next(m for m in report["models"] if m["architecture"] == "qwen_image_21_turbo")
        self.assertTrue(model["risk"])
        self.assertNotIn("path", model)
        text = "请帮我画一张写着“云上茶馆”的木牌，柳絮飘飞"
        data = dict(self.data, model=model["id"], style="none", prompt=text, negative="不要英文或拼音")
        self.assertFalse(self.call("/api/prompt-check", data)["dictionary_warning"])
        self.call("/api/generate", dict(data, cfg=7), 400)
        with patch.object(self.app.assistant, "translate", side_effect=AssertionError):
            self.call("/api/generate", data, 202)
            self.app.task.join(5)
        self.assertEqual(self.app.job["status"], "completed")
        self.assertEqual(self.app.engine.last["prompt"], text)
        self.assertEqual(self.app.engine.last["negative"], data["negative"])
        self.assertEqual(self.app.engine.last["cfg"], 1)
        self.assertEqual(len(self.app.engine.last["encoders"]), 1)
        self.assertFalse(self.app.job["dictionary_warning"])
        Path(self.app.engine.last["vae"]).unlink()
        self.call("/api/generate", data, 400)

    def test_manual_pair_and_flux_guidance(self):
        self.prepare()
        split(self.root / "more", "flux1_dev")
        cfg = dict(self.app.settings, model_dirs=[str(self.root / "more")])
        found = self.call("/api/scan-models", cfg)["components"]
        parts = dict(architecture="flux1_dev", main=found["main"][0]["id"], name="My model",
                     encoders=[part["id"] for part in found["encoders"]], vae=found["vae"][0]["id"])
        bad = dict(parts, encoders=list(reversed(parts["encoders"])))
        self.call("/api/settings", dict(cfg, combinations=[bad]), 400)
        saved = self.call("/api/settings", dict(cfg, combinations=[parts]))
        model = next(m for m in saved["models"] if m["name"] == "My model")
        data = dict(self.data, model=model["id"], guidance=4.25)
        for number in (False, float("nan"), -1, 16):
            self.call("/api/generate", dict(data, guidance=number), 400)
        self.call("/api/generate", data, 202)
        self.app.task.join(5)
        self.assertEqual(self.app.engine.last["guidance"], 4.25)
        self.assertEqual(self.app.engine.last["negative"], "")
        self.assertEqual(self.app.engine.last["size"], (1024, 1024))
        self.assertIn("white cat", self.app.engine.last["prompt"])
        restored = Studio(self.root)
        self.addCleanup(restored.close)
        self.assertEqual(saved["settings"]["combinations"], restored.settings["combinations"])

    def test_png_export_is_opt_in_and_utf8(self):
        self.prepare()
        original = (WEB / "examples/fox.png").read_bytes()
        for enabled in (False, True):
            data = dict(self.data, png_metadata=True) if enabled else self.data
            self.call("/api/generate", data, 202)
            self.app.task.join(5)
            item = self.call("/api/history")["items"][0]
            png = self.call(item["url"])
            if enabled:
                self.assertIn(b"iTXtPictLark", png)
                self.assertIn(data["prompt"].encode(), png)
                self.assertNotIn(str(self.root).encode(), png)
            else:
                self.assertEqual(png, original)

    def test_translation_requires_consent_and_returns_localized_status(self):
        self.call("/api/translation-setup", {"download": 1}, 400)
        self.call("/api/translation-setup", {}, 400)
        self.assertFalse(self.app.checking)
        from pictlark import translation_setup
        entered, proceed = threading.Event(), threading.Event()

        def fail(*args, **kwargs):
            entered.set()
            proceed.wait(4)
            raise translation_setup.SetupError(translation_setup.PYTHON_HELP)

        with patch("pictlark.translation_setup.install", side_effect=fail):
            result = self.call("/api/translation-setup", {"download": True}, 202)
            self.assertEqual(result["status"], "running")
            self.assertTrue(entered.wait(2))
            self.call("/api/translation-setup", {"download": True}, 400)
            self.call("/api/settings", {}, 400)
            proceed.set()
            for _ in range(60):
                status = self.call("/api/status")["translation_setup"]
                if status["status"] != "running":
                    break
                threading.Event().wait(.02)
        self.assertEqual(status["status"], "failed")
        self.assertIn("Python 3.12+", status["message"])
        zh = self.call("/api/status", **{"Accept-Language": "zh"})["translation_setup"]
        self.assertIn("常规 Python", zh["message"])


if __name__=="__main__":
    unittest.main()
