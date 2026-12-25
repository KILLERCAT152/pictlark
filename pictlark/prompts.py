"""Small, offline prompt assistant. No input leaves the machine."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess

STYLES = {
    "none": "",
    "cinematic": "cinematic lighting, film still, atmospheric perspective, cinematic color grading",
    "photo": "professional photograph, natural textures, soft light, 50mm lens",
    "illustration": "editorial illustration, expressive brushwork, delicate shapes, harmonious colors",
    "anime": "detailed anime art, beautiful cel shading, delicate line art, vibrant colors",
    "oil": "oil painting, visible brush strokes, rich pigments, textured canvas",
    "3d": "3D render, ambient occlusion, soft studio lighting, detailed materials",
}
QUALITY_NEGATIVE = "low quality, blurry, low resolution, watermark, compression artifacts"
HAN = re.compile(r"[\u3400-\u9fff]")
PHRASES = {
    "一只橘猫": "a ginger tabby cat", "小橘猫": "a ginger kitten", "橘猫": "ginger cat",
    "小猫": "kitten", "白猫": "white cat", "黑猫": "black cat", "猫咪": "cat", "猫": "cat",
    "金毛": "golden retriever", "柯基": "corgi", "柴犬": "shiba inu", "小狗": "puppy", "狗": "dog",
    "红狐狸": "red fox", "小狐狸": "fox cub", "狐狸": "fox", "熊猫": "giant panda",
    "小鸟": "little bird", "飞鸟": "flying birds", "老虎": "tiger", "龙": "dragon",
    "雪山": "snowy mountains", "群山": "mountain range", "青山": "green mountains",
    "高山": "mountain peaks", "山谷": "valley", "云海": "sea of clouds", "薄雾": "mist",
    "森林": "forest", "树林": "woods", "湖泊": "lake", "湖边": "lakeside", "湖面": "surface of a lake",
    "海边": "seaside", "沙滩": "beach", "海滩": "beach", "大海": "ocean", "海面": "ocean",
    "草地": "meadow", "星空": "starry sky", "银河": "milky way", "月亮": "moon", "蓝天": "blue sky",
    "白云": "clouds", "天空": "sky", "鲜花": "flowers", "樱花": "cherry blossoms", "花园":"garden",
    "玫瑰": "roses", "树": "tree", "小屋": "cottage", "木屋": "log cabin", "房子": "house",
    "雨滴": "raindrops", "雨天": "rainy day", "看雨":"watching the rain", "下雪": "snowfall",
    "下雨": "rainfall", "日出": "sunrise", "朝阳": "rising sun", "日落": "sunset", "夕阳":"setting sun",
    "黄昏": "dusk", "清晨": "morning", "夜晚": "night", "夜景": "nightscape", "霓虹灯": "neon lights",
    "城市": "city", "街道": "street", "街头": "street", "未来": "futuristic", "汽车": "car",
    "飞船": "spaceship", "机器人":"robot", "宇宙": "space", "太空": "outer space",
    "窗台上":"on a windowsill", "窗台":"windowsill", "窗边": "by the window", "窗外": "outside the window",
    "坐在": "sitting on", "坐着": "sitting", "奔跑": "running", "女人": "woman", "男人": "man",
    "肖像": "portrait", "人像": "portrait", "背影": "seen from behind", "人": "person",
    "赛博朋克": "cyberpunk", "电影质感": "cinematic still", "电影感": "cinematic",
    "二次元": "anime", "动漫": "anime", "水彩": "watercolor", "油画": "oil painting",
    "插画": "illustration", "摄影": "photography", "写实": "photorealistic", "风景": "landscape",
    "国风": "Chinese traditional art", "水墨": "Chinese ink painting", "极简": "minimalist",
    "可爱": "cute", "梦幻": "dreamy", "复古": "vintage", "科幻": "science fiction", "高清": "high detail",
    "柔和": "soft", "温暖": "warm", "灯光": "lighting", "光线": "light", "阳光": "sunlight",
    "光影": "light and shadow", "暖色": "warm colors", "冷色": "cool colors", "红色": "red", "蓝色": "blue",
    "金色": "golden", "绿色": "green", "紫色":"purple", "白色": "white", "黑色": "black", "粉色":"pink",
    "春天": "spring", "夏天": "summer", "秋天": "autumn", "冬天": "winter", "夜空": "night sky",
    "全景": "panorama", "特写": "closeup", "广角": "wide angle", "微距": "macro",
    "模糊": "blurry", "水印": "watermark", "低质量": "poor quality", "文字":"text", "畸形":"deformed",
    "将领": "military general", "骑马": "riding a horse", "让人放松": "relaxing",
    "把玩": "playing with", "玉佩": "jade pendant", "再见": "farewell", "爱人": "beloved",
    "少女": "young woman",
}
TOKENS = re.compile("|".join(map(re.escape, sorted(PHRASES,key=len,reverse=True))) + r"|[a-zA-Z0-9][\w'.\- ]*", re.ASCII)
REQUEST = re.compile(r"^(?:(?:请(?:你)?(?:帮我)?|帮我|麻烦(?:你)?(?:帮我)?)\s*)?"
                     r"(?:画|绘制|生成)(?:一张|一个|一幅)\s*[，,:：]?\s*")
BACKGROUND = re.compile(r"^(?:(?:请)?(?:把|将|让)?背景(?:替换成|变为|改为|改成|换成|换为)"
                        r"|(?:replace|change) (?:the )?background (?:with|to) )(.+)", re.I)


def strip_request(text):
    text = text.strip()
    match = REQUEST.match(text)
    if match and re.search(r"\w", text[match.end():]):
        return text[match.end():].strip()
    return text


def dictionary_gaps(text):
    """Count unmatched Han characters, ignoring punctuation and English tokens."""
    total = len(HAN.findall(text))
    if not total:
        return False
    missing = len(HAN.findall(TOKENS.sub("", text)))
    return missing >= 6 or (missing >= 3 and missing * 5 >= total * 2)


def chunks(text):
    """Split at top-level commas, preserving escaped commas and weighted groups."""
    start = depth = 0
    escaped = False
    for i, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == "\\":
            escaped = True
        elif char in "([<":
            depth += 1
        elif char in ")]>":
            depth = max(0, depth - 1)
        elif char in ",，" and not depth:
            if piece := text[start:i].strip():
                yield piece
            start = i + 1
    if piece := text[start:].strip():
        yield piece


def continue_prompt(base, edit, background=False, limit=850):
    old = list(chunks(base))
    if background:
        old = [p for p in old if not re.search(r"\bbackground\b", p, re.I)]
        edit = f"({edit} in the background:1.2)"
    # Keep the subject and at least the first new clause. Never cut a group.
    additions = list(chunks(edit))
    keep = old[:1] + additions + old[1:]
    required = 2 if old else 1
    result = ""
    for i, part in enumerate(keep):
        candidate = f"{result}, {part}" if result else part
        if len(candidate) > limit:
            if i < required:
                raise ValueError("续写内容过长，请缩短首段或用逗号分隔。")
            break
        result = candidate
    if not additions:
        raise ValueError("请输入画面描述。")
    return result


def dictionary(text):
    if not HAN.search(text):
        return text
    found = [PHRASES.get(m[0],m[0].strip()) for m in TOKENS.finditer(text)]
    return ", ".join(dict.fromkeys(found))


class Assistant:
    def __init__(self, runtime: Path, examples: list):
        self.runtime = runtime
        self.presets = {x["prompt_zh"]: x["prompt"] for x in examples}
        self.python = self.model = None
        cfg = runtime / "translation" / "profile.json"
        if cfg.is_file():
            try:
                data = json.loads(cfg.read_text(encoding="utf-8-sig"))
                from .translation_setup import NAME, PYTHON, managed
                if "environment" in data:
                    env = managed(cfg.parent, data)
                    if not env:
                        return
                    exe, directory = env / PYTHON, env / NAME
                else:  # Existing 0.1.0 local profiles keep working after upgrade.
                    exe, directory = Path(data["python"]), cfg.parent / NAME
                if (exe.is_absolute() and exe.is_file() and exe.name.lower() in {"python.exe","python","python3"}
                    and (directory / "model/model.bin").is_file() and (directory / "sentencepiece.model").is_file()):
                    self.python, self.model = exe, directory
            except (KeyError, ValueError, OSError, TypeError):
                pass

    def dictionary_warning(self, prompt, negative, base=False):
        if self.python:
            return False
        edit = strip_request(prompt)
        change = BACKGROUND.match(edit) if base else None
        if change:
            edit = change[1].strip()
        return any(s not in self.presets and dictionary_gaps(s) for s in (edit, negative))

    def translate(self, inputs, warnings=None):
        terms = [x for x in dict.fromkeys(inputs) if HAN.search(x) and x not in self.presets]
        translations = {}
        mode = "direct"
        if self.python and terms:
            try:
                cmd = [str(self.python), "-I", "-B", "-X", "utf8", str(Path(__file__).with_name("translate.py")), str(self.model)]
                raw = subprocess.run(cmd, input=json.dumps(terms).encode(), stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, timeout=25, cwd=self.model.parent,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=True)
                translations = dict(zip(terms, json.loads(raw.stdout), strict=True))
                mode = "local"
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
        for term in terms:
            value = translations.get(term)
            if not isinstance(value, str) or not value.strip() or HAN.search(value) or re.fullmatch(r"\s*#.*#\s*",value):
                translations[term] = dictionary(term)
                mode = "dictionary"
                if warnings is not None and dictionary_gaps(term):
                    warnings.add("dictionary_partial")
        return [self.presets.get(x,translations.get(x,x)) for x in inputs], mode

    def compose(self, prompt, negative, style, base="", *, warnings=None, native=False,
                auto_negative=False):
        if native:
            # Keep Chinese punctuation, embedded text and negative prompts intact.
            text = continue_prompt(base, prompt) if base else prompt
            full = ", ".join(x for x in (text, STYLES[style]) if x)
            return text, full, negative, "native"
        edit = strip_request(prompt)
        change = BACKGROUND.match(edit) if base else None
        if change:
            edit = change[1].strip()
        # Send full sentences to the offline translator, including art terms.
        inputs = [edit, negative]
        if base and HAN.search(base):
            inputs.append(base)  # cross-family follow-up from a native Chinese model
        translated_parts, mode = self.translate(inputs, warnings)
        translated, neg = translated_parts[:2]
        if len(translated_parts) == 3:
            base = translated_parts[2]
            if not base.strip():
                raise ValueError("未识别中文描述，请补充英文关键词。")
        if auto_negative and not negative:
            neg = QUALITY_NEGATIVE
        if not translated.strip():
            raise ValueError("未识别中文描述，请补充英文关键词。")
        text = continue_prompt(base, translated, bool(change)) if base else translated
        full = ", ".join(x for x in (text, STYLES[style]) if x)
        return text, full, neg, mode
