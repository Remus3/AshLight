"""UTIL-FILTER-CVD: the ashlight.filter snippet's colours are one authored
palette (lootfilter.PALETTE). Every pair of roles stays apart under
protanopia, deuteranopia and tritanopia simulation (Machado, Oliveira and
Fernandes 2009, severity 1.0, applied to linear sRGB), measured as
CIEDE2000 colour difference, and every border colour meets the non-text
contrast floor of docs/design/0001-design-system.md section 5.2 (SC
1.4.11) against the label background the blocks set, composited over the
brightest possible scene. The beam and icon words differ per role and the
icon shapes differ too, so colour is never the only cue."""

import math
import pathlib
import re

from server.al.theorycraft import lootfilter
from filter_grammar import check_grammar
from lootfilter_fixtures import BUILD

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIN_DE2000 = 20.0  # clearly different at a glance, not just "not equal"

# Machado et al. 2009, severity 1.0 (linear RGB in, linear RGB out)
CVD = {
    "protanopia": ((0.152286, 1.052583, -0.204868),
                   (0.114503, 0.786281, 0.099216),
                   (-0.003882, -0.048116, 1.051998)),
    "deuteranopia": ((0.367322, 0.860646, -0.227968),
                     (0.280085, 0.672501, 0.047413),
                     (-0.011820, 0.042940, 0.968881)),
    "tritanopia": ((1.255528, -0.076749, -0.178779),
                   (-0.078411, 0.930809, 0.147602),
                   (0.004733, 0.691367, 0.303900)),
}


def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(rgb):
    r, g, b = (_lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _simulate(rgb, matrix):
    lin = [_lin(x) for x in rgb]
    out = [min(1.0, max(0.0, sum(m * v for m, v in zip(row, lin)))) for row in matrix]
    return tuple(out)  # linear RGB


def _lab_from_linear(lin):
    r, g, b = lin
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def _de2000(lab1, lab2):
    l1, a1, b1 = lab1
    l2, a2, b2 = lab2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    cbar7 = ((c1 + c2) / 2) ** 7
    g = 0.5 * (1 - math.sqrt(cbar7 / (cbar7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dlp, dcp = l2 - l1, c2p - c1p
    if c1p * c2p == 0:
        dhp = 0.0
    else:
        dhp = h2p - h1p
        if dhp > 180:
            dhp -= 360
        elif dhp < -180:
            dhp += 360
    dhp_big = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dhp / 2))
    lbar, cbarp = (l1 + l2) / 2, (c1p + c2p) / 2
    if c1p * c2p == 0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbarp = (h1p + h2p) / 2
    else:
        hbarp = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(hbarp - 30)) + 0.24 * math.cos(math.radians(2 * hbarp))
         + 0.32 * math.cos(math.radians(3 * hbarp + 6))
         - 0.20 * math.cos(math.radians(4 * hbarp - 63)))
    dtheta = 30 * math.exp(-(((hbarp - 275) / 25) ** 2))
    rc = 2 * math.sqrt(cbarp ** 7 / (cbarp ** 7 + 25 ** 7))
    sl = 1 + 0.015 * (lbar - 50) ** 2 / math.sqrt(20 + (lbar - 50) ** 2)
    sc, sh = 1 + 0.045 * cbarp, 1 + 0.015 * cbarp * t
    rt = -math.sin(math.radians(2 * dtheta)) * rc
    return math.sqrt((dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp_big / sh) ** 2
                     + rt * (dcp / sc) * (dhp_big / sh))


def test_de2000_matches_the_published_reference_pairs():
    # Sharma, Wu and Dalal 2005, test data pairs 1, 7 and 17
    assert round(_de2000((50, 2.6772, -79.7751), (50, 0, -82.7485)), 4) == 2.0425
    assert round(_de2000((50, 0, 0), (50, -1, 2)), 4) == 2.3669
    assert round(_de2000((50, 2.5, 0), (73, 25, -18)), 4) == 27.1492


def _floor():
    """The minimum of the doc's 'non-text marks' rows (SC 1.4.11)."""
    doc = (ROOT / "docs" / "design" / "0001-design-system.md").read_text(encoding="utf-8")
    block = doc.split("# non-text marks", 1)[1].split("\n#", 1)[0]
    mins = {float(m) for m in re.findall(r"^\S+ \S+ (\d+(?:\.\d+)?) ", block, re.M)}
    assert mins == {3.0}
    return mins.pop()


def _worst_background():
    # the block's own background at its alpha over a white scene, rounded
    # to 8 bits a channel as the frame buffer does (section 5.2 method)
    *rgb, alpha = lootfilter.LABEL_BACKGROUND
    return tuple(round(c * alpha / 255 + 255 * (1 - alpha / 255)) for c in rgb)


def test_palette_is_one_authored_table_of_three_roles():
    assert set(lootfilter.PALETTE) == {"top", "pick", "build"}
    for role in lootfilter.PALETTE.values():
        assert len(role["border"]) == 3 and all(0 <= c <= 255 for c in role["border"])
    words = [r["effect"] for r in lootfilter.PALETTE.values()]
    shapes = [r["icon"].split()[-1] for r in lootfilter.PALETTE.values()]
    assert len(set(words)) == 3 and len(set(shapes)) == 3  # never colour alone


def test_palette_pairs_stay_apart_under_every_simulation():
    roles = sorted(lootfilter.PALETTE)
    ident = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    for name, matrix in dict(CVD, normal=ident).items():
        labs = {r: _lab_from_linear(_simulate(lootfilter.PALETTE[r]["border"], matrix))
                for r in roles}
        for i, a in enumerate(roles):
            for b in roles[i + 1:]:
                de = _de2000(labs[a], labs[b])
                assert de >= MIN_DE2000, (name, a, b, round(de, 1))


def test_palette_meets_the_design_non_text_contrast_floor():
    floor, bg = _floor(), _worst_background()
    assert lootfilter.LABEL_BACKGROUND[3] >= 200
    for name, role in lootfilter.PALETTE.items():
        ratio = _contrast(role["border"], bg)
        assert ratio >= floor, (name, round(ratio, 2))


def _blocks(text):
    out, cur = [], None
    for line in text.split("\n"):
        if line == "Show":
            cur = []
            out.append(cur)
        elif cur is not None and line.startswith("    "):
            cur.append(line.strip())
        else:
            cur = None
    return out


def test_every_written_block_uses_the_palette():
    prices = {"uniques": [{"base": "Silk Robe", "value": 12.5},
                          {"base": "Mid Ring", "value": 0.2}],
              "stackables": [{"name": "Divine Orb", "value": 1.0},
                             {"name": "Greater Essence of Ruin", "value": 0.35}]}
    text = lootfilter.generate(BUILD, prices=prices)
    check_grammar(text)
    bg = "SetBackgroundColor " + " ".join(str(c) for c in lootfilter.LABEL_BACKGROUND)
    seen = []
    blocks = _blocks(text)
    assert len(blocks) == 5
    for block in blocks:
        border = next(x for x in block if x.startswith("SetBorderColor "))
        rgb = tuple(int(c) for c in border.split()[1:])
        role = next(k for k, v in lootfilter.PALETTE.items() if v["border"] == rgb)
        p = lootfilter.PALETTE[role]
        assert "PlayEffect " + p["effect"] in block and "MinimapIcon " + p["icon"] in block
        assert bg in block
        seen.append(role)
    assert seen == ["top", "top", "pick", "pick", "build"]
    merged = lootfilter.merge(b"Show\n", BUILD, prices=prices).decode("ascii")
    assert [b for b in _blocks(merged) if b] == blocks
