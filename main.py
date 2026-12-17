"""Start the local PictLark service and the requested client."""
import argparse
import ctypes
import http.client
import json
import logging
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time

SOURCE = Path(__file__).resolve().parent
IDLE_SECONDS = 600
sys.path.insert(0, str(SOURCE))

from pictlark import catalog
from pictlark.httpd import Server
from pictlark.studio import Studio


def existing(runtime, mode):
    try:
        info = json.loads((runtime / "instance.json").read_text(encoding="utf-8"))
        client = http.client.HTTPConnection("127.0.0.1", int(info["port"]), timeout=4)
        try:
            client.request("POST", "/api/activate", json.dumps({"key":info["key"], "mode":mode}),
                           {"X-PictLark":"1", "Content-Type":"application/json"})
            return client.getresponse().status == 200
        finally:
            client.close()
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return False


def single_instance(runtime, mode):
    """Hold a lock for the lifetime of the service, including startup."""
    lock = (runtime / "server.lock").open("a+b")
    if os.name != "nt":
        import fcntl
    else:
        import msvcrt
    for _ in range(25):
        try:
            lock.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return lock
        except OSError:
            if existing(runtime, mode):
                lock.close()
                return None
            time.sleep(.2)
    lock.close()
    raise RuntimeError("PictLark is still starting. Please try again shortly.\n工作台正在启动，请稍后重试。")


def run():
    p = argparse.ArgumentParser(description="PictLark local image studio")
    p.add_argument("--serve", action="store_true", help="Do not open a client or auto-stop")
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--desktop", action="store_true")
    p.add_argument("--data-dir", type=Path, default=SOURCE.parent if SOURCE.name=="01-Source" else SOURCE/"local")
    opts = p.parse_args()
    root = opts.data_dir.resolve()
    runtime = root / "02-Runtime"
    runtime.mkdir(parents=True, exist_ok=True)
    os.environ["TMP"] = os.environ["TEMP"] = str(runtime / "temp")
    (runtime / "temp").mkdir(exist_ok=True)
    logging.basicConfig(filename=runtime / "app.log", encoding="utf-8", level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s")
    mode = "desktop" if opts.desktop else "browser"
    keeper = single_instance(runtime, "ping" if opts.serve else mode)
    if not keeper:
        return
    app = SOURCE.parent / "PictLark.exe"
    native = os.name == "nt" and app.exists()
    studio = Studio(root, native)
    instance = runtime / "instance.json"
    try:
        with Server(studio, opts.port) as server:
            server.token = secrets.token_hex(24)
            server.timeout = .6
            windows = []
            mutex = threading.Lock()

            def viewer():
                with mutex:
                    windows[:] = [w for w in windows if w.poll() is None]
                    windows.append(subprocess.Popen([str(app), "--window", server.url, str(runtime / "webview")],
                                                    cwd=runtime))
            if native:
                server.viewer = viewer
            catalog.save(instance, {"port":server.server_port, "pid":os.getpid(), "key":server.token})
            if sys.stdout:
                print(server.url, flush=True)
            if not opts.serve:
                server.open(mode)
            while True:
                server.handle_request()
                if opts.serve or studio.busy() or studio.checking or studio.picker_lock.locked():
                    continue
                with mutex:
                    alive = any(w.poll() is None for w in windows)
                if not alive and time.monotonic() - server.last_seen > IDLE_SECONDS:
                    break
    except KeyboardInterrupt:
        pass
    finally:
        instance.unlink(missing_ok=True)
        studio.close()
        keeper.close()


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        logging.exception("PictLark startup")
        if os.name == "nt" and not sys.stderr:
            ctypes.windll.user32.MessageBoxW(0, str(e), "PictLark", 0x10)
        else:
            raise
