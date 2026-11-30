"""WCAG 2.2 contrast helpers and the overlay plate reader shared by
tests/test_design_contrast.py and tests/test_ux_review.py
(TEST-IMPORT-ALLOW-2: no test module imports another)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERLAY_CSS = ROOT / "app" / "overlay" / "overlay.css"


def hex_rgb(h):
    h = h.strip().lstrip("#")
    assert re.fullmatch(r"[0-9a-fA-F]{6}", h), h
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb):
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def over(fg, alpha, bg):
    return tuple(round(alpha * f + (1 - alpha) * g) for f, g in zip(fg, bg))


def overlay_vars():
    css = OVERLAY_CSS.read_text(encoding="ascii")
    root = re.search(r":root\s*\{(.*?)\}", css, re.S).group(1)
    out = {}
    for name, value in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", root):
        out[name] = value.strip()
    return out


_PLATE_RE = re.compile(
    r"rgba\(\s*(\d+),\s*(\d+),\s*(\d+),\s*"
    r"(?:var\(\s*--al-plate-a\s*,\s*([\d.]+)\s*\)|([\d.]+))\s*\)")


def plate(v=None):
    """(rgb, default alpha) of --al-plate; the alpha may be the fallback of
    var(--al-plate-a, <default>)."""
    v = v or overlay_vars()
    m = _PLATE_RE.fullmatch(v["al-plate"])
    assert m, v["al-plate"]
    return tuple(int(m.group(i)) for i in (1, 2, 3)), float(m.group(4) or m.group(5))
