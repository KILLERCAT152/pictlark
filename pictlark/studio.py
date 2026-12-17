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

from . import __version__, catalog, probe
from .engine import Engine
from .prompts import Assistant, STYLES

WEB = Path(__file__).resolve().parent.parent / "web"
ACTIVE = {"queued", "running"}
SIZES = {(512, 512), (768, 512), (768, 432), (640, 480), (512, 768), (432, 768), (480, 640)}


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
            folders = catalog.model_folders(data, comfy)
            models, skipped = catalog.scan(folders)
            info = probe.inspect_python(python)
            info.update(comfy=catalog.comfy_ok(comfy), skipped=skipped, compatible=len(models),
                        folders=bool(folders) and all(p.is_dir() for p in folders))
            info["ok"] = info["comfy"] and not info["issue"]
            return info
        finally:
            with self.lock:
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
            return dict(settings=self.settings.copy(), models=self.models.copy(),
                        gpu=gpu, ram_free_mb=ram, ready=not self.issue, message=self.issue,
                        job=self.job.copy() if self.job else None, desktop=self.desktop,
                        language=self.language, version=__version__,
                        revision=self.gallery.revision, skipped=self.skipped,
                        recommend_low=bool(gpu["total_mb"] <= 8192 or gpu["free_mb"] < 6000 or 0 < ram < 5000),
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
            if not model or not catalog.compatible(Path(model["path"])):
                raise ValueError("未找到所选模型，请在设置中检查路径。")
            prompt = short(data.get("prompt"))
            if not prompt:
                raise ValueError("请输入画面描述。")
            negative = short(data.get("negative", ""))
            session = short(data.get("session") or uuid.uuid4().hex, 100)
            if not re.fullmatch(r"[\w-]{1,100}",session):
                raise ValueError("无效会话。")
            style = short(data.get("style","none"), 24)
            low = data.get("low_vram", True)
            if style not in STYLES or type(low) is not bool:
                raise ValueError("生成参数超出可用范围。")
            w = check(data, "width", 512, 432, 768)
            h = check(data, "height", 512, 432, 768)
            if (w,h) not in SIZES:
                raise ValueError("不支持该分辨率。")
            seed = check(data, "seed", -1, -1, 4294967295)
            count = check(data, "count", 1, 1, 4)
            params = dict(model=model["id"], model_name=model["name"], session=session, prompt=prompt,
                          negative=negative, width=w, height=h, style=style, steps=check(data,"steps",20,4,40),
                          cfg=check(data,"cfg",7.0,1,15,float), low_vram=low,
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
                                                Path(cfg["python_exe"]), list(map(Path, cfg["checkpoint_dirs"])))
            self.cancel = threading.Event()
            self.job = dict(id=uuid.uuid4().hex, status="queued", progress=0, message="正在准备绘图",
                            dictionary_warning=self.assistant.dictionary_warning(prompt, negative, bool(base)),
                            session=session, count=count, done=0)
            self.task = threading.Thread(target=self._render, args=(params, Path(model["path"]), base),
                                         name="render", daemon=True)
            self.task.start()
            return self.job.copy()

    def _render(self, params, checkpoint, base):
        started = time.monotonic()
        try:
            with self.lock:
                self.job.update(status="running", progress=1, message="正在理解提示词")
                count = self.job["count"]
            warnings = set()
            desc, pos, neg, translation = self.assistant.compose(
                params["prompt"], params["negative"], params["style"], base, warnings=warnings)
            with self.lock:
                params["dictionary_warning"] = self.job["dictionary_warning"] = "dictionary_partial" in warnings
            for index in range(count):
                if self.cancel.is_set():
                    break

                def progress(percent, msg):
                    with self.lock:
                        self.job.update(progress=max(1, min(99, (100*index+int(percent))//count)), message=msg)

                seed = (params["seed"] + index) % (2**32)
                img = self.engine.generate(checkpoint, pos, neg, params["width"], params["height"],
                                           params["steps"], params["cfg"], seed, params["low_vram"],
                                           progress, self.cancel)
                with self.lock:
                    if self.cancel.is_set():
                        break
                    key = uuid.uuid4().hex
                    item = dict(params, id=key, english=pos, negative_en=neg, description=desc,
                                translator=translation, seed=seed, url="/images/" + key + ".png",
                                created_at=datetime.now().astimezone().isoformat(timespec="seconds"),
                                duration=round(time.monotonic()-started, 2))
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
