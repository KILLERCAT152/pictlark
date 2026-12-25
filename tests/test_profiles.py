"""These presets are shared by the renderer and the local web client."""

import json
import unittest

from pictlark.profiles import PROFILES


class ProfileTests(unittest.TestCase):
    def test_sizes_are_ordered_and_model_specific(self):
        ratios = ((1, 1), (4, 3), (3, 4), (3, 2), (2, 3), (16, 9), (9, 16))
        for arch, p in PROFILES.items():
            with self.subTest(arch=arch):
                self.assertEqual(json.loads(json.dumps(p, allow_nan=False)), p)
                self.assertEqual(p["sizes"][0], [512, 512] if arch == "sd15" else [1024, 1024])
                for (w, h), (x, y) in zip(p["sizes"], ratios, strict=True):
                    self.assertEqual(w * y, h * x)
                    self.assertEqual((w % 16, h % 16), (0, 0))
                    self.assertLessEqual(w * h, 1024**2)

    def test_language_and_sampling_policy(self):
        def enabled(key):
            return {arch for arch, p in PROFILES.items() if p[key]}

        self.assertEqual(enabled("native"), {"qwen_image", "qwen_image_21_turbo", "z_image_turbo"})
        self.assertEqual(enabled("auto_negative"), {"sd15", "sdxl"})
        self.assertEqual(enabled("guidance"), {"flux1_dev", "flux2_dev"})
        self.assertEqual(enabled("fixed_cfg"), {"flux1_dev", "flux1_schnell", "flux2_dev",
                                                 "z_image_turbo", "qwen_image_21_turbo"})
        for arch, p in PROFILES.items():
            with self.subTest(arch=arch):
                self.assertTrue(1 <= p["steps"] <= 60)
                self.assertTrue(1 <= p["cfg"] <= 15)
                if p["fixed_cfg"]:
                    self.assertEqual(p["cfg"], 1)
                self.assertTrue(p["guidance"] is None or 0 <= p["guidance"] <= 15)

    def test_split_encoders(self):
        self.assertEqual({arch: p["roles"] for arch, p in PROFILES.items()}, {
            "sd15": [], "sdxl": [],
            "flux1_dev": ["CLIP-L", "T5-XXL"], "flux1_schnell": ["CLIP-L", "T5-XXL"],
            "flux2_dev": ["Mistral 3 Small"], "flux2_klein_4b": ["Qwen3 4B"],
            "flux2_klein_9b": ["Qwen3 8B"], "qwen_image": ["Qwen2.5-VL 7B"],
            "qwen_image_21_turbo": ["Qwen3-VL 8B"], "z_image_turbo": ["Qwen3 4B"],
        })
