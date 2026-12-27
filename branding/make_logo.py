"""BAM! logo: a comic "BAM!" burst on the app's purple -> pink -> orange gradient, with a green
"results going up" arrow. One set of shapes -> SVG files and PNG app icons (Pillow + numpy).

    python branding/make_logo.py

Letters are drawn as thick rounded strokes, not a font, so the logo looks the same everywhere.
"""

from __future__ import annotations

import itertools
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
APP_ASSETS = HERE.parent / "coach-app" / "assets"

PURPLE, PINK, ORANGE = "#7c3aed", "#db2777", "#f97316"
INK, YELLOW, GREEN, WHITE = "#3b1f5c", "#ffd23f", "#22c55e", "#ffffff"


# ---------------------------------------------------------------- shapes (1024 x 1024 design space)
def semicircle(cx, cy, r, steps=18):
    """Points along a half circle, for the rounded ends of the letter strokes."""
    return [(cx + r * math.sin(math.pi * i / steps), cy - r * math.cos(math.pi * i / steps)) for i in range(steps + 1)]


def letters():
    """B A M ! on a 0..100 high grid, as polylines."""
    b_strokes = [
        [(10, 100), (10, 0), (32, 0), *semicircle(32, 25, 25)[1:], (10, 50)],
        [(10, 50), (37, 50), *semicircle(37, 75, 25)[1:], (10, 100)],
    ]
    a_strokes = [[(78, 100), (106, 0), (134, 100)], [(88, 66), (124, 66)]]
    m_strokes = [[(154, 100), (154, 0), (184, 56), (214, 0), (214, 100)]]
    bang = [[(240, 0), (240, 60)], [(240, 96), (240, 96.5)]]
    return b_strokes + a_strokes + m_strokes + bang


def place(lines, scale, cx, cy, angle_deg):
    """Scale, rotate and move letter strokes to their place on the badge."""
    xs = [x for l in lines for x, _ in l]
    ys = [y for l in lines for _, y in l]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    a = math.radians(angle_deg)
    out = []
    for l in lines:
        pts = []
        for x, y in l:
            dx, dy = (x - mx) * scale, (y - my) * scale
            pts.append((cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)))
        out.append(pts)
    return out


def burst(cx, cy, r_out, r_in, n=16, rot=-6):
    """Points of the comic-book burst star."""
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        # slightly uneven spikes feel hand-drawn
        r *= 1 + 0.05 * math.sin(i * 2.3)
        a = math.radians(rot) + math.pi * i / n
        pts.append((cx + r * math.sin(a), cy - r * math.cos(a)))
    return pts


def sparkle(cx, cy, r):
    """Points of a four-pointed sparkle."""
    k = r * 0.28
    return [
        (cx, cy - r),
        (cx + k, cy - k),
        (cx + r, cy),
        (cx + k, cy + k),
        (cx, cy + r),
        (cx - k, cy + k),
        (cx - r, cy),
        (cx - k, cy - k),
    ]


def design(k=1.0, cx=512, cy=512):
    """Everything inside the badge, scaled by k around (cx, cy)."""

    def s(pts):
        return [(cx + (x - 512) * k, cy + (y - 512) * k) for x, y in pts]

    word = [s(l) for l in place(letters(), 2.5, 512, 440, -8)]
    line = [(262, 790), (405, 738), (520, 772), (690, 676)]
    (x1, y1), (x2, y2) = line[-2], line[-1]
    ang = math.atan2(y2 - y1, x2 - x1)
    tip = (x2 + 62 * math.cos(ang), y2 + 62 * math.sin(ang))

    def side(a):
        return (x2 + 44 * math.cos(ang + a), y2 + 44 * math.sin(ang + a))

    arrow = s(line)
    head = s([tip, side(math.pi / 2), side(-math.pi / 2)])
    return {
        "burst": s(burst(512, 485, 420, 318)),
        "word": word,
        "arrow": arrow,
        "head": head,
        "sparks": [s(sparkle(160, 175, 46)), s(sparkle(872, 820, 38)), s(sparkle(880, 190, 26))],
        "w_word": 46 * k,
        "w_line": 34 * k,
        "outline": 26 * k,
        "shadow": (12 * k, 14 * k),
    }


# ---------------------------------------------------------------- SVG
def _pts(p):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)


def svg_badge(d, with_bg=True, size=1024):
    """The badge as SVG markup, optionally on its gradient background."""
    o = d["outline"]
    sx, sy = d["shadow"]
    parts = []
    if with_bg:
        parts.append(
            f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{PURPLE}"/>'
            f'<stop offset=".55" stop-color="{PINK}"/><stop offset="1" stop-color="{ORANGE}"/></linearGradient></defs>'
            f'<rect width="{size}" height="{size}" rx="{size * 0.22:.0f}" fill="url(#bg)"/>'
        )
    parts += [f'<polygon points="{_pts(p)}" fill="{WHITE}" opacity=".9"/>' for p in d["sparks"]]
    parts.append(f'<polygon points="{_pts(d["burst"])}" fill="{INK}" transform="translate({sx},{sy})" opacity=".35"/>')
    parts.append(
        f'<polygon points="{_pts(d["burst"])}" fill="{YELLOW}" stroke="{INK}" stroke-width="{o * 0.7:.1f}" stroke-linejoin="round"/>'
    )

    def lines(pts_list, color, w, extra=""):
        return "".join(
            f'<polyline points="{_pts(p)}" fill="none" stroke="{color}" stroke-width="{w:.1f}" stroke-linecap="round" stroke-linejoin="round"{extra}/>'
            for p in pts_list
        )

    # green arrow under the word
    parts.append(lines([d["arrow"]], INK, d["w_line"] + o))
    parts.append(
        f'<polygon points="{_pts(d["head"])}" fill="{INK}" stroke="{INK}" stroke-width="{o:.1f}" stroke-linejoin="round"/>'
    )
    parts.append(lines([d["arrow"]], GREEN, d["w_line"]))
    parts.append(f'<polygon points="{_pts(d["head"])}" fill="{GREEN}"/>')
    # word: shadow, outline, white
    parts.append(lines(d["word"], INK, d["w_word"] + o, f' transform="translate({sx},{sy})"'))
    parts.append(lines(d["word"], INK, d["w_word"] + o))
    parts.append(lines(d["word"], WHITE, d["w_word"]))
    return "".join(parts)


def write_svgs():
    """Write bam-icon.svg and bam-wordmark.svg."""
    d = design()
    (HERE / "bam-icon.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" role="img" aria-label="BAM!">{svg_badge(d)}</svg>\n',
        encoding="utf-8",
    )
    word = (
        '<text x="1104" y="470" font-family="Figtree, \'Segoe UI\', system-ui, sans-serif" font-weight="900" font-size="300" '
        f'fill="{INK}" letter-spacing="-8">BAM!</text>'
        '<text x="1112" y="660" font-family="Figtree, \'Segoe UI\', system-ui, sans-serif" font-weight="800" font-size="118" '
        f'fill="{PINK}">Set goals. Live results.</text>'
    )
    (HERE / "bam-wordmark.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2700 1024" role="img" aria-label="BAM! Set goals. Live results.">{svg_badge(d)}{word}</svg>\n',
        encoding="utf-8",
    )


# ---------------------------------------------------------------- PNG (drawn 4x, then scaled down for smooth edges)
SS = 4


def _hex(c, a=255):
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)


def _gradient(n):
    t = np.add.outer(np.arange(n), np.arange(n)) / (2 * (n - 1))
    stops = [(0, _hex(PURPLE)), (0.55, _hex(PINK)), (1, _hex(ORANGE))]
    out = np.zeros((n, n, 4), dtype=np.float32)
    for (t0, c0), (t1, c1) in itertools.pairwise(stops):
        m = (t >= t0) & (t <= t1)
        f = ((t - t0) / (t1 - t0))[..., None]
        out[m] = (np.array(c0) * (1 - f) + np.array(c1) * f)[m]
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def _stroke(dr, pts, color, w):
    for a, b in itertools.pairwise(pts):
        dr.line([a, b], fill=color, width=round(w))
    for x, y in pts:
        r = w / 2
        dr.ellipse([x - r, y - r, x + r, y + r], fill=color)


def png_badge(size, with_bg=True, k=1.0, mono=None):
    """Draw the badge as a PNG, supersampled for smooth edges."""
    n = size * SS
    d = design(k)
    sc = n / 1024

    def scaled(pts):
        return [(x * sc, y * sc) for x, y in pts]

    img = _gradient(n) if with_bg else Image.new("RGBA", (n, n), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    col = (lambda c, a=255: _hex(mono, a)) if mono else _hex
    o, (sx, sy) = d["outline"] * sc, (d["shadow"][0] * sc, d["shadow"][1] * sc)

    def shift(pts):
        return [(x + sx, y + sy) for x, y in pts]

    if not mono:
        for p in d["sparks"]:
            dr.polygon(scaled(p), fill=_hex(WHITE, 230))
        dr.polygon(shift(scaled(d["burst"])), fill=_hex(INK, 90))
        dr.polygon(scaled(d["burst"]), fill=_hex(YELLOW), outline=_hex(INK), width=int(o * 0.7))
        _stroke(dr, scaled(d["arrow"]), _hex(INK), d["w_line"] * sc + o)
        dr.polygon(scaled(d["head"]), fill=_hex(INK), outline=_hex(INK), width=int(o))
        _stroke(dr, scaled(d["arrow"]), _hex(GREEN), d["w_line"] * sc)
        dr.polygon(scaled(d["head"]), fill=_hex(GREEN))
        for l in d["word"]:
            _stroke(dr, shift(scaled(l)), _hex(INK), d["w_word"] * sc + o)
        for l in d["word"]:
            _stroke(dr, scaled(l), _hex(INK), d["w_word"] * sc + o)
    for l in d["word"]:
        _stroke(dr, scaled(l), col(WHITE), d["w_word"] * sc)
    if with_bg:  # rounded corners for the stand-alone logo PNG
        mask = Image.new("L", (n, n), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, n - 1, n - 1], radius=int(n * 0.22), fill=255)
        img.putalpha(mask)
    return img.resize((size, size), Image.Resampling.LANCZOS)


def write_pngs():
    """Write the PNG icons for the branding folder and the phone app."""
    png_badge(1024).save(HERE / "bam-icon-1024.png")
    # wordmark: same layout and size as bam-wordmark.svg (2700 x 1024)
    wm = Image.new("RGBA", (2700, 1024), (0, 0, 0, 0))
    wm.alpha_composite(png_badge(1024), (0, 0))
    dr = ImageDraw.Draw(wm)
    big = ImageFont.truetype("C:/Windows/Fonts/seguibl.ttf", 300)
    small = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 118)
    x = 1104
    for ch in "BAM!":  # letter-spacing -8, as in the SVG
        dr.text((x, 470), ch, font=big, fill=_hex(INK), anchor="ls")
        x += dr.textlength(ch, font=big) - 8
    dr.text((1112, 660), "Set goals. Live results.", font=small, fill=_hex(PINK), anchor="ls")
    box = wm.getbbox()
    wm = wm.crop((0, 0, min(2700, box[2] + 40), 1024))
    wm.save(HERE / "bam-wordmark.png")
    white = Image.new("RGB", wm.size, (255, 255, 255))
    white.paste(wm, mask=wm.split()[3])
    white.save(HERE / "bam-wordmark.jpg", quality=95)

    # phone app icons (Expo): iOS icon must be square with no transparency, so no rounded corners
    full = png_badge(1024)
    flat = Image.new("RGBA", (1024, 1024))
    flat.alpha_composite(_gradient(1024))
    flat.alpha_composite(png_badge(1024, with_bg=False))
    flat.convert("RGB").save(APP_ASSETS / "icon.png")
    # Android adaptive icon: gradient background + badge inside the 66% safe zone + one-colour version
    _gradient(1024).convert("RGB").save(APP_ASSETS / "android-icon-background.png")
    png_badge(1024, with_bg=False, k=0.62).save(APP_ASSETS / "android-icon-foreground.png")
    png_badge(1024, with_bg=False, k=0.62, mono=WHITE).save(APP_ASSETS / "android-icon-monochrome.png")
    png_badge(1024, with_bg=False, k=0.8).save(APP_ASSETS / "splash-icon.png")
    full.resize((48, 48), Image.Resampling.LANCZOS).save(APP_ASSETS / "favicon.png")


if __name__ == "__main__":
    write_svgs()
    write_pngs()
    print("wrote", sorted(p.name for p in HERE.iterdir() if p.suffix in (".svg", ".png")))
