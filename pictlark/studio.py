"""One render at a time, independent of the number of open windows."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
import uuid

from . import __version__, catalog, png_metadata, probe, translation_setup
from .engine import Engine
from .profiles import PROFILES
from .prompts import Assistant, STYLES
from .reference import read_reference

WEB = Path(__file__).resolve().parent.parent / "web"
ACTIVE = {"queued", "running"}


def public_model(model, gpu, ram):
    result = {key: model[key] for key in ("id", "name", "kind", "architecture", "size_mb")}
    if model.get("source"):
        result["source"] = model["source"]
    # Advisory only. File size is not a measurement of peak memory.
    modern = model["architecture"] != "sd15"
    result["risk"] = modern and (gpu["total_mb"] <= 8192 or gpu["free_mb"] < 6000
                                 or 0 < ram < 6000 or
                                 (ram > 0 and model["size_mb"] + 4096 > ram + gpu["free_mb"]))
    return result


def check(data, key, default, low, high, kind=int):
    value = data.get(key, default)
    if not (type(value) is kind or (kind is float and type(value) is int)) or not low <= value <= high:
        raise ValueError("生成参数超出可用范围。")
    return value


def short(value, maxlen=1000):
    if not isinstance(value, str) or len(value) > maxlen or "\0" in value:
        raise ValueError("文本长度或格式有误。")
    value.encode("utf-8")
    return value.strip()


class Gallery:
    def __init__(self, runtime):
        self.path = runtime / "library.db"
        self.revision = 0
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS works("
                       "id TEXT PRIMARY KEY, path TEXT, item TEXT, favorite INTEGER DEFAULT 0)")
            db.commit()

    def add(self, output, item, png):
        folder = output / item["created_at"][:10]
        if folder.resolve().parent != output.resolve():
            raise ValueError("请选择存放作品的文件夹。")
        folder.mkdir(exist_ok=True, parents=True)
        name = datetime.now().strftime("%H%M%S") + "-" + item["id"][:12]
        file = folder / (name + ".png")
        # Exclusive create prevents replacing any existing artwork, even on a name collision.
        with file.open("xb") as stream:
            try:
                stream.write(png)
                stream.flush()
            except OSError:
                stream.close()
                file.unlink(missing_ok=True)
                raise
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("INSERT INTO works (id,path,item) VALUES (?,?,?)",
                       (item["id"], str(file), json.dumps(item, ensure_ascii=False)))
            db.commit()
            self.revision += 1

    def items(self):
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT item,favorite FROM works ORDER BY rowid DESC")
            return [dict(json.loads(item), favorite=bool(favorite)) for item, favorite in rows]

    def get(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT item,path FROM works WHERE id=?", (short(key, 64),)).fetchone()
        if not row:
            raise ValueError("作品不存在或已移除。")
        return json.loads(row[0]), Path(row[1])

    def update(self, key, favorite=None):
        with closing(sqlite3.connect(self.path)) as db:
            if favorite is None:
                n = db.execute("DELETE FROM works WHERE id=?", (key,))
            elif type(favorite) is bool:
                n = db.execute("UPDATE works SET favorite=? WHERE id=?", (int(favorite), key))
            else:
                raise ValueError("无效操作。")
            if not n.rowcount:
                raise ValueError("作品不存在或已移除。")
            db.commit()
            self.revision += 1


class Studio:
    def __init__(self, root, desktop=False, engine_class=Engine):
        self.root = Path(root).resolve()
        self.runtime = self.root / "02-Runtime"
        self.runtime.mkdir(exist_ok=True, parents=True)
        self.settings_path = self.runtime / "settings.json"
        self.lang_path = self.runtime / "language.json"
        self.lock = threading.RLock()
        self.desktop = desktop
        self.picker_lock = threading.Lock()
        self.checking = False
        self.translation_setup = dict(status="idle", progress=0, message="")
        self.gallery = Gallery(self.runtime)
        self.hardware = catalog.Hardware()
        self.examples = json.loads((WEB / "examples/catalog.json").read_text(encoding="utf-8"))
        self.assistant = Assistant(self.runtime, self.examples)
        self.engine_class = engine_class
        self.engine = self.job = self.task = None
        self.cancel = threading.Event()
        self.language = "auto"
        try:
            lang = json.loads(self.lang_path.read_text(encoding="utf-8-sig"))
            if lang in ("en", "zh"):
                self.language = lang
        except (OSError, ValueError):
            pass
        try:
            cfg = json.loads(self.settings_path.read_text(encoding="utf-8-sig")) if self.settings_path.exists() else catalog.initial(self.root)
            self.settings, self.models, self.issue, self.skipped = catalog.configure(cfg, strict=False)
            self.validate_output(self.settings)
        except (OSError, ValueError):
            self.settings, self.models, self.issue, self.skipped = catalog.configure(catalog.initial(self.root), strict=False)
            self.issue = "请检查本机设置。"

    def validate_output(self, config):
        output = Path(config["output_dir"]).resolve()
        if catalog.protected_output(output, config):
            raise ValueError("作品目录不能放在模型、ComfyUI 或 Python 目录内。")
        source = WEB.parent.resolve()
        if (output.is_relative_to(self.runtime.resolve()) or
            (output.is_relative_to(source) and not output.is_relative_to(source / "local"))):
            raise ValueError("请将作品保存在项目源码和运行环境以外的目录。")

    def set_language(self, language):
        if language not in ("en","zh","auto"):
            raise ValueError("无效操作。")
        with self.lock:
            catalog.save(self.lang_path, language)
            self.language = language

    def test_environment(self, data):
        with self.lock:
            if self.busy():
                raise ValueError("生成中，请稍后再试。")
            if self.checking:
                raise ValueError("正在检查环境，请稍后再试。")
            self.checking = True
        try:
            comfy = catalog.local(data.get("comfy_dir", ""))
            python = catalog.interpreter(data.get("python_exe", ""))
            folders = catalog.model_folders(data, comfy) + catalog.folders(data, "model_dirs")
            report = catalog.inventory(data)
            configured = [p for p in folders if not comfy or p != comfy / "models/checkpoints"]
            info = probe.inspect_python(python)
            info.update(comfy=catalog.comfy_ok(comfy), skipped=report["skipped"],
                        compatible=len(report["models"]), folders=all(p.is_dir() for p in configured)
                        and any(p.is_dir() for dirs in catalog.roots_for(data).values() for p in dirs))
            info["ok"] = info["comfy"] and not info["issue"]
            return info
        finally:
            with self.lock:
                self.checking = False

    def scan_models(self, data):
        result = catalog.inventory(data)
        gpu, ram = self.hardware.snapshot(), catalog.memory_mb()
        result["models"] = [public_model(m, gpu, ram) for m in result["models"]]
        for entries in result["components"].values():
            for component in entries:
                del component["path"]
        return result

    def setup_translation(self, data):
        with self.lock:
            if self.busy():
                raise ValueError("生成中，请稍后再试。")
            if self.checking:
                raise ValueError("正在检查环境，请稍后再试。")
            options = translation_setup.options(data)
            self.checking = True
            self.translation_setup = dict(status="running", progress=1, message="正在检查翻译环境。")
            threading.Thread(target=self._install_translation, args=(options,),
                             name="translation-setup", daemon=True).start()
            return self.translation_setup.copy()

    def _install_translation(self, options):
        def progress(percent, message):
            with self.lock:
                self.translation_setup.update(progress=percent, message=message)
        error = ""
        try:
            translation_setup.install(self.runtime, self.settings, progress=progress, **options)
            assistant = Assistant(self.runtime, self.examples)
            if not assistant.python:
                raise translation_setup.SetupError("离线翻译自检失败，请重新配置。")
        except translation_setup.SetupError as exc:
            error = str(exc)
        except Exception:
            error = "配置失败，请检查目录权限和剩余空间。"
        with self.lock:
            if error:
                self.translation_setup.update(status="failed", message=error)
            else:
                self.assistant = assistant
                self.translation_setup.update(status="completed", progress=100, message="离线翻译已启用。")
            self.checking = False

    def setup(self, data):
        with self.lock:
            if self.checking:
                raise ValueError("正在检查环境，请稍后再试。")
            if self.busy():
                raise ValueError("生成中，请稍后再试。")
            config, models, issue, skipped = catalog.configure(data)
            self.validate_output(config)
            catalog.save(self.settings_path, config)
            if self.engine:
                self.engine.close()
                self.engine = None
            self.settings, self.models, self.issue, self.skipped = config, models, issue, skipped

    def status(self):
        gpu = self.hardware.snapshot()
        ram = catalog.memory_mb()
        with self.lock:
            return dict(settings=self.settings.copy(), profiles=PROFILES,
                        models=[public_model(m, gpu, ram) for m in self.models],
                        gpu=gpu, ram_free_mb=ram, ready=not self.issue, message=self.issue,
                        job=self.job.copy() if self.job else None, desktop=self.desktop,
                        language=self.language, version=__version__,
                        revision=self.gallery.revision, skipped=self.skipped,
                        recommend_low=bool(gpu["total_mb"] <= 8192 or gpu["free_mb"] < 6000 or 0 < ram < 5000),
                        translation_setup=self.translation_setup.copy(),
                        translation="local" if self.assistant.python else "dictionary")

    def busy(self):
        return bool(self.job and self.job["status"] in ACTIVE)

    def start(self, data):
        with self.lock:
            if self.checking:
                raise ValueError("正在检查环境，请稍后再试。")
            if self.busy():
                raise ValueError("生成中，请稍后再试。")
            if self.issue:
                raise ValueError(self.issue)
            self.validate_output(self.settings)
            model = next((m for m in self.models if m["id"] == data.get("model")), None)
            roots = catalog.roots_for(self.settings)
            if not model or not catalog.verify(model, roots):
                raise ValueError("未找到所选模型，请在设置中检查路径。")
            arch = model["architecture"]
            profile = PROFILES[arch]
            prompt = short(data.get("prompt"))
            if not prompt:
                raise ValueError("请输入画面描述。")
            negative = short(data.get("negative", ""))
            session = short(data.get("session") or uuid.uuid4().hex, 100)
            if not re.fullmatch(r"[\w-]{1,100}",session):
                raise ValueError("无效会话。")
            style = short(data.get("style","none"), 24)
            low = data.get("low_vram", True)
            quality = data.get("auto_negative", True)
            metadata = data.get("png_metadata", False)
            if style not in STYLES or any(type(flag) is not bool for flag in (low, quality, metadata)):
                raise ValueError("生成参数超出可用范围。")
            w = check(data, "width", profile["sizes"][0][0], 432, 1536)
            h = check(data, "height", profile["sizes"][0][1], 432, 1536)
            if [w, h] not in profile["sizes"]:
                raise ValueError("不支持该分辨率。")
            reference, denoise = read_reference(data, profile, w, h)
            cfg_scale = check(data, "cfg", profile["cfg"], 1, 15, float)
            guidance = profile["guidance"]
            if guidance is not None:
                guidance = check(data, "guidance", guidance, 0, 15, float)
            elif data.get("guidance") is not None:
                raise ValueError("生成参数超出可用范围。")
            if profile["fixed_cfg"] and cfg_scale != profile["cfg"]:
                raise ValueError("生成参数超出可用范围。")
            seed = check(data, "seed", -1, -1, 4294967295)
            count = check(data, "count", 1, 1, 4)
            job_id = uuid.uuid4().hex
            mode = "img2img" if reference is not None else "txt2img"
            params = dict(model=model["id"], model_name=model["name"], session=session, prompt=prompt,
                          job_id=job_id, mode=mode, denoise=denoise,
                          negative=negative, width=w, height=h, style=style, architecture=arch,
                          steps=check(data, "steps", profile["steps"], 1, 60), guidance=guidance,
                          cfg=cfg_scale, low_vram=low, auto_negative=quality, png_metadata=metadata,
                          sampler=profile["sampler"], scheduler=profile["scheduler"],
                          seed=seed if seed >= 0 else secrets.randbits(32))
            base = ""
            if data.get("parent_id"):
                parent, _ = self.gallery.get(data["parent_id"])
                if parent["session"] != session:
                    raise ValueError("无效会话。")
                base = parent.get("description", parent["english"])
                params["parent_id"] = parent["id"]
            if self.engine is None:
                cfg = self.settings
                self.engine = self.engine_class(self.runtime / "engine", Path(cfg["comfy_dir"]),
                                                Path(cfg["python_exe"]), [p for dirs in roots.values() for p in dirs])
            self.cancel = threading.Event()
            self.job = dict(id=job_id, mode=mode, status="queued", progress=0, message="正在准备绘图",
                            dictionary_warning=not profile["native"] and
                            self.assistant.dictionary_warning(prompt, negative, bool(base)),
                            session=session, count=count, done=0)
            # Never put reference pixels into params, which is copied to the gallery.
            self.task = threading.Thread(target=self._render, args=(params, model, base, reference),
                                         name="render", daemon=True)
            self.task.start()
            return self.job.copy()

    def _render(self, params, model, base, reference):
        started = time.monotonic()
        try:
            with self.lock:
                self.job.update(status="running", progress=1, message="正在理解提示词")
                count = self.job["count"]
            warnings = set()
            profile = PROFILES[params["architecture"]]
            desc, pos, neg, translation = self.assistant.compose(
                params["prompt"], params["negative"], params["style"], base, warnings=warnings,
                native=profile["native"], auto_negative=params["auto_negative"] and profile["auto_negative"])
            with self.lock:
                params["dictionary_warning"] = self.job["dictionary_warning"] = "dictionary_partial" in warnings
            for index in range(count):
                if self.cancel.is_set():
                    break

                def progress(percent, msg):
                    with self.lock:
                        self.job.update(progress=max(1, min(99, (100*index+int(percent))//count)), message=msg)

                seed = (params["seed"] + index) % (2**32)
                img = self.engine.generate(Path(model["path"]), pos, neg, params["width"], params["height"],
                                           params["steps"], params["cfg"], seed, params["low_vram"],
                                           progress, self.cancel, architecture=params["architecture"],
                                           encoders=model.get("encoders", ()), vae=model.get("vae"),
                                           guidance=params["guidance"], reference=reference,
                                           denoise=params["denoise"])
                with self.lock:
                    if self.cancel.is_set():
                        break
                    key = uuid.uuid4().hex
                    item = dict(params, id=key, english=pos, negative_en=neg, description=desc,
                                translator=translation, seed=seed, url="/images/" + key + ".png",
                                created_at=datetime.now().astimezone().isoformat(timespec="seconds"),
                                duration=round(time.monotonic()-started, 2))
                    if params["png_metadata"]:
                        img = png_metadata.embed(img, item)
                    self.validate_output(self.settings)
                    self.gallery.add(Path(self.settings["output_dir"]), item, img)
                    self.job.update(done=index+1)
                    started = time.monotonic()
            with self.lock:
                if self.cancel.is_set():
                    self.job.update(status="cancelled", message="已取消生成。")
                else:
                    self.job.update(status="completed", progress=100, message="生成完成")
        except Exception as exc:
            with self.lock:
                if self.cancel.is_set():
                    self.job.update(status="cancelled", message="已取消生成。")
                else:
                    error = str(exc) if isinstance(exc, (ValueError,RuntimeError)) else "写入作品失败，请检查目录权限和剩余空间。"
                    self.job.update(status="failed", message=error)

    def interrupt(self, key):
        with self.lock:
            if not self.job or key != self.job["id"]:
                raise ValueError("无效操作。")
            if self.busy():
                self.cancel.set()

    def close(self):
        self.cancel.set()
        if self.task:
            self.task.join(timeout=3)
        if self.engine:
            self.engine.close()
