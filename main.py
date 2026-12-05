#!/usr/bin/env python3
"""THE WORLD — front page of Saturday 5 December 2026.

Draws a broadsheet front page (1024x1024 PNG) with ten stories of the day:
a lead on the mystery plane over Havana plus nine more across regions and
fields. Single file, standard library only, no network, no randomness, no
timestamps in the output — two runs write byte-identical files.

Layout: masthead with the date, lead story with a jet-over-Havana picture,
a 3x3 grid of stories each with its own pictogram, and a footer restating
the date. All copy is upper case ASCII, drawn with an embedded 5x7 bitmap
font written for this program.
"""

import binascii
import os
import struct
import zlib

W = 1024
H = 1024

PAPER = (246, 241, 227)
INK = (20, 20, 20)
RED = (158, 27, 27)
SKY = (191, 211, 222)
SKY_DARK = (148, 175, 196)
CITY = (58, 63, 68)
CITY_LIGHT = (96, 104, 110)
SUN = (232, 190, 90)
SEA = (120, 160, 178)
WHITE = (250, 248, 242)

# ---------------------------------------------------------------- font: 5x7
# Each glyph is 7 rows of 5 bits, written here by hand for this program.

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "+": ("00000", "00100", "00100", "01110", "00100", "00100", "00000"),
}


def text_width(text, scale):
    """Width in pixels of text at the given scale (6 units per glyph)."""
    return len(text) * 6 * scale


def wrap(text, max_chars):
    """Greedy word wrap; returns a list of lines, each at most max_chars."""
    lines = []
    for chunk in text.split("\n"):
        words = chunk.split(" ")
        line = ""
        for word in words:
            if line == "":
                line = word
            elif len(line) + 1 + len(word) <= max_chars:
                line += " " + word
            else:
                lines.append(line)
                line = word
        if line != "":
            lines.append(line)
    return lines


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def rect(self, x, y, w, h, color):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, color)

    def hline(self, x, y, w, color):
        self.rect(x, y, w, 1, color)

    def vline(self, x, y, h, color):
        self.rect(x, y, 1, h, color)

    def line(self, x0, y0, x1, y1, color):
        """Bresenham line."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def disc(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) * (xx - cx) + (yy - cy) * (yy - cy) <= r * r:
                    self.set(xx, yy, color)

    def poly(self, points, color):
        """Filled polygon via scanline fill."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for x in range(int(xs[i]), int(xs[i + 1]) + 1):
                    self.set(x, y, color)

    def text(self, x, y, s, scale, color):
        """Draw upper-case text; unknown glyphs render as blank."""
        cx = x
        for ch in s:
            glyph = FONT.get(ch)
            if glyph is not None:
                for row in range(7):
                    bits = glyph[row]
                    for col in range(5):
                        if bits[col] == "1":
                            self.rect(cx + col * scale, y + row * scale,
                                      scale, scale, color)
            cx += 6 * scale

    def text_center(self, y, s, scale, color):
        self.text((self.w - text_width(s, scale)) // 2, y, s, scale, color)


# ---------------------------------------------------------------- PNG

def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path, canvas):
    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw += canvas.px[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- pictograms
# Each draws inside a box (x, y, w, h) in ink, with RED as the accent.

def pic_chart_down(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cv.vline(x + 8, y + 6, h - 12, INK)
    cv.hline(x + 8, y + h - 8, w - 16, INK)
    pts = [(x + 12, y + 10), (x + 26, y + 16), (x + 38, y + 15),
           (x + 52, y + 24), (x + 66, y + 32), (x + 80, y + 38)]
    for a, b in zip(pts, pts[1:]):
        cv.line(a[0], a[1], b[0], b[1], RED)
        cv.line(a[0], a[1] + 1, b[0], b[1] + 1, RED)
    cv.poly([(x + 80, y + 38), (x + 70, y + 33), (x + 70, y + 43)], RED)


def pic_burst(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cx, cy = x + w // 2, y + 20
    for r, col in ((20, RED), (14, INK), (8, RED)):
        cv.disc(cx, cy, r, col)
    for dx, dy in ((-24, -10), (24, -12), (-25, 10), (25, 11), (0, -20), (0, 20)):
        cv.line(cx, cy, cx + dx, cy + dy, INK)
    cv.rect(x + 6, y + h - 14, 14, 8, CITY)
    cv.rect(x + 24, y + h - 18, 12, 12, CITY_LIGHT)


def pic_flame(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cx = x + w // 2
    cv.poly([(cx, y + 6), (cx + 14, y + 22), (cx + 8, y + 30),
             (cx + 16, y + 40), (cx, y + h - 10), (cx - 16, y + 40),
             (cx - 8, y + 30), (cx - 14, y + 22)], RED)
    cv.poly([(cx, y + 26), (cx + 6, y + 34), (cx + 3, y + 40),
             (cx, y + h - 12), (cx - 6, y + 38)], SUN)
    cv.rect(x + 8, y + h - 8, w - 16, 3, INK)


def pic_flag(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cv.vline(x + 14, y + 6, h - 12, INK)
    cv.poly([(x + 14, y + 8), (x + 52, y + 14), (x + 14, y + 26)], RED)
    cv.disc(x + 30, y + 18, 4, WHITE)
    cv.rect(x + 46, y + h - 18, 34, 4, INK)
    cv.rect(x + 50, y + h - 30, 26, 4, INK)
    cv.rect(x + 54, y + h - 42, 18, 4, INK)


def pic_sun_wave(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cv.disc(x + w // 2, y + 18, 11, SUN)
    for dx, dy in ((-18, -12), (0, -18), (18, -12), (-24, 0), (24, 0)):
        cv.line(x + w // 2, y + 18, x + w // 2 + dx, y + 18 + dy, RED)
    for i, yy in enumerate((y + 32, y + 37, y + 42)):
        cv.hline(x + 10 + (i * 4), yy, w - 20 - (i * 8), SEA)


def pic_bank(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cx = x + w // 2
    cv.poly([(cx - 34, y + 20), (cx, y + 6), (cx + 34, y + 20)], INK)
    for i in range(4):
        cv.vline(x + 16 + i * 18, y + 24, h - 34, INK)
    cv.hline(x + 10, y + h - 10, w - 20, INK)
    cv.text(x + w - 22, y + 4, "%", 2, RED)


def pic_chess(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    sq = 10
    ox, oy = x + 8, y + 2
    for r in range(4):
        for c in range(4):
            if (r + c) % 2 == 0:
                cv.rect(ox + c * sq, oy + r * sq, sq, sq, INK)
    px, py = ox + 4 * sq + 24, y + h - 8
    cv.disc(px, py - 12, 6, RED)
    cv.poly([(px - 9, py), (px - 5, py - 12), (px + 5, py - 12), (px + 9, py)], RED)
    cv.rect(px - 11, py, 22, 4, RED)


def pic_rain(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cx, cy = x + w // 2, y + 12
    cv.disc(cx - 10, cy, 9, CITY)
    cv.disc(cx + 8, cy, 10, CITY)
    cv.disc(cx, cy - 5, 10, CITY_LIGHT)
    for i in range(5):
        rx = x + 12 + i * 14
        cv.line(rx, y + 26, rx - 4, y + 36, SEA)
    cv.poly([(x + 14, y + h - 6), (x + 30, y + h - 20), (x + 46, y + h - 6)], INK)


def pic_gavel(cv, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cv.line(x + 16, y + 40, x + 62, y + 14, INK)
    cv.line(x + 16, y + 42, x + 62, y + 16, INK)
    cv.poly([(x + 52, y + 6), (x + 74, y + 6), (x + 74, y + 18), (x + 52, y + 18)], RED)
    cv.rect(x + 12, y + h - 12, w - 24, 3, INK)
    for i in range(4):
        cv.vline(x + 14 + i * 20, y + 30, 14, CITY_LIGHT)


# ---------------------------------------------------------------- lead picture

def draw_lead_picture(cv, x, y, w, h):
    """Jet over the Havana skyline, leaflets falling. Sky, sun, sea, city."""
    cv.rect(x, y, w, h, SKY)
    cv.disc(x + w - 90, y + 42, 26, SUN)
    cv.disc(x + w - 90, y + 42, 18, (240, 205, 120))
    # sea strip at the bottom
    cv.rect(x, y + h - 34, w, 34, SEA)
    cv.hline(x, y + h - 34, w, WHITE)
    # skyline: towers, domes, the Morro lighthouse; windows stay on buildings
    base = y + h - 34
    buildings = [
        (20, 46, 58, CITY, 23), (80, 34, 40, CITY_LIGHT, 0),
        (126, 30, 74, CITY, 0), (170, 52, 48, CITY_LIGHT, 26),
        (236, 16, 96, CITY, 0), (260, 60, 36, CITY, 0),
        (330, 40, 62, CITY_LIGHT, 20), (384, 70, 44, CITY, 0),
        (464, 36, 70, CITY_LIGHT, 0), (514, 58, 52, CITY, 24),
        (586, 44, 66, CITY_LIGHT, 0), (644, 66, 40, CITY, 0),
        (724, 40, 56, CITY_LIGHT, 20), (778, 60, 44, CITY, 0),
        (852, 34, 72, CITY_LIGHT, 0), (900, 52, 48, CITY, 0),
    ]
    for bx, bw, bh, col, dome in buildings:
        cv.rect(x + bx, base - bh, bw, bh, col)
        if dome:
            cv.disc(x + bx + bw // 2, base - bh, dome, col)
        for wx in (bx + 8, bx + bw - 13):
            if bw >= 26:
                for wy in (base - 16, base - 32):
                    if wy >= base - bh + 4:
                        cv.rect(x + wx, wy, 5, 7, (230, 220, 180))
    cv.rect(x + 122, base - 86, 38, 12, CITY)
    cv.disc(x + 141, base - 86, 8, CITY)
    cv.rect(x + 232, base - 104, 24, 8, RED)
    # jet: fuselage, swept wings, tail, contrail
    jx, jy = x + 300, y + 46
    cv.line(x + 40, jy + 26, jx - 40, jy + 8, WHITE)
    cv.line(x + 40, jy + 28, jx - 40, jy + 10, WHITE)
    cv.poly([(jx - 70, jy), (jx + 60, jy + 8), (jx + 78, jy + 14),
             (jx + 40, jy + 18), (jx - 60, jy + 16)], INK)
    cv.poly([(jx - 10, jy + 2), (jx + 34, jy + 30), (jx + 18, jy + 30),
             (jx - 22, jy + 8)], INK)
    cv.poly([(jx - 58, jy + 2), (jx - 30, jy + 26), (jx - 44, jy + 26),
             (jx - 66, jy + 8)], INK)
    cv.poly([(jx - 66, jy + 4), (jx - 84, jy - 12), (jx - 72, jy - 12),
             (jx - 58, jy + 2)], RED)
    cv.disc(jx + 52, jy + 10, 3, RED)
    # leaflets falling from the jet
    for lx, ly, tilt in ((jx + 10, jy + 44, 1), (jx + 40, jy + 58, -1),
                         (jx + 70, jy + 48, 1), (jx - 6, jy + 66, -1),
                         (jx + 96, jy + 66, 1), (jx + 24, jy + 84, -1),
                         (jx + 58, jy + 88, 1), (jx + 120, jy + 82, -1)):
        if tilt > 0:
            cv.poly([(lx, ly), (lx + 12, ly + 3), (lx + 10, ly + 12),
                     (lx - 2, ly + 9)], WHITE)
        else:
            cv.poly([(lx, ly), (lx + 10, ly - 3), (lx + 12, ly + 7),
                     (lx + 2, ly + 10)], WHITE)


# ---------------------------------------------------------------- stories

# (kicker, headline, deck, pictogram)
STORIES = [
    ("MARKETS",
     "BITCOIN SLIDES BELOW $50,000",
     "FEARS OVER ENCRYPTION SECURITY AFTER A 14% SLIDE",
     pic_chart_down),
    ("UKRAINE",
     "RUSSIAN STRIKES KILL 25 IN KYIV",
     "GERMAN EMBASSY BUILDING DAMAGED; BERLIN SUMMONS MOSCOW'S ENVOY",
     pic_burst),
    ("RUSSIA",
     "FIRE AT SAROV NUCLEAR CENTRE KILLS FIVE",
     "OFFICIALS SAY NO RADIATION RISK FROM THE BLAZE AT THE RESEARCH SITE",
     pic_flame),
    ("CHINA",
     "KIM JONG UN ENDS FIRST STATE VISIT TO CHINA",
     "THE NORTH KOREAN LEADER'S FIRST STATE VISIT DRAWS TO A CLOSE",
     pic_flag),
    ("CLIMATE",
     "SUPER EL NINO TO RUN INTO 2027",
     "WMO WARNS THE POWERFUL PATTERN WILL PROLONG EXTREME WEATHER RISKS",
     pic_sun_wave),
    ("INDIA",
     "INDIA LIFTS KEY RATE TO 6%",
     "RESERVE BANK RAISES REPO BY 50 POINTS TO TAME INFLATION",
     pic_bank),
    ("CHESS",
     "GAME 9 DRAWN IN 41 MOVES",
     "SINDAROV STAYS TWO POINTS CLEAR OF GUKESH AT THE WORLD CHAMPIONSHIP",
     pic_chess),
    ("GAZA",
     "RAINS FLOOD GAZA'S REFUGEE CAMPS",
     "WINTER DOWNPOURS DEEPEN THE HUMANITARIAN CRISIS FOR DISPLACED FAMILIES",
     pic_rain),
    ("U.S.",
     "BOLTON GETS SIX MONTHS IN PRISON",
     "THE FORMER TRUMP ADVISER IS SENTENCED TO SIX MONTHS",
     pic_gavel),
]


def draw_story(cv, x, y, w, h, story):
    kicker, headline, deck, pic = story
    pic(cv, x, y, w, 42)
    cv.text(x, y + 48, kicker, 2, RED)
    lines = wrap(headline, w // 12)
    ty = y + 66
    for ln in lines[:2]:
        cv.text(x, ty, ln, 2, INK)
        ty += 16
    dlines = wrap(deck, w // 12)
    for ln in dlines[:3]:
        cv.text(x, ty, ln, 2, INK)
        ty += 16


# ---------------------------------------------------------------- page

def build_page():
    cv = Canvas(W, H, PAPER)
    # masthead
    cv.text_center(14, "THE WORLD", 7, INK)
    cv.text_center(72, "SATURDAY, 5 DECEMBER 2026", 2, INK)
    cv.hline(24, 102, W - 48, INK)
    cv.hline(24, 106, W - 48, INK)
    # lead
    cv.text(24, 122, "CUBA", 2, RED)
    cv.text(24, 142, "MYSTERY PLANE SCATTERS", 4, INK)
    cv.text(24, 174, "LEAFLETS OVER HAVANA", 4, INK)
    cv.text(24, 214, "CUBA SCRAMBLES FIGHTER JETS AS PRESIDENT DIAZ-CANEL CONDEMNS A FLAGRANT", 2, INK)
    cv.text(24, 230, "VIOLATION OF ITS AIRSPACE", 2, INK)
    cv.text(24, 248, "THE UNMARKED AIRCRAFT DROPPED FLYERS OVER THE CAPITAL ON FRIDAY", 2, INK)
    draw_lead_picture(cv, 24, 272, W - 48, 186)
    cv.text(24, 466, "A JET OVER HAVANA AS LEAFLETS FALL ON THE CAPITAL", 2, INK)
    cv.hline(24, 490, W - 48, INK)
    # 3x3 grid of stories
    gx, gy = 24, 504
    cw = (W - 48 - 2 * 16) // 3
    ch = 148
    for i, story in enumerate(STORIES):
        cx = gx + (i % 3) * (cw + 16)
        cy = gy + (i // 3) * (ch + 8)
        draw_story(cv, cx, cy, cw, ch, story)
        if i % 3 < 2:
            cv.vline(cx + cw + 8, cy + 4, ch - 8, (200, 192, 170))
    # footer
    cv.hline(24, 966, W - 48, INK)
    cv.text_center(978, "THE WORLD - SATURDAY, 5 DECEMBER 2026 - TEN STORIES THAT SHAPED THE DAY", 2, INK)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), build_page())


if __name__ == "__main__":
    main()
