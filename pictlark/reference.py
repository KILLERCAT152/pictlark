"""Validate transient pixels. No file paths, image parsers or metadata in the server."""

from base64 import b64decode
from binascii import Error as Base64Error

from .profiles import PROFILES


MAX_PIXELS = max(w * h for p in PROFILES.values() for w, h in p["sizes"])
# One RGB triplet takes exactly four standard base64 characters.
ENCODED_LIMIT = MAX_PIXELS * 4
INVALID = "参考图像素或重绘强度无效，请重新选择图片。"


def read_reference(data, profile, width, height):
    """Return a validated, private RGB buffer and a public strength, or neither."""
    if "reference" not in data:
        if "denoise" in data or "mask" in data or data.get("mode", "txt2img") != "txt2img":
            raise ValueError("请先添加参考图，或切回文生图。")
        return None, None
    if not profile.get("img2img"):
        raise ValueError("所选模型不支持参考图，请切换模型。")
    if data.get("parent_id") or "mask" in data or data.get("mode", "img2img") != "img2img":
        raise ValueError("参考图与继续描述不能同时使用，请重新选择生成方式。")
    strength = data.get("denoise")
    encoded = data["reference"]
    if (type(strength) not in (int, float) or not 0.10 <= strength <= 1
            or not isinstance(encoded, str) or not encoded.isascii()
            or len(encoded) != width * height * 4 or len(encoded) > ENCODED_LIMIT):
        raise ValueError(INVALID)
    try:
        rgb = b64decode(encoded, validate=True)
    except Base64Error:
        raise ValueError(INVALID) from None
    if len(rgb) != width * height * 3:
        raise ValueError(INVALID)
    return rgb, strength
