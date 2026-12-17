"""Regression tests for Chinese requests, fallback coverage and CLIP weights."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pictlark import prompts


class PromptTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.bot = prompts.Assistant(Path(tmp), [{"prompt_zh":"一幅有山有水的画", "prompt":"landscape"}])

    def test_meaningful_first_characters(self):
        for text in ("将领骑马", "让人放松", "把玩玉佩", "再见了爱人", "一幅油画", "请柬上的花"):
            with self.subTest(text=text):
                self.assertEqual(prompts.strip_request(text), text)

    def test_only_complete_requests_with_a_subject(self):
        for prefix in ("请帮我画一张", "帮我生成一张", "麻烦画一个", "请你帮我绘制一幅"):
            with self.subTest(prefix=prefix):
                self.assertEqual(prompts.strip_request(prefix + "  将领骑马"), "将领骑马")
                self.assertEqual(prompts.strip_request(prefix), prefix)
                self.assertEqual(prompts.strip_request(prefix + "！"), prefix + "！")
        self.assertEqual(prompts.strip_request("画一张再见了爱人"), "再见了爱人")

    def test_offline_translator_receives_intact_sentences(self):
        self.bot.python, self.bot.model = Path("python"), Path("model")
        for text in ("将领骑马", "让人放松", "把玩玉佩", "再见了爱人",
                     "油画里的少女", "光影中的赛博朋克城市", "有油画和水彩质感的风景"):
            with self.subTest(text=text), patch("pictlark.prompts.subprocess.run") as run:
                run.return_value.stdout = b'["a complete translation", "bad lighting"]'
                with patch("pictlark.prompts.dictionary", side_effect=AssertionError):
                    result = self.bot.compose("请帮我画一张" + text, "阴暗的灯光", "none")
                self.assertEqual(json.loads(run.call_args.kwargs["input"]), [text, "阴暗的灯光"])
                self.assertEqual(result, ("a complete translation", "a complete translation", "bad lighting", "local"))

    def test_partial_dictionary_positive_negative_and_presets(self):
        for text in ("猫旁边矗立着琉璃雕琢的亭台", "银杏环绕的青石拱桥，油画"):
            flags = set()
            self.assertTrue(self.bot.dictionary_warning(text, ""))
            self.assertTrue(self.bot.dictionary_warning("photo", text))
            self.assertEqual(self.bot.compose(text,"","none",warnings=flags)[3],"dictionary")
            self.assertEqual(flags, {"dictionary_partial"})
        for text in ("white cat", "请帮我画一张橘猫", "一幅有山有水的画", "橘猫，赛博朋克，油画"):
            self.assertFalse(self.bot.dictionary_warning(text, ""))
        self.assertIn("oil painting", self.bot.compose("油画里的少女", "", "none")[1])
        self.assertEqual(self.bot.compose("一幅有山有水的画", "", "none")[3],"direct")

    def test_failed_translation_falls_back_visibly(self):
        self.bot.python, self.bot.model = Path("python"), Path("model")
        for outcome in ("network-free failure", "garbled"):
            with self.subTest(outcome=outcome), patch("pictlark.prompts.subprocess.run") as run:
                if outcome == "garbled":
                    run.return_value.stdout = b'["# ... #"]'
                else:
                    run.side_effect = subprocess.TimeoutExpired("test", 1)
                flags = set()
                result = self.bot.compose("猫依偎在褐色丝绒靠垫旁","","none",warnings=flags)
                self.assertIn("cat",result[0])
                self.assertNotIn("#",result[0])
                self.assertIn("dictionary_partial",flags)

    def test_followup_never_splits_weight_or_word(self):
        base = r"a fox, (green, (falling leaves:1.3):1.2), warm\, soft light，sunrise"
        self.assertEqual(list(prompts.chunks(base)), ["a fox", "(green, (falling leaves:1.3):1.2)",
                                                        r"warm\, soft light", "sunrise"])
        self.assertEqual(prompts.continue_prompt(base,"fog",limit=26),"a fox, fog")
        self.assertEqual(prompts.continue_prompt("fox, illumination","sky",limit=13),"fox, sky")
        exact = "fox, (gold, purple:1.2)"
        self.assertEqual(prompts.continue_prompt("fox, snow","(gold, purple:1.2)",limit=len(exact)),exact)
        long = "a fox, " + "blue sky, " * 120
        value = self.bot.compose("fog", "", "none",long)[0]
        self.assertLessEqual(len(value),850)
        self.assertTrue(value.endswith("blue sky"))
        with self.assertRaises(ValueError):
            prompts.continue_prompt("fox","(" + "x"*860 + ":1.2)")

    def test_replace_background_keeps_subject_and_group(self):
        value = self.bot.compose("把背景改成森林", "", "none", "fox, (city in the background:1.2), light")[0]
        self.assertEqual(value, "fox, (forest in the background:1.2), light")
        self.assertIn("forest", self.bot.compose("森林", "", "none", "(old background:1.2)")[0])


if __name__ == "__main__":
    unittest.main()
