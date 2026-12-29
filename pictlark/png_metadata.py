"""Write a single uncompressed UTF-8 iTXt chunk without re-encoding image pixels."""
import json
from pathlib import PureWindowsPath
import struct
import zlib

from . import __version__


def embed(png, item):
    signature = b"\x89PNG\r\n\x1a\n"
    end = b"\0\0\0\0IEND\xaeB\x60\x82"
    if not png.startswith(signature + b"\0\0\0\rIHDR") or not png.endswith(end):
        raise ValueError("引擎未返回指定尺寸的 PNG 图像。")
    # Explicit allowlist. Library IDs, folders, timestamps and private settings stay out.
    params = {key: item[key] for key in ("architecture", "prompt", "negative", "seed", "steps", "cfg",
                                         "width", "height", "style", "sampler", "scheduler")}
    params.update(version=__version__, model=PureWindowsPath(item["model_name"]).name,
                  positive_prompt=item["english"], negative_prompt=item["negative_en"])
    if item.get("guidance") is not None:
        params["guidance"] = item["guidance"]
    if item.get("mode") == "img2img":
        params.update(mode="img2img", denoise=item["denoise"])
    # Keyword terminator, compression flag/method, empty language and translated keyword.
    data = b"PictLark\0\0\0\0\0" + json.dumps(
        params, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    chunk = b"iTXt" + data
    return b"".join((png[:-len(end)], struct.pack(">I", len(data)), chunk,
                     struct.pack(">I", zlib.crc32(chunk)), end))
