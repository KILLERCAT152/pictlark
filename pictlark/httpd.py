"""Same-origin loopback API. The only image paths served are library IDs."""
from __future__ import annotations

import http.server
import json
import logging
import os
from pathlib import Path
import re
import secrets
import time
from urllib.parse import urlsplit
import webbrowser

from .catalog import SettingsError
from .i18n import tr
from .profiles import PROFILES
from .studio import Studio, WEB, short


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False

    def __init__(self, studio: Studio, port=0):
        self.studio = studio
        self.last_seen = time.monotonic()
        self.viewer = None
        self.token = secrets.token_hex(24)
        super().__init__(("127.0.0.1", port), Handler)
        self.host = "127.0.0.1:" + str(self.server_port)
        self.url = "http://" + self.host

    def open(self, mode):
        if mode == "desktop" and self.viewer:
            return self.viewer()
        if not webbrowser.open(self.url):
            raise ValueError("无法打开，请检查默认浏览器或文件夹路径。")

    def pick(self, target):
        if target not in ("comfy_dir", "python_exe", "checkpoint_dirs", "output_dir",
                          "model_dirs", "translation_archive", "translation_python"):
            raise ValueError("无效操作。")
        if not self.studio.picker_lock.acquire(False):
            raise ValueError("选择窗口已打开。")
        try:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            try:
                root.withdraw()
                root.attributes("-topmost", True)
                if target == "translation_archive":
                    return filedialog.askopenfilename(parent=root,
                        filetypes=[("Argos model", "*.argosmodel")]) or ""
                if target in ("python_exe", "translation_python"):
                    return filedialog.askopenfilename(parent=root, filetypes=[("Python","python*.exe"), ("All", "*")]) or ""
                return filedialog.askdirectory(parent=root) or ""
            finally:
                root.destroy()
        except Exception:
            raise ValueError("无法打开文件选择器，请手动填写路径。") from None
        finally:
            self.studio.picker_lock.release()


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "PictLark"
    sys_version = ""

    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def reply(self, status, data, mime=None):
        if mime is None:
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
            mime = "application/json; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; "
            "object-src 'none'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        if data:
            self.wfile.write(data)

    def error(self, code, msg):
        self.reply(code, {"error":tr(msg,self.en)})

    def state(self):
        data = self.server.studio.status()
        data["message"] = tr(data["message"],self.en)
        setup = data["translation_setup"]
        setup["message"] = tr(setup["message"], self.en)
        if data["job"]:
            data["job"]["message"] = tr(data["job"]["message"],self.en)
        return data

    def do_GET(self):
        self.request_api(False)

    def do_POST(self):
        self.request_api(True)

    def request_api(self, write):
        self.en = self.headers.get("Accept-Language", "en").lower().startswith("en")
        try:
            if (self.headers.get("Host") != self.server.host or
                self.headers.get("Origin",self.server.url) != self.server.url or
                self.headers.get("Sec-Fetch-Site","none") not in ("same-origin","none") or
                (write and (self.headers.get("X-PictLark") != "1" or
                            self.headers.get_content_type() != "application/json"))):
                return self.error(403,"禁止访问。")
            path = urlsplit(self.path).path
            if write:
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 < n <= 65536:
                    return self.error(413,"请求格式不正确。")
                body = json.loads(self.rfile.read(n))
                if not isinstance(body, dict):
                    return self.error(400,"请求格式不正确。")
                return self.post(path, body)
            self.get(path)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError, TimeoutError):
            pass
        except (TypeError, json.JSONDecodeError, UnicodeError, RecursionError):
            self.error(400,"请求格式不正确。")
        except SettingsError as exc:
            self.reply(400, {"error":tr(str(exc),self.en), "skipped":exc.skipped})
        except ValueError as exc:
            self.error(400, str(exc))
        except Exception:
            logging.exception("Request failed")
            self.error(500,"操作未完成，请检查目录权限和本机设置。")

    def get(self, path):
        s = self.server.studio
        if path == "/api/status":
            self.server.last_seen = time.monotonic()
            return self.reply(200, self.state())
        if path == "/api/history":
            return self.reply(200, {"items":s.gallery.items()})
        if path == "/api/examples":
            items = []
            for example in s.examples:
                fields = {k:v for k,v in example.items() if k not in {"title_en","title_zh","prompt_zh"}}
                fields.update(title=example["title_en" if self.en else "title_zh"],
                              prompt=example["prompt" if self.en else "prompt_zh"])
                items.append(fields)
            return self.reply(200, {"items":items})
        match = re.fullmatch(r"/images/([a-f0-9]{32})\.png",path)
        if match:
            _, file = s.gallery.get(match[1])
            if not file.is_file() or file.is_symlink() or file.stat().st_size > 32 * 1024**2:
                return self.error(404,"作品不存在或已移除。")
            return self.reply(200,file.read_bytes(),"image/png")
        static = {"/":"text/html", "/index.html":"text/html", "/app.js":"text/javascript",
                  "/style.css":"text/css", "/favicon.svg":"image/svg+xml", "/favicon.ico":"image/x-icon"}
        if path in static or re.fullmatch("/examples/[a-z0-9_-]+[.]png",path):
            file = WEB / (path[1:] or "index.html")
            if file.is_file():
                return self.reply(200, file.read_bytes(), static.get(path,"image/png"))
            if path.startswith("/favicon."):
                return self.reply(204,b"","image/x-icon")
        self.error(404,"未找到。")

    def post(self, path, body):
        s = self.server.studio
        if path == "/api/test-environment":
            return self.reply(200, s.test_environment(body))
        if path == "/api/scan-models":
            return self.reply(200, s.scan_models(body))
        if path == "/api/translation-setup":
            setup = s.setup_translation(body)
            setup["message"] = tr(setup["message"], self.en)
            return self.reply(202, setup)
        if path == "/api/prompt-check":
            model = next((m for m in s.models if m["id"] == body.get("model")), None)
            native = model and PROFILES[model["architecture"]]["native"]
            warning = not native and s.assistant.dictionary_warning(
                short(body.get("prompt", "")), short(body.get("negative", "")), bool(body.get("followup")))
            return self.reply(200, {"dictionary_warning": warning})
        if path == "/api/settings":
            s.setup(body)
            return self.reply(200,self.state())
        if path == "/api/generate":
            job = s.start(body)
            job["message"] = tr(job["message"],self.en)
            return self.reply(202,job)
        if path == "/api/activate":
            if not secrets.compare_digest(str(body.get("key", "")).encode(),self.server.token.encode()):
                return self.error(403,"禁止访问。")
            self.server.last_seen = time.monotonic()
            if body.get("mode") in ("desktop","browser"):
                self.server.open(body["mode"])
        elif path == "/api/language":
            s.set_language(body.get("language"))
        elif path == "/api/favorite":
            if type(body.get("favorite")) is not bool:
                raise ValueError("无效操作。")
            s.gallery.update(body.get("id"), body["favorite"])
        elif path == "/api/remove":
            s.gallery.update(body.get("id"))
        elif path == "/api/cancel":
            s.interrupt(body.get("id"))
        elif path == "/api/browse":
            return self.reply(200, {"path":self.server.pick(body.get("target"))})
        elif path == "/api/open-output":
            s.validate_output(s.settings)
            output = Path(s.settings["output_dir"])
            output.mkdir(exist_ok=True, parents=True)
            if os.name == "nt":
                os.startfile(output)
            else:
                webbrowser.open(output.as_uri())
        elif path == "/api/open-browser":
            self.server.open("browser")
        else:
            return self.error(404,"未找到。")
        self.reply(200,{"ok":True})
