"""Same-origin loopback API. The only image paths served are library IDs."""
from __future__ import annotations

import http.server
import json
import logging
import os
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import urlsplit
import webbrowser

from .catalog import SettingsError
from .i18n import tr
from .profiles import PROFILES
from .reference import ENCODED_LIMIT
from .studio import Studio, WEB, short

JSON_LIMIT = 65536


class Server(http.server.ThreadingHTTPServer):
    allow_reuse_address = False
    # Both clients may request modules, thumbnails and state at the same time.
    # This is the loopback listen backlog. Rendering stays single-task.
    request_queue_size = 32

    def __init__(self, studio: Studio, port=0):
        self.studio = studio
        self.last_seen = time.monotonic()
        self.viewer = None
        self.token = secrets.token_hex(24)
        # Only one large input may occupy the server while other tabs poll status.
        self.receiving_image = threading.Lock()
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
    protocol_version = "HTTP/1.1"
    timeout = 15
    max_reads = 32
    disable_nagle_algorithm = True

    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        self.reads_left = self.max_reads

    def handle_expect_100(self):
        # No provisional acceptance of uploads before origin and size checks.
        self.en = self.headers.get("Accept-Language", "en").lower().startswith("en")
        self.error(417, "请求格式不正确。")
        return False

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except ConnectionError:
            # Browsers may discard a pooled socket when closing a tab.
            self.close_connection = True

    def reply(self, status, data, mime=None):
        if mime is None:
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
            mime = "application/json; charset=utf-8"
        self.send_response(status)
        self.send_header("Content-Type", mime)
        if status != 204:
            self.send_header("Content-Length", str(len(data)))
        # Reuse a bounded number of ordinary, body-free reads. Never reuse a
        # socket after a write or rejection, where bytes might remain unread.
        self.reads_left -= 1
        connection = [v.lower().strip() for v in self.headers.get_all("Connection", [])]
        if (self.command != "GET" or status != 200 or self.request_version != "HTTP/1.1"
                or self.close_connection or self.reads_left <= 0 or connection not in ([], ["keep-alive"])):
            self.send_header("Connection", "close")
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
            if self.headers.defects or any("\n" in v or "\r" in v for _, v in self.headers.raw_items()):
                return self.error(400, "请求格式不正确。")
            if (self.headers.get_all("Host") != [self.server.host] or
                self.headers.get_all("Origin", []) not in ([], [self.server.url]) or
                self.headers.get_all("Sec-Fetch-Site", []) not in ([], ["same-origin"], ["none"]) or
                (write and (self.headers.get_all("X-PictLark") != ["1"] or
                            len(self.headers.get_all("Content-Type", [])) != 1 or
                            self.headers.get_content_type() != "application/json"))):
                return self.error(403,"禁止访问。")
            if (self.headers.get("Expect") is not None or
                    (not write and (self.headers.get("Transfer-Encoding") is not None
                                    or self.headers.get_all("Content-Length", []) not in ([], ["0"])))):
                return self.error(400,"请求格式不正确。")
            path = urlsplit(self.path).path
            if write:
                return self.read_post(path)
            self.get(path)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except (TypeError, json.JSONDecodeError, UnicodeError, RecursionError):
            self.error(400,"请求格式不正确。")
        except SettingsError as exc:
            self.reply(400, {"error":tr(str(exc),self.en), "skipped":exc.skipped})
        except ValueError as exc:
            self.error(400, str(exc))
        except Exception:
            logging.exception("Request failed")
            self.error(500,"操作未完成，请检查目录权限和本机设置。")

    def read_post(self, path):
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                or not re.fullmatch(r"[0-9]{1,9}", lengths[0])):
            return self.error(400, "请求格式不正确。")
        n = int(lengths[0])
        limit = JSON_LIMIT + (ENCODED_LIMIT if path == "/api/generate" else 0)
        if not 0 < n <= limit:
            return self.error(413, "请求格式不正确。")
        large = n > JSON_LIMIT
        if large and not self.server.receiving_image.acquire(False):
            return self.error(409, "生成中，请稍后再试。")
        try:
            raw = self.rfile.read(n)
            if len(raw) != n:
                raise ValueError("请求格式不正确。")
            body = json.loads(raw.decode("utf-8"))
            del raw
            if not isinstance(body, dict):
                raise ValueError("请求格式不正确。")
            if path != "/api/generate":
                return self.post(path, body)
            job = None if large and self.oversized(body, n) else self.server.studio.start(body)
            del body
        finally:
            if large:
                self.server.receiving_image.release()
        # A client can retry as soon as it sees our reply. Release the upload
        # slot before sending either the rejection or the accepted job.
        if job is None:
            return self.error(413, "请求格式不正确。")
        job["message"] = tr(job["message"], self.en)
        self.reply(202, job)

    @staticmethod
    def oversized(body, n):
        pixels = body.get("reference")
        return not isinstance(pixels, str) or n - len(pixels) > JSON_LIMIT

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
                  "/reference.js":"text/javascript", "/style.css":"text/css",
                  "/favicon.svg":"image/svg+xml", "/favicon.ico":"image/x-icon"}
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
