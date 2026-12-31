"""Generates placeholder textile artwork for the sample catalogue. Replace with real photography."""
import io
import random

from django.core.files.base import ContentFile
from PIL import Image, ImageChops, ImageDraw, ImageFilter


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def textile(colour, pattern, view=0, size=(1200, 1500), seed=1):
    rnd = random.Random(f"{colour}-{pattern}-{seed}")
    base = _rgb(colour)
    light = _mix(base, (250, 244, 230), 0.55)
    dark = _mix(base, (30, 24, 20), 0.45)
    accent = light if sum(base) < 450 else dark
    gold = (178, 146, 86)
    W, H = size
    img = Image.new("RGB", size, base)
    d = ImageDraw.Draw(img)
    p = pattern.lower()
    if "check" in p or "jacquard" in p or "houndstooth" in p:
        step = 60
        for y in range(0, H, step):
            for x in range(0, W, step):
                if (x // step + y // step) % 2 == 0:
                    cx, cy = x + step // 2, y + step // 2
                    d.polygon([(cx, cy - 24), (cx + 24, cy), (cx, cy + 24), (cx - 24, cy)], fill=accent)
                    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=base)
                else:
                    d.line([x, y, x + step, y + step], fill=accent, width=3)
                    d.line([x + step, y, x, y + step], fill=accent, width=3)
    elif "paisley" in p or "embroider" in p:
        for y in range(80, H, 190):
            for x in range(80 + (y // 190 % 2) * 95, W, 190):
                for r, c in ((52, accent), (36, base), (20, gold)):
                    d.pieslice([x - r, y - r, x + r, y + r], 0, 270, fill=c)
                    d.ellipse([x, y - r, x + r, y], fill=c)
    elif "stripe" in p or "ombre" in p:
        x = 0
        while x < W:
            w = rnd.choice([12, 24, 48, 90])
            d.rectangle([x, 0, x + w, H], fill=rnd.choice([base, light, dark, base]))
            x += w
    # border band and gold threads
    for y in (90, H - 190):
        d.rectangle([0, y, W, y + 70], fill=dark)
        for off in (12, 56):
            d.line([0, y + off, W, y + off], fill=gold, width=5)
        for x in range(20, W, 48):
            d.polygon([(x, y + 35), (x + 12, y + 23), (x + 24, y + 35), (x + 12, y + 47)], fill=gold)
    # weave grain
    noise = Image.effect_noise(size, 34).convert("RGB")
    img = ImageChops.overlay(img, noise)
    # soft folds
    shade = Image.new("L", (W, 1))
    phase = rnd.random() * 6
    import math
    shade.putdata([int(212 + 43 * math.sin(x / 105 + phase) * math.cos(x / 260)) for x in range(W)])
    img = ImageChops.multiply(img, shade.resize(size).convert("RGB"))
    # fringe
    d = ImageDraw.Draw(img)
    d.rectangle([0, H - 100, W, H], fill=(243, 238, 228))
    for x in range(6, W, 17):
        d.line([x, H - 104, x + rnd.randint(-9, 9), H - rnd.randint(8, 28)], fill=base, width=6)
    if view == 1:  # close detail
        img = img.crop((300, 0, 800, 625)).resize(size, Image.LANCZOS).filter(ImageFilter.SHARPEN)
    elif view == 2:  # folded
        folded = Image.new("RGB", size, (236, 229, 216))
        piece = img.resize((840, 1050)).rotate(-8, expand=True, fillcolor=(236, 229, 216))
        folded.paste(piece, ((W - piece.width) // 2, (H - piece.height) // 2))
        img = folded
    return img


def as_file(img, name):
    buf = io.BytesIO()
    img.save(buf, "WEBP", quality=82)
    return ContentFile(buf.getvalue(), name=name)
