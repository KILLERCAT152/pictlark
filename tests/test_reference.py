"""Image input remains transient across the loopback server, gallery and PNG export."""
import base64
from http.client import HTTPConnection
import json
import threading
from unittest.mock import patch

from model_fixtures import checkpoint
from pictlark.httpd import JSON_LIMIT
from pictlark.profiles import PROFILES
from pictlark.reference import ENCODED_LIMIT
from test_png_metadata import chunks
from test_studio import ServerCase


def pixels(w=512, h=512):
    return bytes(range(256)) * (w * h * 3 // 256)


def encoded(w=512, h=512):
    return base64.b64encode(pixels(w, h)).decode("ascii")


class ImageInputTests(ServerCase):
    def setUp(self):
        super().setUp()
        self.prepare()
        self.request = dict(self.data, reference=encoded(), denoise=0.55)

    def test_batch_and_metadata_never_persist_pixels_or_private_ids(self):
        job = self.call("/api/generate", dict(self.request, count=2, png_metadata=True), 202)
        self.app.task.join(5)
        self.assertEqual(self.app.job["status"], "completed")
        self.assertEqual(self.app.engine.seeds, [42, 43])
        self.assertEqual(self.app.engine.last["reference"], pixels())
        self.assertEqual(self.app.engine.last["denoise"], 0.55)
        self.assertEqual(job["mode"], "img2img")
        history = self.call("/api/history")["items"]
        self.assertEqual(len(history), 2)
        for record in (job, self.call("/api/status")["job"], *history):
            self.assertNotIn("reference", record)
            self.assertNotIn(self.request["reference"][:120], json.dumps(record))
        for item in history:
            self.assertEqual(item["job_id"], job["id"])
            self.assertEqual(item["mode"], "img2img")
            self.assertEqual(item["denoise"], 0.55)
            png = self.call(item["url"])
            info, = [json.loads(data[13:]) for tag, data, _ in chunks(png) if tag == b"iTXt"]
            self.assertEqual((info["mode"], info["denoise"]), ("img2img", 0.55))
            for private in ("reference", "job_id", "session", "url"):
                self.assertNotIn(private, info)
        for path in self.app.runtime.rglob("*"):
            if path.is_file():
                self.assertNotIn(self.request["reference"][:120].encode(), path.read_bytes())
                self.assertNotIn(pixels()[:256], path.read_bytes())

    def test_largest_supported_rgb_frame_and_strength_bounds(self):
        checkpoint(self.checkpoint.parent / "large.safetensors", 2048, xl=True)
        self.app.setup(self.app.settings)
        xl = next(m for m in self.app.models if m["architecture"] == "sdxl")
        image = encoded(1024, 1024)
        self.assertEqual(len(image), ENCODED_LIMIT)
        for strength in (0.1, 1):
            self.call("/api/generate", dict(self.data, model=xl["id"], reference=image,
                                            denoise=strength), 202)
            self.app.task.join(5)
            self.assertEqual(self.app.engine.last["reference"], pixels(1024, 1024))
            self.assertEqual(self.app.engine.last["denoise"], strength)
        self.assertFalse(any(t == b"iTXt" for t, _, _ in chunks(
            self.call(self.app.gallery.items()[0]["url"]))))

    def test_reject_non_pixel_sources_invalid_base64_and_bad_strength(self):
        good = self.request["reference"]
        for value in (None, False, [], {}, "file:///image", "/images/123.png", "https://example.invalid",
                      "data:image/png;base64,AAA=", "", good[:-4], "!" + good[1:],
                      good[:-1] + "=", "界" + good[1:]):
            with self.subTest(kind=type(value).__name__, length=len(str(value))):
                out = self.call("/api/generate", dict(self.request, reference=value), 400)
                self.assertIn("reference image", out["error"])
        for value in (True, None, -1, 0, 0.0999, 1.01, float("nan"), float("inf"), "0.55"):
            with self.subTest(value=value):
                self.call("/api/generate", dict(self.request, denoise=value), 400)
        self.assertIsNone(self.app.engine)
        self.assertIsNone(self.app.job)

    def test_never_silently_drop_mode_or_mix_prompt_continuation(self):
        for params in (dict(self.data, mode="img2img"), dict(self.data, denoise=0.5),
                       dict(self.data, reference=encoded()), dict(self.request, parent_id="unknown"),
                       dict(self.request, mode="txt2img"), dict(self.data, mask="data")):
            self.call("/api/generate", params, 400)
        with patch.dict(PROFILES["sd15"], img2img=False):
            result = self.call("/api/generate", self.request, 400, **{"Accept-Language": "zh"})
            self.assertIn("切换模型", result["error"])
        self.assertIsNone(self.app.engine)

    def test_text_job_after_image_does_not_reuse_previous_buffer(self):
        self.call("/api/generate", self.request, 202)
        self.app.task.join(5)
        self.call("/api/generate", self.data, 202)
        self.app.task.join(5)
        item, prior = self.app.gallery.items()
        self.assertNotEqual(item["job_id"], prior["job_id"])
        self.assertEqual(item["mode"], "txt2img")
        self.assertIsNone(item["denoise"])
        self.assertIsNone(self.app.engine.last.get("reference"))

    def assert_early_rejection(self, route, code, size, **headers):
        # These checks must finish without waiting for a body. Sending a large
        # body to a closing socket instead causes a platform-dependent TCP reset.
        conn = HTTPConnection("127.0.0.1", self.api.server_port, timeout=3)
        try:
            conn.putrequest("POST", route)
            fields = {"Content-Type": "application/json", "X-PictLark": "1",
                      "Content-Length": str(size), **headers}
            for key, value in fields.items():
                conn.putheader(key, value)
            conn.endheaders()
            response = conn.getresponse()
            self.assertEqual(response.status, code)
            self.assertIn("error", json.loads(response.read()))
        finally:
            conn.close()

    def test_limits_and_origin_still_apply_to_image_requests(self):
        size = len(json.dumps(self.request))
        self.assert_early_rejection("/api/generate", 403, size, Origin="https://example.invalid")
        self.assert_early_rejection("/api/generate", 403, size, **{"X-PictLark": ""})
        self.assert_early_rejection("/api/settings", 413, size)
        self.assert_early_rejection("/api/scan-models", 413, size)
        self.call("/api/generate", dict(self.request, extra="x" * JSON_LIMIT), 413)
        self.call("/api/generate", dict(self.data, extra="x" * JSON_LIMIT), 413)
        self.assert_early_rejection("/api/generate", 413, ENCODED_LIMIT + JSON_LIMIT + 1)
        with self.api.receiving_image:
            self.assert_early_rejection("/api/generate", 409, size)
            self.assertTrue(self.call("/api/status")["ready"])
        self.assertIsNone(self.app.job)
        self.assertFalse(self.api.receiving_image.locked())

    def test_upload_slot_released_before_any_response(self):
        # Observe the server at the moment it writes, independent of thread timing.
        handler = self.api.RequestHandlerClass
        original = handler.reply
        observed = []

        def record_response(request, status, *args, **kwargs):
            observed.append((status, request.server.receiving_image.locked()))
            return original(request, status, *args, **kwargs)

        with patch.object(handler, "reply", record_response):
            self.call("/api/generate", dict(self.request, extra="x" * JSON_LIMIT), 413)
            self.call("/api/generate", dict(self.request, denoise=-1), 400)
            self.call("/api/generate", self.request, 202)
            self.app.task.join(5)
        self.assertEqual(observed, [(413, False), (400, False), (202, False)])
        self.assertEqual(self.app.engine.seeds, [42])

    def test_no_origin_bypass_or_ambiguous_transport(self):
        for key, value in (("Content-Length", "23"), ("Transfer-Encoding", "chunked")):
            conn = HTTPConnection("127.0.0.1", self.api.server_port, timeout=3)
            try:
                conn.putrequest("POST", "/api/generate")
                conn.putheader("Content-Type", "application/json")
                conn.putheader("X-PictLark", "1")
                conn.putheader("Content-Length", "2")
                conn.putheader(key, value)
                conn.endheaders(b"{}")
                self.assertEqual(conn.getresponse().status, 400)
            finally:
                conn.close()
        self.assertIsNone(self.app.job)

    def test_mime_and_csp_for_local_module(self):
        conn = HTTPConnection("127.0.0.1", self.api.server_port, timeout=3)
        try:
            conn.request("GET", "/reference.js")
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Content-Type"), "text/javascript")
            csp = response.getheader("Content-Security-Policy")
            self.assertIn("connect-src 'self'", csp)
            self.assertIn("script-src 'self'", csp)
            self.assertIn("img-src 'self' data:", csp)
            self.assertTrue(response.read())
        finally:
            conn.close()

    def test_cancel_during_image_job_discards_result(self):
        began = threading.Event()

        def render(*args, **kwargs):
            self.assertEqual(kwargs["reference"], pixels())
            began.set()
            args[10].wait(3)
            return b"cancelled"

        with patch("test_studio.DummyEngine.generate", side_effect=render):
            job = self.call("/api/generate", self.request, 202)
            self.assertTrue(began.wait(2))
            self.call("/api/cancel", {"id": job["id"]})
            self.app.task.join(5)
        self.assertEqual(self.app.job["status"], "cancelled")
        self.assertEqual(self.app.gallery.items(), [])
        self.assertFalse(list((self.root / "gallery").rglob("*.png")))
