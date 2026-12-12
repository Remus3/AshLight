"""BRAND-ICON: the brand SVG sources, rendered PNGs, ICOs and favicon are
present, sized right, in sync, ASCII, and wired into README and dashboard
(docs/design/0005-brand-mark.md)."""

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import make_icons as mi  # noqa: E402
import srcpaths  # noqa: E402


def test_check_mode_is_clean():
    assert mi.check() == []


def test_svg_sources_are_ascii_and_have_no_font_or_raster():
    for svg in (mi.MARK, mi.SMALL, mi.HERO, mi.SOCIAL, mi.FAVICON_SVG):
        data = svg.read_bytes()
        data.decode("ascii")
        text = data.decode("ascii").lower()
        assert b"\r" not in data
        assert "<text" not in text and "font-family" not in text, svg.name
        assert "<image" not in text and "http://" not in text.replace(
            "http://www.w3.org/", ""), svg.name


def test_png_sizes_and_transparent_corners():
    for n in mi.SIZES:
        data = mi.png_path(n).read_bytes()
        assert mi.png_size(data) == (n, n)
        assert mi.png_corner_alpha(data) <= 8, n
    for theme in ("light", "dark"):
        assert mi.png_size(mi.hero_path(theme).read_bytes()) == mi.HERO_SIZE



def test_social_preview_card():
    # PUB-SOCIAL-CARD: the repository social preview, 1280 x 640, drawn
    # from the hero strokes only; IHDR / IDAT / IEND and nothing else (no
    # text or time metadata), small enough for the 500 KB blob gate
    assert mi.SOCIAL_SIZE == (1280, 640)
    assert mi.social_path() == mi.BRAND / "social-preview.png"
    data = mi.social_path().read_bytes()
    assert mi.png_size(data) == mi.SOCIAL_SIZE
    assert len(data) < 250 * 1024
    kinds, pos = [], 8
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        kinds.append(kind)
        pos += 12 + n
    assert pos == len(data)
    assert set(kinds) == {b"IHDR", b"IDAT", b"IEND"}
    assert kinds[0] == b"IHDR" and kinds[-1] == b"IEND"
    jobs = [j for j in mi.jobs(mi.BRAND) if j["dest"] == mi.social_path()]
    assert len(jobs) == 1
    assert jobs[0]["svg"] == str(mi.SOCIAL)
    assert jobs[0]["size"] == [1280, 640] and jobs[0]["theme"] == "dark"
    svg = mi.SOCIAL.read_text(encoding="ascii")
    assert 'width="1280" height="640" viewBox="0 0 1280 640"' in svg
    hero = mi.HERO.read_text(encoding="ascii")
    for glyph in ("w-ua", "w-ls", "w-lh", "w-lg", "t-two"):
        line = next(x for x in hero.splitlines() if 'id="%s"' % glyph in x)
        assert line.strip() in svg, glyph

def test_ico_holds_every_size_as_png():
    got = mi.ico_entries(mi.ICO.read_bytes())
    assert [s for s, _ in got] == [16, 24, 32, 48, 64, 128, 256]
    for size, data in got:
        assert mi.png_size(data) == (size, size)
    fav = mi.ico_entries(mi.FAVICON.read_bytes())
    assert [s for s, _ in fav] == [16, 32, 48]


def test_ico_roundtrip():
    pngs = [(16, mi.png_path(16).read_bytes()), (256, mi.png_path(256).read_bytes())]
    assert mi.ico_entries(mi.ico_bytes(pngs)) == pngs


def test_write_if_changed_is_idempotent(tmp_path):
    p = tmp_path / "x.bin"
    assert mi.write_if_changed(p, b"a") is True
    assert mi.write_if_changed(p, b"a") is False
    assert mi.write_if_changed(p, b"b") is True


def test_readme_hero_and_disclaimer():
    text = (ROOT / "README.md").read_text(encoding="ascii")
    head = text[:1200]
    assert "assets/brand/readme-hero-dark.png" in head
    assert "assets/brand/readme-hero-light.png" in head
    assert "alt=\"AshLight" in head
    assert "This product isn't affiliated with or endorsed by Grinding Gear Games in any way." in text


def test_dashboard_links_local_favicon():
    html = srcpaths.index_html()
    assert 'rel="icon" href="/web/favicon.svg"' in html
    assert 'href="/favicon.ico"' in html
    assert "http" not in html.split("<title>")[0].replace("http-equiv", "")


def test_header_shows_the_mark_and_a_hidden_name():
    # PLAY-TD-09C-BAR (F-190): AshLight's own small mark from the dashboard's
    # own files (no GGG art), decorative (empty alt, aria-hidden), in a 20 px
    # box. UI-HEADER-TEXT (decision 0082 part 2): the visible name left of
    # the tabs is gone; the h1 keeps "AshLight" only as .sr-only text, and
    # document.title stays "AshLight". DESIGN-UH-1-MARK-NAME (design 0001,
    # reviews.log UH-1): the mark is the only visible identity cue, so the h1
    # carries title="AshLight" as its hover name.
    html = srcpaths.index_html()
    head = html[html.index('<header class="bar">'):html.index("</header>")]
    h1 = head[head.index("<h1"):head.index("</h1>") + len("</h1>")]
    img = ('<img class="brand-mark" src="/web/favicon.svg" alt="" '
           'aria-hidden="true" width="20" height="20">')
    assert h1 == ('<h1 class="brand" title="AshLight">' + img
                  + '<span class="sr-only">AshLight</span></h1>')
    assert "<title>AshLight</title>" in html
    assert head.count("<img") == 1
    css = srcpaths.read("app.css")
    assert ".brand-mark { display: block; flex: 0 0 auto; width: 20px; height: 20px; }" in css
    assert mi.FAVICON_SVG == srcpaths.path("favicon.svg")
