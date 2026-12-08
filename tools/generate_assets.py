"""
generate_assets.py
------------------
Draws the ORIGINAL Latur Care logo and the in-app icon set with Pillow.

All artwork is generated from simple geometric shapes in this script, so the
brand assets are fully original (no copied hospital logos, no Red Cross
emblem, no government symbols). The finished PNG/ICO files are already
included in the assets/ folder, so students do NOT need to run this script.
It is kept so the design can be explained and regenerated:

    python tools/generate_assets.py
"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(BASE_DIR, "assets")
ICONS = os.path.join(ASSETS, "icons")
FONT_BOLD = os.path.join(ASSETS, "fonts", "DejaVuSans-Bold.ttf")
FONT_REG = os.path.join(ASSETS, "fonts", "DejaVuSans.ttf")

NAVY = (15, 23, 42)
TEAL = (13, 148, 136)
BLUE = (37, 99, 235)
SLATE = (100, 116, 139)
WHITE = (255, 255, 255)

SCALE = 4  # draw large, then shrink -> smooth anti-aliased edges


# ----------------------------------------------------------------------
# Logo mark: gradient rounded square + white heart + pulse line
# ----------------------------------------------------------------------
def _gradient(size, start, end):
    """Diagonal gradient from start colour (top-left) to end (bottom-right)."""
    img = Image.new("RGBA", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            px[x, y] = tuple(int(start[i] + (end[i] - start[i]) * t) for i in range(3)) + (255,)
    return img


def _heart_points(cx, cy, scale):
    """Classic parametric heart curve."""
    points = []
    for step in range(361):
        t = math.radians(step)
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        points.append((cx + x * scale, cy - y * scale))
    return points


def draw_logo_mark(size=512):
    big = size * 2
    mark = _gradient(big, TEAL, BLUE)
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 0.24), fill=255)
    mark.putalpha(mask)

    draw = ImageDraw.Draw(mark)
    heart = _heart_points(big * 0.5, big * 0.50, big * 0.0215)
    draw.polygon(heart, fill=WHITE)

    # ECG pulse line cut through the heart (in the brand teal)
    w = big
    pulse = [
        (w * 0.14, w * 0.52), (w * 0.36, w * 0.52), (w * 0.43, w * 0.40),
        (w * 0.51, w * 0.66), (w * 0.58, w * 0.30), (w * 0.65, w * 0.52),
        (w * 0.86, w * 0.52),
    ]
    line_w = int(w * 0.045)
    draw.line(pulse, fill=TEAL + (255,), width=line_w, joint="curve")
    for px, py in (pulse[0], pulse[-1]):
        r = line_w / 2
        draw.ellipse((px - r, py - r, px + r, py + r), fill=TEAL + (255,))
    return mark.resize((size, size), Image.LANCZOS)


def draw_full_logo(dark_text=True):
    """Horizontal logo: mark + 'Latur Care' wordmark + tagline (transparent)."""
    h = 220 * 2
    mark = draw_logo_mark(512).resize((h, h), Image.LANCZOS)
    title_font = ImageFont.truetype(FONT_BOLD, int(h * 0.36))
    tag_font = ImageFont.truetype(FONT_REG, int(h * 0.105))

    word1, word2 = "Latur", " Care"
    tagline = "SIMPLIFYING HEALTHCARE MANAGEMENT"
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w1 = tmp.textlength(word1, font=title_font)
    w2 = tmp.textlength(word2, font=title_font)
    tag_spacing = int(h * 0.018)
    tag_w = sum(tmp.textlength(ch, font=tag_font) + tag_spacing for ch in tagline)

    gap = int(h * 0.16)
    width = int(h + gap + max(w1 + w2, tag_w) + h * 0.05)
    img = Image.new("RGBA", (width, h), (0, 0, 0, 0))
    img.paste(mark, (0, 0), mark)
    draw = ImageDraw.Draw(img)

    text_x = h + gap
    first_color = NAVY if dark_text else WHITE
    tag_color = SLATE if dark_text else (203, 213, 225)
    draw.text((text_x, int(h * 0.10)), word1, font=title_font, fill=first_color)
    draw.text((text_x + w1, int(h * 0.10)), word2, font=title_font, fill=TEAL)
    x = text_x + 4
    for ch in tagline:
        draw.text((x, int(h * 0.66)), ch, font=tag_font, fill=tag_color)
        x += tmp.textlength(ch, font=tag_font) + tag_spacing
    return img.resize((width // 2, h // 2), Image.LANCZOS)


# ----------------------------------------------------------------------
# Line icon set (24 px, drawn at 96 px)
# ----------------------------------------------------------------------
def _round_line(draw, points, color, width):
    draw.line(points, fill=color, width=width, joint="curve")
    r = width / 2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def icon_dashboard(d, c, w):
    for x, y in ((14, 14), (52, 14), (14, 52), (52, 52)):
        d.rounded_rectangle((x, y, x + 30, y + 30), radius=7, outline=c, width=w)


def icon_patients(d, c, w):
    d.ellipse((32, 10, 64, 42), outline=c, width=w)
    d.arc((14, 50, 82, 118), start=180, end=360, fill=c, width=w)
    _round_line(d, [(14, 84), (82, 84)], c, w)


def icon_doctors(d, c, w):
    d.ellipse((24, 10, 56, 42), outline=c, width=w)
    d.arc((6, 50, 74, 118), start=180, end=360, fill=c, width=w)
    _round_line(d, [(6, 84), (74, 84)], c, w)
    _round_line(d, [(76, 30), (76, 58)], c, w)
    _round_line(d, [(62, 44), (90, 44)], c, w)


def icon_calendar(d, c, w):
    d.rounded_rectangle((10, 18, 86, 86), radius=10, outline=c, width=w)
    _round_line(d, [(10, 38), (86, 38)], c, w)
    _round_line(d, [(30, 8), (30, 26)], c, w)
    _round_line(d, [(66, 8), (66, 26)], c, w)
    for x in (28, 48, 68):
        for y in (54, 72):
            d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=c)


def icon_billing(d, c, w):
    pts = [(18, 8), (78, 8), (78, 88), (68, 80), (58, 88), (48, 80), (38, 88), (28, 80), (18, 88), (18, 8)]
    d.line(pts, fill=c, width=w, joint="curve")
    for y in (28, 44, 60):
        _round_line(d, [(32, y), (64, y)], c, w)


def icon_medicines(d, c, w):
    pill = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill)
    pd.rounded_rectangle((8, 30, 88, 66), radius=18, outline=c, width=w)
    _round_line(pd, [(48, 32), (48, 64)], c, w)
    return pill.rotate(45, resample=Image.BICUBIC)


def icon_reports(d, c, w):
    _round_line(d, [(10, 86), (86, 86)], c, w)
    d.rounded_rectangle((16, 50, 32, 78), radius=4, outline=c, width=w)
    d.rounded_rectangle((40, 30, 56, 78), radius=4, outline=c, width=w)
    d.rounded_rectangle((64, 12, 80, 78), radius=4, outline=c, width=w)


def icon_settings(d, c, w):
    cx, cy, teeth = 48, 48, 8
    pts = []
    for i in range(teeth * 4):
        ang = math.radians(i * 360 / (teeth * 4))
        r = 40 if (i % 4) in (0, 1) else 30
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    pts.append(pts[0])
    d.line(pts, fill=c, width=w, joint="curve")
    d.ellipse((34, 34, 62, 62), outline=c, width=w)


def icon_logout(d, c, w):
    d.line([(52, 14), (14, 14), (14, 82), (52, 82)], fill=c, width=w, joint="curve")
    _round_line(d, [(36, 48), (86, 48)], c, w)
    _round_line(d, [(70, 32), (86, 48), (70, 64)], c, w)


def icon_rupee(d, c, w):
    font = ImageFont.truetype(FONT_BOLD, 74)
    d.text((48, 50), "₹", font=font, fill=c, anchor="mm")


def icon_alert(d, c, w):
    d.line([(48, 10), (88, 84), (8, 84), (48, 10)], fill=c, width=w, joint="curve")
    _round_line(d, [(48, 36), (48, 58)], c, w)
    d.ellipse((43, 67, 53, 77), fill=c)


def icon_check(d, c, w):
    d.ellipse((8, 8, 88, 88), outline=c, width=w)
    _round_line(d, [(28, 50), (42, 64), (68, 34)], c, w)


def icon_clock(d, c, w):
    d.ellipse((8, 8, 88, 88), outline=c, width=w)
    _round_line(d, [(48, 26), (48, 50), (64, 60)], c, w)


def icon_pulse(d, c, w):
    _round_line(d, [(6, 52), (28, 52), (38, 28), (52, 76), (62, 40), (70, 52), (90, 52)], c, w)


def icon_search(d, c, w):
    d.ellipse((10, 10, 66, 66), outline=c, width=w)
    _round_line(d, [(60, 60), (86, 86)], c, w)


def icon_plus(d, c, w):
    _round_line(d, [(48, 14), (48, 82)], c, w)
    _round_line(d, [(14, 48), (82, 48)], c, w)


ICON_DRAWERS = {
    "dashboard": icon_dashboard, "patients": icon_patients, "doctors": icon_doctors,
    "appointments": icon_calendar, "billing": icon_billing, "medicines": icon_medicines,
    "reports": icon_reports, "settings": icon_settings, "logout": icon_logout,
    "rupee": icon_rupee, "alert": icon_alert, "check": icon_check, "clock": icon_clock,
    "pulse": icon_pulse, "search": icon_search, "plus": icon_plus,
}

ICON_COLORS = {
    "white": WHITE,
    "muted": (148, 163, 184),
    "teal": TEAL,
    "blue": BLUE,
    "navy": NAVY,
}


def draw_icon(name, color, size=24):
    canvas = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    result = ICON_DRAWERS[name](draw, color + (255,), 8)
    if isinstance(result, Image.Image):
        canvas = result
    return canvas.resize((size, size), Image.LANCZOS)


def main():
    os.makedirs(ICONS, exist_ok=True)
    mark = draw_logo_mark(512)
    mark.save(os.path.join(ASSETS, "logo_mark.png"))
    draw_full_logo(dark_text=True).save(os.path.join(ASSETS, "logo.png"))
    draw_full_logo(dark_text=False).save(os.path.join(ASSETS, "logo_white.png"))
    mark.save(os.path.join(ASSETS, "latur_care.ico"),
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    for name in ICON_DRAWERS:
        for color_name, color in ICON_COLORS.items():
            draw_icon(name, color, 24).save(os.path.join(ICONS, f"{name}_{color_name}.png"))
    print("Assets written to", ASSETS)


if __name__ == "__main__":
    main()
