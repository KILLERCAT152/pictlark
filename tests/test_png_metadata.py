"""Read raw PNG chunks without Pillow and validate iTXt encoding and CRC."""
import json
import struct
import unittest
import zlib

from pictlark.png_metadata import embed
from pictlark.studio import WEB


def chunks(data):
    pos = 8
    while pos < len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        crc = struct.unpack_from(">I", data, pos + 8 + length)[0]
        yield kind, body, crc
        pos += length + 12


class MetadataTests(unittest.TestCase):
    def test_unicode_roundtrip_and_allowlist(self):
        png = (WEB / "examples/cat.png").read_bytes()
        item = dict(architecture="qwen_image", model_name=r"X:\private\模型甲", prompt="猫咪🐾\n打开窗户",
                    english="猫咪🐾\n打开窗户", negative="避免模糊", negative_en="避免模糊",
                    seed=2**32 - 1, steps=50, cfg=4.0, guidance=None, width=1024, height=1024,
                    style="none", sampler="euler", scheduler="simple", session="private", token="secret")
        new = list(chunks(embed(png, item)))
        self.assertEqual(new[:-2] + new[-1:], list(chunks(png)))
        kind, body, crc = new[-2]
        self.assertEqual(kind, b"iTXt")
        self.assertEqual(crc, zlib.crc32(kind + body))
        self.assertTrue(body.startswith(b"PictLark\0\0\0\0\0"))
        text = body[13:].decode("utf-8")
        self.assertIn("猫咪🐾", text)
        self.assertNotIn("private", text)
        self.assertNotIn("secret", text)
        params = json.loads(text)
        for field in ("architecture", "prompt", "negative", "seed", "steps", "cfg", "sampler", "scheduler"):
            self.assertEqual(params[field], item[field])
        self.assertEqual(params["model"], "模型甲")
        self.assertNotIn("guidance", params)
        self.assertIn(b'"guidance":3.5', embed(png, dict(item, guidance=3.5)))

    def test_incomplete_data_rejected(self):
        with self.assertRaises(ValueError):
            embed(b"not a PNG", {})
