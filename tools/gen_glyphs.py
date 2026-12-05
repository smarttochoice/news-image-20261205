#!/usr/bin/env python3
"""Render the glyph atlas (glyphs.bin) for the news-image-20261205 entry.

Runs on the build machine only (needs Pillow + DejaVu fonts, both present
here). The entry program itself (main.py) is stdlib-only: it reads
glyphs.bin and blits the pre-rendered glyphs, so the grader needs no fonts.

Format of glyphs.bin:
  bytes 0..5   magic b"GLYF1\\n"
  bytes 6..10  big-endian uint32: length of the JSON manifest
  next bytes   manifest: {"sizes": {"T": {"font": "bold", "px": 56}, ...},
                          "glyphs": {"<size>": {"<codepoint>": [x, y, w, h, adv, off], ...}}}
               x,y = top-left of the glyph bitmap inside the blob; w,h its size;
               adv = horizontal advance; off = byte offset of the bitmap in the blob
  rest         concatenated 8-bit coverage bitmaps (0 = transparent, 255 = solid)

Deterministic: glyphs are rendered in codepoint order with fixed fonts.
"""
import json
import struct
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZES = {
    "T": ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 54),   # masthead
    "H": ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30),    # headlines
    "h": ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 24),    # sub-headlines
    "B": ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 19),         # body / dek
    "S": ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15),    # kickers/labels
    "C": ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 14),         # captions/strip
}

CHARS = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    " .,;:!?%'\"()[]/-–—&$#@*+=<>|°•×½Çñöéàíáüζ“”‘’"
)

def render_size(path, px):
    font = ImageFont.truetype(path, px)
    glyphs = {}
    blob = bytearray()
    for ch in CHARS:
        # Render the glyph alone on a generous canvas, then crop to ink.
        canvas = Image.new("L", (px * 2, px * 2), 0)
        d = ImageDraw.Draw(canvas)
        d.text((px // 2, px // 2), ch, font=font, fill=255)
        bbox = canvas.getbbox()
        adv = int(font.getlength(ch))
        if bbox is None:  # space and friends: no ink
            glyphs[ord(ch)] = [0, 0, 0, 0, adv, len(blob)]
            continue
        x0, y0, x1, y1 = bbox
        w, h = x1 - x0, y1 - y0
        crop = canvas.crop(bbox)
        off = len(blob)
        blob.extend(crop.tobytes())
        glyphs[ord(ch)] = [x0 - px // 2, y0 - px // 2, w, h, adv, off]
    return glyphs, bytes(blob)

def main():
    out = Path(__file__).resolve().parent.parent / "glyphs.bin"
    manifest = {"sizes": {}, "glyphs": {}}
    blobs = []
    for name, (path, px) in SIZES.items():
        glyphs, blob = render_size(path, px)
        manifest["sizes"][name] = {"px": px, "bold": "Bold" in path}
        manifest["glyphs"][name] = {str(cp): v for cp, v in glyphs.items()}
        blobs.append(blob)
    blob_all = b"".join(blobs)
    # Fix offsets: each size's blob started at 0; shift by cumulative lengths.
    shift = 0
    for name in SIZES:
        for cp, v in manifest["glyphs"][name].items():
            v[5] += shift
        shift += len(blobs[list(SIZES).index(name)])
    mj = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    data = b"GLYF1\n" + struct.pack(">I", len(mj)) + mj + blob_all
    out.write_bytes(data)
    print(f"wrote {out} {len(data)} bytes; glyphs per size: {len(CHARS)}")

if __name__ == "__main__":
    sys.exit(main())
