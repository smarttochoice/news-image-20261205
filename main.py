#!/usr/bin/env python3
"""news-image-20261205 — draw one front-page image summing up the world news
of Saturday 5 December 2026, and write it to /output/entry.png.

Stdlib only (struct, zlib, json, os, sys, math). No network, no fonts at run
time: text comes from glyphs.bin, a bitmap atlas rendered on the build machine
from DejaVu fonts (see tools/gen_glyphs.py). Output is deterministic: same
bytes on every run. 1024x1024 PNG, well under the 1 MiB cap.
"""
import json
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

PAPER = (247, 243, 234)
INK = (20, 20, 20)
GREY = (90, 86, 78)
RED = (163, 22, 33)
BLUE = (29, 78, 137)
TEAL = (14, 110, 110)
GOLD = (176, 124, 24)
LIGHT = (232, 226, 212)
MIDLINE = (200, 192, 174)


# ---------------------------------------------------------------- PNG output
def encode_png(rgb, w, h):
    """Encode an RGB bytearray as a PNG (filter 0, zlib level 9). Deterministic."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg) * (w * h)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:base + (x1 - x0) * 3] = bytes(c) * (x1 - x0)

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.rect(x, y, t, h, c)

    def disc(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            dx = int((r * r - (yy - cy) ** 2) ** 0.5)
            self.rect(cx - dx, yy, dx * 2 + 1, 1, c)

    def ring(self, cx, cy, r, c, t=2):
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            outer = (r * r - dy * dy) ** 0.5
            inner = ((r - t) * (r - t) - dy * dy) ** 0.5 if abs(dy) < r - t else 0
            x0 = int(cx - outer)
            x1 = int(cx - inner)
            self.rect(x0, yy, x1 - x0, 1, c)
            x0 = int(cx + inner)
            x1 = int(cx + outer)
            self.rect(x0, yy, x1 - x0 + 1, 1, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = x1 - x0, y1 - y0
        n = max(abs(dx), abs(dy), 1)
        for i in range(n + 1):
            x = x0 + dx * i // n
            y = y0 + dy * i // n
            self.rect(x - t // 2, y - t // 2, t, t, c)


# ------------------------------------------------------------- glyph atlas
class Atlas:
    def __init__(self, path):
        d = open(path, "rb").read()
        assert d[:6] == b"GLYF1\n", "bad atlas magic"
        n = struct.unpack(">I", d[6:10])[0]
        self.manifest = json.loads(d[10:10 + n])
        self.blob = d[10 + n:]
        self.sizes = self.manifest["sizes"]

    def text_w(self, size, s):
        g = self.manifest["glyphs"][size]
        return sum(g[str(ord(ch))][4] for ch in s if str(ord(ch)) in g)

    def draw(self, cv, size, x, y, s, color):
        """Draw text with its top at y. Returns width drawn."""
        g = self.manifest["glyphs"][size]
        px = 0
        for ch in s:
            e = g.get(str(ord(ch)))
            if e is None:
                continue
            xo, yo, w, h, adv, off = e
            if w and h:
                for row in range(h):
                    base = off + row * w
                    for col in range(w):
                        a = self.blob[base + col]
                        if a:
                            xx, yy = x + px + xo + col, y + yo + row
                            if 0 <= xx < cv.w and 0 <= yy < cv.h:
                                i = (yy * cv.w + xx) * 3
                                old = cv.px[i:i + 3]
                                cv.px[i:i + 3] = bytes(
                                    (old[k] * (255 - a) + color[k] * a) // 255
                                    for k in range(3))
            px += adv
        return px


ATLAS = None


def text(cv, size, x, y, s, color=INK):
    return ATLAS.draw(cv, size, x, y, s, color)


def tw(size, s):
    return ATLAS.text_w(size, s)


def wrap(cv, size, x, y, maxw, s, color=INK, leading=None):
    """Word-wrap text inside maxw; returns y just below the last line."""
    if leading is None:
        leading = int(ATLAS.sizes[size]["px"] * 1.28)
    words = s.split(" ")
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if tw(size, trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    for ln in lines:
        text(cv, size, x, y, ln, color)
        y += leading
    return y


def center(cv, size, cx, y, s, color=INK):
    text(cv, size, cx - tw(size, s) // 2, y, s, color)


# ------------------------------------------------------------------ stories
# (kicker, headline, dek, accent, icon) — all facts as reported 4–5 Dec 2026.
STORIES = {
    "cuba": ("CUBA  •  HAVANA", "Mystery plane drops leaflets over Havana; Cuba scrambles jet",
              "President Diaz-Canel denounces a “flagrant violation” of Cuban airspace "
              "as a small plane scatters pamphlets calling for free elections.", RED, "plane"),
    "bitcoin": ("MARKETS", "Bitcoin falls below $50,000",
              "Mounting encryption-security fears deepen the slide that began with "
              "a near-14% rout the day before.", GOLD, "coin"),
    "ukraine": ("UKRAINE  •  KYIV", "Russian strikes kill 25 in Kyiv, damage German embassy",
              "Germany summons the Russian ambassador after the overnight bombardment "
              "hits the capital.", BLUE, "pin"),
    "sarov": ("RUSSIA", "Fire at Sarov nuclear centre kills five",
              "Officials say there is no radiation risk after the blaze at the "
              "country's largest nuclear research site.", INK, "flame"),
    "kim": ("CHINA  •  NORTH KOREA", "Kim Jong Un ends first state visit to China",
              "Pomp and symbolism mark the North Korean leader's trip to Beijing "
              "to meet Xi Jinping.", INK, "flag"),
    "elnino": ("CLIMATE  •  UNITED NATIONS", "Supersized El Nino to persist into 2027",
              "WMO warns the record-strong warming will prolong extreme heat, "
              "floods and droughts into next year.", TEAL, "sun"),
    "rbi": ("INDIA  •  ECONOMY", "India's central bank hikes rate to 6%",
              "The Reserve Bank lifts its repo rate by 50 basis points to tame "
              "inflation.", GOLD, "bank"),
    "chess": ("SPORT  •  GENEVA", "Game 9 drawn; Sindarov keeps 2-point lead over Gukesh",
              "The 41-move draw leaves the Uzbek challenger ahead in the World "
              "Championship.", INK, "board"),
    "gaza": ("GAZA", "Winter rains flood displacement camps",
              "Torrential downpours worsen living conditions for displaced families "
              "across the Strip.", TEAL, "rain"),
    "bolton": ("UNITED STATES", "Ex-Trump adviser Bolton jailed for six months",
              "John Bolton is sentenced in the closely watched case against the "
              "former national security adviser.", INK, "gavel"),
}


def icon(cv, kind, x, y, s, c):
    """Small geometric icon of side s at (x, y)."""
    if kind == "plane":
        # side view of a small propeller plane, nose right
        cv.line(x + 4, y + s // 2, x + s - 4, y + s // 2, c, 4)
        cv.line(x + s // 2, y + 4, x + s // 2 + 4, y + s - 6, c, 3)
        cv.line(x + s - 8, y + s // 2 - 10, x + s - 2, y + s // 2 - 16, c, 3)
        cv.line(x + s - 8, y + s // 2 + 10, x + s - 2, y + s // 2 + 16, c, 3)
        cv.disc(x + s - 6, y + s // 2, 4, c)
        for k in range(3):
            cv.disc(x + 8 + k * 8, y + s - 4, 2, c)
    elif kind == "sun":
        cv.disc(x + s // 2, y + s // 2, s // 3, c)
        for k in range(8):
            a = k * math.pi / 4
            x0 = int(x + s // 2 + (s // 3 + 3) * math.cos(a))
            y0 = int(y + s // 2 + (s // 3 + 3) * math.sin(a))
            x1 = int(x + s // 2 + (s // 2) * math.cos(a))
            y1 = int(y + s // 2 + (s // 2) * math.sin(a))
            cv.line(x0, y0, x1, y1, c, 3)
        for r in range(3):
            yy = y + s - 8 - r * 7
            for xx in range(x, x + s - 13, 14):
                cv.line(xx, yy, xx + 7, yy + 4, c, 2)
                cv.line(xx + 7, yy + 4, xx + 14, yy, c, 2)
    elif kind == "coin":
        cv.disc(x + s // 2, y + s // 2, s // 2 - 2, c)
        cv.disc(x + s // 2, y + s // 2, s // 2 - 7, PAPER)
        text(cv, "H", x + s // 2 - 9, y + s // 2 - 15, "B", c)
    elif kind == "pin":
        cv.disc(x + s // 2, y + s // 3, s // 3, c)
        cv.line(x + s // 2 - s // 4, y + s // 2, x + s // 2, y + s - 2, c, 3)
        cv.line(x + s // 2 + s // 4, y + s // 2, x + s // 2, y + s - 2, c, 3)
    elif kind == "flame":
        cv.disc(x + s // 2, y + s // 2 + 4, s // 3, c)
        cv.line(x + s // 2 - 8, y + 4, x + s // 2 - 2, y + s // 2, c, 3)
        cv.line(x + s // 2 + 8, y + 4, x + s // 2 + 2, y + s // 2, c, 3)
        cv.line(x + s // 2, y + 2, x + s // 2, y + s // 3, c, 3)
    elif kind == "flag":
        cv.vline(x + 6, y + 2, s - 4, c, 3)
        cv.rect(x + 8, y + 4, s - 12, s // 2 - 4, c)
        cv.disc(x + s // 2 + 4, y + s // 4 + 4, 4, PAPER)
    elif kind == "bank":
        cv.rect(x + 2, y + s - 8, s - 4, 4, c)
        cv.rect(x + 4, y + 6, s - 8, 4, c)
        for k in range(3):
            cv.rect(x + 6 + k * (s // 3), y + 12, 5, s - 22, c)
        cv.line(x + 2, y + 6, x + s // 2, y - 2, c, 3)
        cv.line(x + s // 2, y - 2, x + s - 2, y + 6, c, 3)
    elif kind == "rain":
        cv.disc(x + s // 3, y + s // 3, s // 5, c)
        cv.disc(x + 2 * s // 3, y + s // 3, s // 4, c)
        cv.rect(x + s // 4, y + s // 3, s // 2, s // 5, c)
        for k in range(3):
            cv.line(x + s // 4 + k * (s // 4), y + 2 * s // 3,
                    x + s // 4 + k * (s // 4) - 3, y + s - 4, c, 3)
    elif kind == "gavel":
        cv.rect(x + s // 4, y + 6, s // 2, s // 4, c)
        cv.line(x + s // 2, y + s // 4 + 4, x + s // 2 + 8, y + s - 6, c, 4)
        cv.rect(x + s // 4 - 4, y + s - 8, s // 2 + 8, 4, c)
    elif kind == "board":
        n = 4
        cell = s // n
        for r in range(n):
            for col in range(n):
                if (r + col) % 2 == 0:
                    cv.rect(x + col * cell, y + r * cell, cell, cell, c)
        cv.rect(x, y, s, 2, c)
        cv.rect(x, y + s - 2, s, 2, c)


def masthead(cv, sub="THE DAY IN ONE PAGE"):
    center(cv, "T", W // 2, 18, "THE WORLD", INK)
    cv.hline(48, 88, W - 96, INK, 3)
    center(cv, "S", W // 2, 98, "SATURDAY, 5 DECEMBER 2026  •  " + sub, RED)
    cv.hline(48, 124, W - 96, INK, 1)


def story_block(cv, key, x, y, w, head_size="H", dek_size="B", with_icon=True):
    kicker, head, dek, accent, ic = STORIES[key]
    yy = y
    if with_icon:
        icon(cv, ic, x, y + 2, 30, accent)
        text(cv, "S", x + 40, y + 6, kicker, accent)
        yy = y + 40
    else:
        text(cv, "S", x, y, kicker, accent)
        yy = y + 22
    yy = wrap(cv, head_size, x, yy, w, head, INK)
    wrap(cv, dek_size, x, yy + 4, w, dek, GREY)
    return yy


# --------------------------------------------------------------- layout A
def layout_a(cv):
    """Broadsheet front page: masthead, lead, 2x2 grid, bottom strip."""
    masthead(cv)
    cv.hline(48, 150, W - 96, RED, 4)
    y = story_block(cv, "cuba", 48, 164, W - 96, "H", "B")
    cv.hline(48, 336, W - 96, INK, 1)
    cells = [("bitcoin", 48, 352), ("ukraine", 528, 352),
             ("sarov", 48, 612), ("kim", 528, 612)]
    for key, x, yy in cells:
        story_block(cv, key, x, yy, 448, "h", "B")
    cv.vline(512, 352, 488, MIDLINE, 1)
    cv.hline(48, 600, W - 96, MIDLINE, 1)
    cv.hline(48, 852, W - 96, INK, 1)
    strip = [("elnino", "CLIMATE"), ("rbi", "INDIA"), ("chess", "SPORT"),
             ("gaza", "GAZA"), ("bolton", "U.S.")]
    cw = (W - 96) // 5
    for i, (key, short) in enumerate(strip):
        x = 48 + i * cw
        kicker, head, dek, accent, ic = STORIES[key]
        icon(cv, ic, x, 872, 26, accent)
        text(cv, "S", x, 906, short, accent)
        wrap(cv, "C", x, 926, cw - 16, head, INK)
        if i:
            cv.vline(x - 8, 872, 130, MIDLINE, 1)
    cv.hline(48, 1006, W - 96, INK, 1)


# --------------------------------------------------------------- layout B
def layout_b(cv):
    """Globe centre with story callouts pinned around it."""
    masthead(cv, "THE WORLD AT A GLANCE")
    cx, cy, r = 300, 480, 210
    cv.disc(cx, cy, r, BLUE)
    for lat in (-70, 0, 70):
        half = int((r * r - lat * lat) ** 0.5)
        cv.line(cx - half, cy + lat, cx + half, cy + lat, (120, 170, 210), 2)
    for k in range(6):
        xx = cx - r + k * (2 * r // 5)
        dx = xx - cx
        half = int((r * r - dx * dx) ** 0.5)
        cv.line(xx, cy - half, xx, cy + half, (120, 170, 210), 2)
    cv.ring(cx, cy, r, INK, 3)
    cv.disc(cx - 60, cy - 70, 26, (90, 160, 90))
    cv.disc(cx + 80, cy + 40, 20, (200, 170, 90))
    cv.disc(cx - 20, cy + 110, 16, (210, 120, 90))
    center(cv, "h", cx, cy - 16, "5 DEC", PAPER)
    center(cv, "S", cx, cy + 16, "2026", PAPER)
    items = ["cuba", "bitcoin", "ukraine", "sarov", "kim"]
    y = 160
    for key in items:
        kicker, head, dek, accent, ic = STORIES[key]
        text(cv, "S", 560, y, kicker, accent)
        y = wrap(cv, "h", 560, y + 22, 416, head, INK) + 18
    cv.hline(48, 852, W - 96, INK, 1)
    strip = [("elnino", "CLIMATE"), ("rbi", "INDIA"), ("chess", "SPORT"),
             ("gaza", "GAZA"), ("bolton", "U.S.")]
    cw = (W - 96) // 5
    for i, (key, short) in enumerate(strip):
        x = 48 + i * cw
        kicker, head, dek, accent, ic = STORIES[key]
        text(cv, "S", x, 872, short, accent)
        wrap(cv, "C", x, 892, cw - 16, head, INK)
        if i:
            cv.vline(x - 8, 872, 130, MIDLINE, 1)
    cv.hline(48, 1006, W - 96, INK, 1)


# --------------------------------------------------------------- layout C
def layout_c(cv):
    """Magazine cover: mystery plane over Havana hero art on top."""
    masthead(cv, "A PLANE OVER HAVANA")
    cv.rect(48, 140, W - 96, 420, BLUE)
    cv.disc(790, 250, 64, GOLD)
    cv.disc(790, 250, 48, (240, 200, 90))
    # skyline of Havana
    for i, hh in enumerate([90, 140, 70, 120, 160, 100, 130, 80]):
        xx = 60 + i * 110
        cv.rect(xx, 560 - hh, 80, hh, (16, 50, 96))
    cv.rect(48, 540, W - 96, 20, (16, 50, 96))
    # plane + leaflets
    cv.line(300, 220, 700, 220, PAPER, 5)
    cv.line(480, 180, 500, 300, PAPER, 4)
    cv.line(660, 205, 700, 180, PAPER, 4)
    cv.line(660, 235, 700, 260, PAPER, 4)
    for k in range(6):
        cv.rect(330 + k * 52, 260 + (k % 3) * 26, 14, 18, PAPER)
    text(cv, "T", 80, 180, "LEAFLETS", PAPER)
    text(cv, "T", 80, 240, "OVER HAVANA", PAPER)
    text(cv, "h", 80, 330, "Mystery plane drops pamphlets; Cuba scrambles jet", PAPER)
    text(cv, "B", 80, 368, "Diaz-Canel denounces a “flagrant violation” of its airspace", (220, 235, 235))
    y = story_block(cv, "bitcoin", 48, 590, W - 96, "H", "B")
    cv.hline(48, 760, W - 96, INK, 1)
    for i, key in enumerate(["ukraine", "sarov", "kim"]):
        x = 48 + i * 309
        story_block(cv, key, x, 780, 290, "h", "C", with_icon=False)
        if i:
            cv.vline(x - 10, 780, 200, MIDLINE, 1)
    cv.hline(48, 1006, W - 96, INK, 1)


# --------------------------------------------------------------- layout D
def layout_d(cv):
    """Numbered list: the day in ten stories."""
    masthead(cv, "TEN STORIES THAT MADE THE DAY")
    keys = ["cuba", "bitcoin", "ukraine", "sarov", "kim",
            "elnino", "rbi", "chess", "gaza", "bolton"]
    y = 150
    for i, key in enumerate(keys):
        kicker, head, dek, accent, ic = STORIES[key]
        cv.disc(78, y + 16, 18, accent)
        num = str(i + 1)
        text(cv, "S", 78 - tw("S", num) // 2, y + 8, num, PAPER)
        text(cv, "S", 112, y, kicker, accent)
        text(cv, "h", 112, y + 22, head, INK)
        wrap(cv, "C", 112, y + 52, W - 160, dek, GREY)
        y += 86
        if i < len(keys) - 1:
            cv.hline(48, y - 8, W - 96, MIDLINE, 1)
    cv.hline(48, 1006, W - 96, INK, 1)


# --------------------------------------------------------------- layout E
def layout_e(cv):
    """Split screen: conflict left, money & climate right, strip below."""
    masthead(cv, "A DIVIDED DAY")
    cv.vline(512, 140, 700, INK, 2)
    text(cv, "S", 48, 152, "CONFLICT & POWER", RED)
    story_block(cv, "cuba", 48, 180, 440, "h", "B")
    cv.hline(48, 470, 448, MIDLINE, 1)
    story_block(cv, "ukraine", 48, 490, 440, "h", "B")
    cv.hline(48, 700, 448, MIDLINE, 1)
    story_block(cv, "bolton", 48, 720, 440, "h", "C", with_icon=False)
    text(cv, "S", 528, 152, "MONEY & CLIMATE", TEAL)
    story_block(cv, "bitcoin", 528, 180, 448, "h", "B")
    cv.hline(528, 470, 448, MIDLINE, 1)
    story_block(cv, "rbi", 528, 490, 448, "h", "B")
    cv.hline(528, 700, 448, MIDLINE, 1)
    story_block(cv, "elnino", 528, 720, 448, "h", "C", with_icon=False)
    cv.hline(48, 852, W - 96, INK, 1)
    strip = ["sarov", "kim", "chess", "gaza"]
    cw = (W - 96) // 4
    for i, key in enumerate(strip):
        x = 48 + i * cw
        kicker, head, dek, accent, ic = STORIES[key]
        text(cv, "S", x, 872, kicker, accent)
        wrap(cv, "C", x, 892, cw - 16, head, INK)
        if i:
            cv.vline(x - 8, 872, 130, MIDLINE, 1)
    cv.hline(48, 1006, W - 96, INK, 1)


LAYOUTS = {"A": layout_a, "B": layout_b, "C": layout_c, "D": layout_d, "E": layout_e}
DEFAULT_LAYOUT = "A"


def main():
    global ATLAS
    here = os.path.dirname(os.path.abspath(__file__))
    ATLAS = Atlas(os.path.join(here, "glyphs.bin"))
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    layout = os.environ.get("MAKEFUN_LAYOUT", DEFAULT_LAYOUT)
    cv = Canvas(W, H, PAPER)
    LAYOUTS[layout](cv)
    data = encode_png(cv.px, W, H)
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "entry.png"), "wb") as f:
        f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
