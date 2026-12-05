"""news-image-20261205: front page of THE WORLD, Saturday 5 December 2026.

Self-contained, standard library only. Draws a broadsheet front page that
sums up the day's world news in one 1024x1024 PNG and writes it to
/output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

No network, no randomness, no timestamps: two runs write identical bytes.
The bitmap font below is drawn from scratch for this entry (5x7 glyphs,
upper case, digits and punctuation); every story is set in it.
"""

import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (247, 243, 232)   # newsprint off-white
INK = (17, 17, 17)        # near-black ink
RED = (139, 26, 26)       # dark red accent for kickers and lead rules
GREY = (110, 104, 92)     # warm grey for secondary rules
LIGHT = (232, 226, 210)   # light panel fill


def _crc(data):
    return zlib.crc32(data) & 0xFFFFFFFF


def _chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", _crc(kind + data)))


def write_png(path, width, height, rgb):
    """Write an 8-bit RGB PNG. Deterministic: filter 0, level 9."""
    rows = bytearray()
    stride = width * 3
    for y in range(height):
        rows.append(0)
        rows += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    blob = (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(bytes(rows), 9))
            + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(blob)
    return len(blob)


class Canvas:
    def __init__(self, width, height, bg):
        self.w = width
        self.h = height
        self.px = bytearray(width * height * 3)
        self.fill_rect(0, 0, width, height, bg)

    def put(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        r, g, b = color
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color):
        # Bresenham line.
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.put(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color, fill=False):
        # Midpoint circle; filled by spanning each outline row.
        x = 0
        y = r
        d = 1 - r
        pts = set()
        while x <= y:
            for sx, sy in ((x, y), (y, x), (-x, y), (-y, x),
                           (x, -y), (y, -x), (-x, -y), (-y, -x)):
                pts.add((cx + sx, cy + sy))
            x += 1
            if d < 0:
                d += 2 * x + 1
            else:
                y -= 1
                d += 2 * (x - y) + 1
        if fill:
            rows = {}
            for px, py in pts:
                rows.setdefault(py, []).append(px)
            for py, xs in rows.items():
                self.hline(min(xs), py, max(xs) - min(xs) + 1, color)
        else:
            for px, py in pts:
                self.put(px, py, color)

    def disc(self, cx, cy, r, color):
        self.circle(cx, cy, r, color, fill=True)

    def ring(self, cx, cy, r, color, t=2):
        for rr in range(r - t + 1, r + 1):
            self.circle(cx, cy, rr, color)

    def triangle(self, x0, y0, x1, y1, x2, y2, color):
        # Filled triangle via edge scanlines.
        ys = sorted(((x0, y0), (x1, y1), (x2, y2)), key=lambda p: p[1])
        (ax, ay), (bx, by), (cx, cy) = ys

        def edge(xa, ya, xb, yb, y):
            if yb == ya:
                return xa
            return xa + (xb - xa) * (y - ya) / (yb - ya)

        for y in range(ay, cy + 1):
            if y < by:
                xa = edge(ax, ay, bx, by, y)
                xb = edge(ax, ay, cx, cy, y)
            else:
                xa = edge(bx, by, cx, cy, y)
                xb = edge(ax, ay, cx, cy, y)
            self.hline(int(min(xa, xb)), y, int(abs(xb - xa)) + 1, color)


# ---------------------------------------------------------------------------
# Bitmap font: 5 wide x 7 tall, drawn from scratch for this entry.
# "#" is ink, "." is blank. Upper case, digits and punctuation only;
# all copy is set in upper case.
# ---------------------------------------------------------------------------

FONT = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    '"': (".#.#.", ".#.#.", ".#.#.", ".....", ".....", ".....", "....."),
    "'": ("..#..", "..#..", "..#..", ".....", ".....", ".....", "....."),
    "(": ("...##", "..#..", ".#...", ".#...", ".#...", "..#..", "...##"),
    ")": ("##...", "..#..", "...#.", "...#.", "...#.", "..#..", "##..."),
    ",": (".....", ".....", ".....", ".....", ".##..", ".##..", ".#..."),
    "-": (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    ":": (".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."),
    ";": (".....", ".##..", ".##..", ".....", ".##..", ".##..", ".#..."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"),
    "$": ("..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#.."),
    "+": (".....", "..#..", "..#..", ".###.", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    "\u2014": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
}


def text_width(text, scale):
    """Pixel width of text at the given scale (6 units per glyph)."""
    if not text:
        return 0
    return len(text) * 6 * scale - scale


def draw_text(cv, x, y, text, scale, color):
    """Draw upper-case text; unknown glyphs fall back to '?'. Returns x end."""
    cx = x
    for ch in text:
        rows = FONT.get(ch, FONT["?"])
        if ch == " ":
            cx += 6 * scale
            continue
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "#":
                    cv.fill_rect(cx + c * scale, y + r * scale,
                                 scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_centered(cv, cx, y, text, scale, color):
    draw_text(cv, cx - text_width(text, scale) // 2, y, text, scale, color)


def wrap_text(text, max_w, scale):
    """Greedy word wrap to pixel width; returns a list of lines."""
    lines = []
    cur = ""
    for word in text.split(" "):
        trial = word if not cur else cur + " " + word
        if text_width(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_wrapped(cv, x, y, text, max_w, scale, color, leading, max_lines=99):
    """Draw wrapped text; returns the y just below the last line drawn."""
    lines = wrap_text(text, max_w, scale)[:max_lines]
    for i, line in enumerate(lines):
        draw_text(cv, x, y + i * leading, line, scale, color)
    return y + len(lines) * leading


# ---------------------------------------------------------------------------
# Pictograms. Each takes (cv, x, y, w, h) and draws inside that box.
# Simple bold shapes in ink with a red accent: readable at small sizes.
# ---------------------------------------------------------------------------

def icon_plane_panel(cv, x, y, w, h):
    """Lead illustration: a jet over the Havana skyline, leaflets falling."""
    cv.fill_rect(x, y, w, h, LIGHT)
    cv.hline(x, y, w, INK, 1)
    cv.hline(x, y + h - 1, w, INK, 1)
    cv.vline(x, y, h, INK, 1)
    cv.vline(x + w - 1, y, h, INK, 1)
    base = y + h - 14
    for bx, bw, bh in ((x + 12, 42, 58), (x + 60, 30, 84), (x + 96, 36, 66),
                       (x + 138, 44, 96), (x + 188, 28, 70), (x + 222, 38, 88),
                       (x + 266, 34, 60)):
        cv.fill_rect(bx, base - bh, bw, bh, INK)
    px, py = x + 150, y + 82
    cv.fill_rect(px - 78, py - 6, 142, 12, INK)
    cv.triangle(px + 64, py - 6, px + 64, py + 6, px + 94, py, INK)
    cv.triangle(px - 76, py - 6, px - 62, py - 6, px - 76, py - 24, INK)
    cv.triangle(px + 2, py + 5, px + 20, py + 5, px - 18, py + 30, INK)
    cv.triangle(px - 66, py + 6, px - 50, py + 6, px - 58, py + 18, INK)
    for wx in (px - 46, px - 20, px + 6, px + 32):
        cv.disc(wx, py - 1, 3, PAPER)
    for lx, ly in ((px - 128, py + 46), (px - 102, py + 68), (px - 76, py + 90),
                   (px - 48, py + 66), (px - 22, py + 88), (px + 4, py + 62)):
        cv.fill_rect(lx, ly, 12, 8, PAPER)
        cv.hline(lx, ly, 12, INK, 1)
        cv.hline(lx, ly + 7, 12, INK, 1)
        cv.vline(lx, ly, 8, INK, 1)
        cv.vline(lx + 11, ly, 8, INK, 1)


def icon_coin(cv, x, y, w, h):
    cx, cy = x + 28, y + 22
    cv.ring(cx, cy, 18, INK, 3)
    draw_text(cv, cx - 8, cy - 11, "B", 3, INK)
    ax = x + 58
    cv.fill_rect(ax - 2, y + 6, 4, 22, RED)
    cv.triangle(ax - 9, y + 26, ax + 9, y + 26, ax, y + 40, RED)


def icon_kyiv(cv, x, y, w, h):
    base = y + 40
    cv.fill_rect(x + 2, base - 18, 16, 18, INK)
    cv.fill_rect(x + 22, base - 24, 14, 24, INK)
    cv.disc(x + 29, y + 16, 5, INK)
    cv.fill_rect(x + 40, base - 14, 18, 14, INK)
    bx, by = x + 29, y + 11
    for dx, dy in ((-12, -7), (-6, -9), (0, -10), (6, -9), (12, -7)):
        cv.line(bx, by, bx + dx, by + dy, RED)


def icon_flame(cv, x, y, w, h):
    cx = x + 30
    cv.disc(cx, y + 26, 13, RED)
    cv.triangle(cx - 13, y + 26, cx + 13, y + 26, cx, y + 4, RED)
    cv.disc(cx, y + 30, 6, PAPER)
    cv.triangle(cx - 6, y + 30, cx + 6, y + 30, cx, y + 18, PAPER)
    cv.hline(x + 8, y + 41, w - 16, INK, 2)


def icon_flag(cv, x, y, w, h):
    cv.fill_rect(x + 6, y + 6, 52, 32, RED)
    cv.disc(x + 16, y + 14, 3, PAPER)
    for sx, sy in ((x + 30, y + 10), (x + 36, y + 16),
                   (x + 34, y + 24), (x + 26, y + 26)):
        cv.disc(sx, sy, 2, PAPER)
    cv.vline(x + 6, y + 6, h - 6, INK, 2)


def icon_thermo(cv, x, y, w, h):
    cv.fill_rect(x + 24, y + 4, 10, 26, INK)
    cv.disc(x + 29, y + 34, 9, INK)
    cv.fill_rect(x + 26, y + 12, 6, 16, RED)
    cv.disc(x + 29, y + 34, 5, RED)
    sx, sy = x + 56, y + 12
    cv.disc(sx, sy, 7, RED)
    for dx, dy in ((-13, 0), (13, 0), (0, -13), (0, 13),
                   (-9, -9), (9, -9), (-9, 9), (9, 9)):
        cv.line(sx + dx * 10 // 13, sy + dy * 10 // 13,
                sx + dx, sy + dy, RED)


def icon_bank(cv, x, y, w, h):
    cv.triangle(x + 6, y + 16, x + 40, y + 16, x + 23, y + 2, INK)
    for cx in (x + 10, x + 20, x + 30):
        cv.fill_rect(cx, y + 18, 5, 18, INK)
    cv.fill_rect(x + 6, y + 38, 34, 4, INK)
    draw_text(cv, x + 46, y + 12, "%", 3, RED)


def icon_chess(cv, x, y, w, h):
    s = 10
    ox, oy = x + 6, y + 2
    for r in range(4):
        for c in range(4):
            if (r + c) % 2 == 0:
                cv.fill_rect(ox + c * s, oy + r * s, s, s, INK)
    cv.hline(ox, oy, 40, INK, 1)
    cv.hline(ox, oy + 40, 40, INK, 1)
    cv.vline(ox, oy, 40, INK, 1)
    cv.vline(ox + 40, oy, 40, INK, 1)
    cv.fill_rect(ox + 20, oy + 10, 10, 10, RED)


def icon_rain(cv, x, y, w, h):
    cv.disc(x + 20, y + 14, 8, INK)
    cv.disc(x + 32, y + 11, 10, INK)
    cv.disc(x + 44, y + 14, 8, INK)
    cv.fill_rect(x + 12, y + 14, 40, 8, INK)
    for rx in (x + 16, x + 28, x + 40, x + 50):
        cv.line(rx, y + 26, rx - 3, y + 34, RED)
    cv.triangle(x + 10, y + 42, x + 26, y + 42, x + 18, y + 30, INK)
    cv.triangle(x + 32, y + 42, x + 52, y + 42, x + 42, y + 28, INK)


def icon_court(cv, x, y, w, h):
    cv.triangle(x + 4, y + 14, x + 44, y + 14, x + 24, y + 2, INK)
    for cx in (x + 8, x + 17, x + 26, x + 35):
        cv.fill_rect(cx, y + 16, 4, 18, INK)
    cv.fill_rect(x + 4, y + 36, 40, 4, INK)
    cv.fill_rect(x + 54, y + 8, 12, 6, RED)
    cv.line(x + 60, y + 14, x + 52, y + 34, RED)


# ---------------------------------------------------------------------------
# Stories: (kicker, headline, deck, pictogram). Facts as reported on 5 Dec.
# ---------------------------------------------------------------------------

STORIES = [
    ("MARKETS",
     "BITCOIN SLIDES BELOW $50,000",
     "FEARS OVER ENCRYPTION SECURITY AFTER A 14% SLIDE",
     icon_coin),
    ("UKRAINE",
     "RUSSIAN STRIKES KILL 25 IN KYIV",
     "GERMAN EMBASSY BUILDING DAMAGED; BERLIN SUMMONS MOSCOW'S ENVOY",
     icon_kyiv),
    ("RUSSIA",
     "FIRE AT SAROV NUCLEAR CENTRE KILLS FIVE",
     "OFFICIALS SAY NO RADIATION RISK FROM THE BLAZE AT THE RESEARCH SITE",
     icon_flame),
    ("CHINA",
     "KIM JONG UN ENDS FIRST STATE VISIT TO CHINA",
     "THE NORTH KOREAN LEADER'S FIRST STATE VISIT DRAWS TO A CLOSE",
     icon_flag),
    ("CLIMATE",
     "SUPER EL NINO TO RUN INTO 2027",
     "WMO WARNS THE POWERFUL PATTERN WILL PROLONG EXTREME WEATHER RISKS",
     icon_thermo),
    ("INDIA",
     "INDIA LIFTS KEY RATE TO 6%",
     "RESERVE BANK RAISES REPO BY 50 POINTS TO TAME INFLATION",
     icon_bank),
    ("CHESS",
     "GAME 9 DRAWN IN 41 MOVES",
     "SINDAROV STAYS TWO POINTS CLEAR OF GUKESH AT THE WORLD CHAMPIONSHIP",
     icon_chess),
    ("GAZA",
     "RAINS FLOOD GAZA'S REFUGEE CAMPS",
     "WINTER DOWNPOURS DEEPEN THE HUMANITARIAN CRISIS FOR DISPLACED FAMILIES",
     icon_rain),
    ("U.S.",
     "BOLTON GETS SIX MONTHS IN PRISON",
     "THE FORMER TRUMP ADVISER IS SENTENCED TO SIX MONTHS",
     icon_court),
]


def render_cell(cv, x, y, w, kicker, headline, dek, icon):
    draw_text(cv, x, y, kicker, 1, RED)
    hy = y + 12
    lines = wrap_text(headline, w, 2)[:3]
    for i, ln in enumerate(lines):
        draw_text(cv, x, hy + i * 15, ln, 2, INK)
    dy = hy + len(lines) * 15 + 5
    for i, ln in enumerate(wrap_text(dek, w, 1)[:4]):
        draw_text(cv, x, dy + i * 9, ln, 1, INK)
    icon(cv, x, y + 118, 72, 44)


def draw_masthead(cv):
    draw_text_centered(cv, W // 2, 28, "THE WORLD", 7, INK)
    draw_text_centered(cv, W // 2, 92, "SATURDAY, 5 DECEMBER 2026", 2, INK)
    cv.hline(36, 120, W - 72, INK, 3)
    cv.hline(36, 126, W - 72, INK, 1)


def draw_lead(cv):
    draw_text(cv, 36, 148, "CUBA \u2014 LEAD STORY", 2, RED)
    for i, ln in enumerate(("MYSTERY PLANE", "SCATTERS LEAFLETS", "OVER HAVANA")):
        draw_text(cv, 36, 176 + i * 30, ln, 4, INK)
    y = draw_wrapped(
        cv, 36, 280,
        "CUBA SCRAMBLES FIGHTER JETS AS PRESIDENT DIAZ-CANEL CONDEMNS "
        "A FLAGRANT VIOLATION OF ITS AIRSPACE",
        600, 2, INK, 18)
    draw_wrapped(
        cv, 36, y + 10,
        "THE UNMARKED AIRCRAFT DROPPED FLYERS OVER THE CAPITAL ON FRIDAY",
        600, 2, INK, 18)
    icon_plane_panel(cv, 664, 146, 324, 274)
    cv.hline(36, 432, W - 72, INK, 2)


def draw_grid(cv):
    cols = (36, 362, 688)
    rows = (452, 632, 812)
    for i, (kicker, head, dek, icon) in enumerate(STORIES):
        render_cell(cv, cols[i % 3], rows[i // 3], 300,
                    kicker, head, dek, icon)
    for vx in (348, 674):
        cv.vline(vx, 452, 528, GREY, 1)


def draw_footer(cv):
    cv.hline(36, 992, W - 72, GREY, 1)
    draw_text_centered(
        cv, W // 2, 1002,
        "THE WORLD \u2014 SATURDAY, 5 DECEMBER 2026 \u2014 "
        "TEN STORIES THAT SHAPED THE DAY",
        1, INK)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas(W, H, PAPER)
    draw_masthead(cv)
    draw_lead(cv)
    draw_grid(cv)
    draw_footer(cv)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, W, H, cv.px)
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
