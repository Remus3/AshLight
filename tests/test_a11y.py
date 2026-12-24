"""UX-A11Y: a stdlib accessibility check of the dashboard (web/).

Static, no browser and no npm dependency: html.parser walks web/index.html
and regexes read web/*.js and web/app.css. It holds design 0001 section 11
S1 (headings, landmarks), S2 (labels), S4 (keyboard, focus ring), N6
(polite announcements only) and C1 (every text colour is a measured token
pair), plus the rule that pushed updates are not chatty: nothing that a
timer or a state push rewrites sits in a live region, and the live pills
are written only when their words change. Glance review 0004 U14."""

import re
from html.parser import HTMLParser
from pathlib import Path

import srcpaths

ROOT = Path(__file__).resolve().parents[1]
HTML = srcpaths.index_html()
CSS = srcpaths.read("app.css")
# WEB-PANEL-NAMES: keyed by the path under web/ (posix), so web/pager.js
# and web/panels/pager.js (and the two settingsio.js) are both read; a
# bare-name key let the panel file hide the web/ one.
JS = {p.relative_to(srcpaths.WEB).as_posix(): p.read_text(encoding="ascii")
      for p in srcpaths.web_js()}
DESIGN = (ROOT / "docs" / "design" / "0001-design-system.md").read_text(encoding="ascii")

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "source", "track", "wbr"}
LIVE_ROLES = {"status", "log", "alert", "marquee", "timer"}
# Rewritten by the 1 s tick or on every state push: never inside a live region.
# PLAY-LEGACY-OUT-1: the old tiles and trade list are gone; region G and T
# build their own nodes (web/strip.js, web/feed.js) and are not live regions.
TICKING = ["pace", "acts-rows", "maps-rows", "deaths-list", "events"]


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children, self.text = [], ""

    def ancestors(self):
        n = self.parent
        while n is not None:
            yield n
            n = n.parent

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def all_text(self):
        return self.text + "".join(c.all_text() for c in self.children)


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", [], None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.text += data


def tree():
    t = Tree()
    t.feed(HTML)
    return t.root


def nodes(tag=None):
    return [n for n in tree().walk() if tag is None or n.tag == tag]


def by_id():
    return {n.attrs["id"]: n for n in tree().walk() if "id" in n.attrs}


def is_live(n):
    live = n.attrs.get("aria-live")
    return (live is not None and live != "off") or n.attrs.get("role") in LIVE_ROLES


def test_every_web_script_is_read_once():
    """WEB-PANEL-NAMES: every web/**/*.js is in the table under its own
    key, so no file shares a key with another and none is skipped; the
    shared bare names (pager.js, settingsio.js) are read twice, once per
    folder."""
    on_disk = sorted(p.relative_to(srcpaths.WEB).as_posix()
                     for p in srcpaths.WEB.rglob("*.js"))
    assert on_disk and sorted(JS) == on_disk
    assert len(JS) == len(srcpaths.web_js())
    for name in ("pager.js", "settingsio.js"):
        assert name in JS and "panels/" + name in JS, name
        assert JS[name] != JS["panels/" + name], name


def test_landmarks_once_each_and_main_holds_the_cards():
    body = [n for n in nodes("body")][0]
    top = [c.tag for c in body.children]
    for tag in ("header", "main", "footer"):
        assert top.count(tag) == 1, (tag, top)
    for s in nodes("section"):
        assert any(a.tag == "main" for a in s.ancestors()), s.attrs


def test_headings_start_at_one_and_never_skip_a_level():
    levels = [int(n.tag[1]) for n in nodes() if re.fullmatch(r"h[1-6]", n.tag)]
    assert levels[0] == 1 and levels.count(1) == 1, levels
    for prev, cur in zip(levels, levels[1:]):
        assert cur <= prev + 1, (prev, cur)


def test_the_page_heading_is_a_hidden_name_beside_a_decorative_mark():
    """UI-HEADER-TEXT (decision 0082 part 2): the one h1 sits in the header
    and still names the page "AshLight" for a screen reader, but every word
    of it is inside a .sr-only span (no visible name left of the tabs); the
    mark beside it is decorative (empty alt and aria-hidden)."""
    h1 = nodes("h1")[0]
    assert any(a.tag == "header" for a in h1.ancestors())
    assert h1.all_text().strip() == "AshLight"
    assert h1.text.strip() == ""
    words = [c for c in h1.children if c.all_text().strip()]
    assert [(c.tag, c.attrs.get("class")) for c in words] == [("span", "sr-only")]
    imgs = [c for c in h1.walk() if c.tag == "img"]
    assert len(imgs) == 1
    assert imgs[0].attrs.get("alt") == "" and imgs[0].attrs.get("aria-hidden") == "true"
    assert re.search(r"<title>AshLight</title>", HTML)


SR_CLIP = ("position: absolute", "width: 1px", "height: 1px", "overflow: hidden",
           "clip: rect(0 0 0 0)")
# The style keys that would show a .sr-only span if a header rule set them.
# (?<![\w-]): line-height and min-width are not height and width.
SR_REVEAL = re.compile(r"(?<![\w-])(position|width|height|overflow|clip|clip-path|display|"
                       r"visibility)\s*:")


def test_the_header_sr_only_name_stays_clipped():
    """UH-2 (design review, UI-HEADER-TEXT): the h1's "AshLight" span in the
    header is hidden only by the base .sr-only rule, and the play-fit sweep
    counts .sr-only nodes inside #panel-play only. So the base rule keeps its
    clip pattern and no stylesheet rule aimed at the header, the brand cell
    or the h1 changes a .sr-only span's box or clip."""
    base = re.search(r"(?m)^\.sr-only \{([^}]*)\}", CSS)
    assert base, "base .sr-only rule missing from web/app.css"
    body = " ".join(base.group(1).split())
    for part in SR_CLIP:
        assert part in body, part
    for path in sorted(srcpaths.WEB.rglob("*.css")):
        for one, decl in sr_only_rules(path.read_text(encoding="ascii")):
            if re.search(r"(^|[\s>+~])(header|h1)\b|\.brand\b", one):
                assert not SR_REVEAL.search(decl), (path.name, one)


# A11Y-SR-ONLY-RULES (DESIGN-NITS-OPEN-1 review F1 note): the .sr-only rules
# that set a SR_REVEAL key on purpose, each with the keys it may set and the
# reason. Any other .sr-only rule that sets one of those keys must keep the
# hide: clip-path: inset(50%) and no position, width, display or visibility.
SR_ALLOW = {
    ".region-h.sr-only": ({"height", "overflow", "clip-path"},
                          "Play region heading: a type-token line box clipped by "
                          "inset(50%) so the play-fit guard stays strict "
                          "(PLAY-TD-09C-BAR ruling)"),
    "#settings-h.sr-only": ({"height", "overflow", "clip-path"},
                            "Settings heading: the same inset(50%) line box as "
                            ".region-h.sr-only"),
    ".grid-card .sr-only": ({"height"},
                            "card helper text: pinned top-left with a type-token "
                            "line box inside the card; the base rule's absolute "
                            "1 px width and rect clip still hide it"),
    ".grid-card ul.sr-only li": ({"display"},
                                 "items of a hidden list run inline inside the "
                                 "clipped 1 px list box, so they add no height"),
}
SR_DROP_KEYS = {"position", "width", "display", "visibility"}


def sr_only_rules(css):
    """(selector, declarations) for every single selector holding .sr-only."""
    text = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for sel, decl in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        for one in sel.split(","):
            one = " ".join(one.split())
            if ".sr-only" in one:
                yield one, " ".join(decl.split())


def sr_only_offenders(css):
    """The .sr-only rules (other than the base rule) that set a SR_REVEAL key
    and drop the hide, or step outside their allow-list keys."""
    bad = []
    for one, decl in sr_only_rules(css):
        if one == ".sr-only":
            continue
        keys = {m.group(1) for m in SR_REVEAL.finditer(decl)}
        if not keys:
            continue
        if one in SR_ALLOW:
            if not keys <= SR_ALLOW[one][0]:
                bad.append((one, sorted(keys - SR_ALLOW[one][0])))
            continue
        if "clip-path: inset(50%)" not in decl or keys & SR_DROP_KEYS:
            bad.append((one, sorted(keys)))
    return bad


def test_every_sr_only_rule_keeps_the_hide():
    """A11Y-SR-ONLY-RULES: every web/ CSS rule whose selector holds .sr-only
    and sets a SR_REVEAL key keeps the hide (clip-path: inset(50%), no
    position, width, display or visibility) unless SR_ALLOW names it with a
    reason and the keys it may set; every allow entry is still in use."""
    seen = set()
    for path in sorted(srcpaths.WEB.rglob("*.css")):
        css = path.read_text(encoding="ascii")
        assert sr_only_offenders(css) == [], path.name
        seen |= {one for one, _ in sr_only_rules(css)}
    assert set(SR_ALLOW) <= seen, sorted(set(SR_ALLOW) - seen)
    for sel, (keys, why) in SR_ALLOW.items():
        assert keys and why, sel
        assert not re.search(r"(^|[\s>+~])(header|h1)\b|\.brand\b", sel), sel


def test_a_bare_sr_only_reveal_is_refused():
    """Mutation cases: a new rule that unhides a .sr-only node reds, and an
    allow-listed one that sets a key outside its list reds too."""
    assert sr_only_offenders(".x .sr-only { position: static }") == [
        (".x .sr-only", ["position"])]
    assert sr_only_offenders(".x .sr-only { height: auto; overflow: visible }")
    assert sr_only_offenders(".a .sr-only, .b { visibility: visible }")
    assert sr_only_offenders(".grid-card .sr-only { height: auto; width: auto }") == [
        (".grid-card .sr-only", ["width"])]
    assert sr_only_offenders(".y.sr-only { height: auto; overflow: visible; "
                             "clip-path: inset(50%) }") == []
    assert sr_only_offenders(".x .sr-only { top: 0; line-height: 1; min-width: 0 }") == []


def test_every_labelled_section_points_at_its_own_heading():
    for s in nodes("section"):
        ref = s.attrs.get("aria-labelledby")
        if ref is None:
            assert s.attrs.get("aria-label"), s.attrs
            continue
        inside = {n.attrs.get("id"): n for n in s.walk()}
        assert ref in inside and re.fullmatch(r"h[1-6]", inside[ref].tag), ref


def test_announcements_are_polite_never_assertive():
    for n in nodes():
        if "aria-live" in n.attrs:
            assert n.attrs["aria-live"] == "polite", n.attrs
        assert n.attrs.get("role") not in ("alert", "alertdialog", "marquee"), n.attrs
    for name, src in JS.items():
        assert "assertive" not in src, name
        assert not re.search(r"""role["']?\s*,\s*["']alert""", src), name


def test_ticking_values_are_not_live_regions():
    ids = by_id()
    for i in TICKING:
        n = ids[i]
        assert not is_live(n), i
        assert not any(is_live(a) for a in n.ancestors()), i


def test_live_pills_are_written_only_when_they_change():
    src = JS["app.js"]
    m = re.search(r"function setPill\([^)]*\) \{(.*?)\n  \}", src, re.S)
    assert m, "setPill"
    body = m.group(1)
    assert ".textContent =" not in body, "setPill must go through setText"
    assert re.search(r"function setText\(node, text\) \{\s*if \(node\.textContent !== text\)", src)


# PLAY-LEGACY-OUT-2 (plan 03 section 9, 4.1.3): Play's live regions are the
# verdict (region I), the trade status (region T), the notice (region N) and
# the bar's reading word; the region files build the first three.
PLAY_LIVE_FILES = {"itemcard.js": "verdict", "feed.js": "trade status",
                   "notice.js": "notice"}
REGION_FILES = ("strip.js", "context.js", "setupcard.js", "feed.js", "notice.js",
                "buildline.js", "itemcard.js", "keptchecks.js")


def test_live_regions_are_few_and_named():
    live = [n for n in nodes() if is_live(n)]
    for n in live:
        assert n.attrs.get("id"), n.attrs  # each is written by id, nowhere else
    # tab news, the one bar status word, item check, price, weights, build
    # (2), web data, layout. The cap was 11 (design 0004, U16; AREA-AUDIT
    # P8-2; PLAY-TD-09C-BAR / MERGE-SEAMS F2 dropped the feed pill);
    # PLAY-LEGACY-OUT-2 removed the consent error with the old consent card,
    # so it is 9: a new one replaces one of these, never adds a tenth.
    # PLAY-TD-21A-SETTINGS-RAIL took the live role off the Settings status
    # lines; PLAY-TD-21B-SETTINGS-ABOUT holds the page to at most 6 (plan
    # 03 4.1.3): the markup's 5 (tab news, the bar status word, item check,
    # price, weights status) and the calc row region web/checks.js builds.
    assert len(live) + 1 <= 6, [n.attrs.get("id") for n in live]
    settings = by_id()["panel-settings"]
    assert not [n.attrs for n in settings.walk() if is_live(n)]
    # Play's own markup holds none: its regions build their own
    play = by_id()["panel-play"]
    assert not [n.attrs for n in play.walk() if is_live(n)]


def test_play_has_at_most_four_live_regions():
    """Plan 03 4.1.3: at most 4 live regions on Play: verdict, trade
    status, notice and the bar's reading word (PLAY-LEGACY-OUT-2)."""
    for name in REGION_FILES:
        src = JS[name]
        polite = re.search(r"""setAttribute\("aria-live", "polite"\)""", src)
        assert bool(polite) == (name in PLAY_LIVE_FILES), name
    head = [n for n in tree().walk() if n.tag == "header"][0]
    bar = [n.attrs.get("id") for n in head.walk() if is_live(n)]
    assert "reading" in bar
    assert len(PLAY_LIVE_FILES) + 1 <= 4


def test_bar_has_one_status_word_on_every_tab():
    # PLAY-TD-09C-BAR (MERGE-SEAMS F2, F-151): the bar holds the character
    # slot and ONE status word; #reading is the visible reading indicator of
    # the ToS floor on every tab (in the header, outside every panel), and
    # the feed pill is gone. The word is the worse of the reading and the
    # feed state, written only through ALDash.barStatus.
    every = list(tree().walk())
    head = [n for n in every if n.tag == "header"][0]
    inside = [n for n in every if head in list(n.ancestors())]
    live = [n.attrs.get("id") for n in inside if is_live(n)]
    assert live == ["tab-news", "reading"], live
    reading = [n for n in inside if n.attrs.get("id") == "reading"][0]
    assert reading.attrs.get("aria-live") == "polite"
    assert not any(a.attrs.get("role") == "tabpanel" for a in reading.ancestors())
    assert [n for n in inside if n.attrs.get("id") == "bar-char"]
    assert not [n for n in every if n.attrs.get("id") == "link"]
    # TEST-WEB-PANELS-C2 (adjudicator ruling): the bar status word lives
    # in web/panels/consent.js
    app = JS["panels/consent.js"]
    assert 'showPill("link"' not in app and "D.linkView(" not in app
    assert 'showPill("link"' not in JS["app.js"] and "D.linkView(" not in JS["app.js"]
    assert re.search(r'showPill\("reading", D\.barStatus\(', app)
    assert len(re.findall(r'showPill\("reading"', app)) == 1
    assert 'showPill("reading"' not in JS["app.js"]
    # the news line is a polite region that takes no room in the bar
    assert re.search(r"\.tab-news \{ position: absolute; width: 1px; height: 1px;", CSS)


def test_no_positive_tabindex():
    for n in nodes():
        t = n.attrs.get("tabindex")
        assert t is None or int(t) <= 0, n.attrs
    for name, src in JS.items():
        assert not re.search(r"tabIndex\s*=\s*[1-9]", src), name
        assert not re.search(r"""tabindex["']?\s*,\s*["']?[1-9]""", src), name


def _label_for(n, labels):
    if n.attrs.get("aria-label") or n.attrs.get("aria-labelledby"):
        return True
    if n.attrs.get("id") in labels:
        return True
    return any(a.tag == "label" for a in n.ancestors())


def test_every_control_has_a_name():
    labels = {n.attrs["for"] for n in nodes("label") if "for" in n.attrs}
    for n in nodes():
        if n.tag == "button":
            assert n.all_text().strip() or n.attrs.get("aria-label"), n.attrs
        if n.tag in ("input", "select", "textarea") and n.attrs.get("type") != "hidden":
            assert _label_for(n, labels), n.attrs
        if n.tag == "summary":
            assert n.all_text().strip(), n.attrs


def test_aria_label_only_where_it_is_allowed():
    # ARIA 1.2: aria-label is prohibited on generic and paragraph roles
    # (p, div, span with no role), so screen readers may skip it there.
    for n in nodes():
        if "aria-label" in n.attrs and n.tag in ("p", "div", "span") and "role" not in n.attrs:
            raise AssertionError(f"aria-label on a bare <{n.tag}>: {n.attrs}")
    assert '$("deaths").setAttribute("aria-label"' not in JS["app.js"]


def test_deaths_dash_has_screen_reader_text():
    # PLAY-LEGACY-OUT-1: the old #deaths tile is gone; the strip's Deaths
    # cell (web/strip.js) hides its dash from screen readers and gives them
    # words instead, in a visually hidden span (web/strip.css .st-said).
    assert 'id="deaths"' not in HTML
    strip = JS["strip.js"]
    assert '{ key: "deaths", label: "Deaths", sr: "not counted yet" }' in strip
    assert re.search(r'if \(empty\) \{ setAttr\(c\.shown, "aria-hidden", "true"\); \}', strip)
    assert "c.said.hidden = !empty;" in strip
    css = srcpaths.read("strip.css")
    assert re.search(r"#play-g \.st-said \{[^}]*clip-path: inset\(50%\)", css)
    assert re.search(r"\.sr-only \{[^}]*clip: rect\(0 0 0 0\)", CSS)


def test_every_focusable_kind_has_a_visible_focus_ring():
    """PLAY-TD-22A-A11Y-CSS (TD-22, F-096; plan 03 section 9, 2.4.7 /
    2.4.11): every focusable kind has a 3 px accent ring drawn inside the
    element (outline-offset -3px), so no parent clips it; the only outside
    ring is the filled accent one (button.primary, and the ticked checkbox,
    filled with the accent too)."""
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    rules = [(s.strip(), b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]
    ring = [(s, b) for s, b in rules if re.search(r"outline:\s*3px solid var\(--fk-accent\)", b)]
    assert ring, "no accent focus ring"
    sel = " ".join(s for s, _ in ring)
    for kind in ("button", "a", "summary", "textarea", "input", "select", r"\[tabindex\]"):
        assert re.search(rf"(^|[\s,]){kind}:focus-visible", sel), kind
    for s, b in ring:
        assert re.search(r"outline-offset:\s*-3px", b), s
    outside = [s for s, b in rules if re.search(r"outline-offset:\s*\d", b)]
    assert outside == ["button.primary:focus-visible, .check input:checked:focus-visible"], outside
    # no other outline colour or width anywhere, and never a removed ring
    for s, b in rules:
        for val in re.findall(r"(?<![-\w])outline\s*:\s*([^;]+);", b):
            assert val.strip() == "3px solid var(--fk-accent)", (s, val)
    assert "outline: none" not in CSS and "outline:none" not in CSS


def test_focused_hidden_region_heading_rings_its_region():
    """BSC-6: focus moves to a visually hidden Play region heading
    (tabindex -1, web/buildline.js keepPlace) when the switch it replaced
    hides; the heading's own ring is clipped, so the region it names draws
    the accent ring, on :focus because only script reaches it."""
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    m = re.search(r"\.region:has\(> \.region-h:focus\) \{([^}]*)\}", css)
    assert m, "no ring for a focused region heading"
    assert re.search(r"outline:\s*3px solid var\(--fk-accent\)", m.group(1))
    assert re.search(r"outline-offset:\s*-3px", m.group(1))
    assert 'id="play-b-h" class="region-h sr-only"' in HTML


def test_disabled_link_button_has_a_non_colour_cue():
    """A11Y-1 (wave 28 design finding; design 0001 C1, colour never the
    only signal): a disabled link-style button keeps no edge, so muted text
    alone would say it; its underline turns dashed (the same cue as the
    dashed edge of every other disabled button), never faded."""
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    rules = [(s.strip(), b) for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]
    link = [b for s, b in rules if s == "button.link"]
    assert link and re.search(r"text-decoration:\s*underline", link[0]), link
    off = [b for s, b in rules
           if s == 'button.link:disabled, button.link[aria-disabled="true"]']
    assert off, "no disabled link-button rule"
    assert re.search(r"text-decoration-style:\s*dashed", off[0]), off
    assert not re.search(r"opacity\s*:", off[0]), off
    # no other rule takes the underline off a link button
    for s, b in rules:
        if ".link" in s:
            assert not re.search(r"text-decoration(-line)?:\s*none", b), s


def test_text_colours_are_measured_token_pairs():
    """C1: every colour the dashboard paints text in is a kit token whose
    pairs are recomputed by tests/test_design_contrast.py (section 5.2)."""
    block = re.search(r"```al-contrast\n(.*?)```", DESIGN, re.S).group(1)
    measured = set()
    for line in block.splitlines():
        if line.strip() and not line.startswith("#"):
            fg = line.split()[0]
            if fg.startswith(("light.", "dark.")):
                measured.add(fg.split(".", 1)[1])
    used = set(re.findall(r"(?<![-\w])color:\s*var\(--fk-([a-z0-9-]+)\)", CSS))
    assert used, "no text colours found"
    assert used <= measured, used - measured
    # no literal colour on text outside the token blocks (C3)
    assert not re.search(r"(?<![-\w])color:\s*(#|rgb)", CSS)


# -- PLAY-TD-09B-SKELETON (F-025, F-096, F-086; plan 03 sections 3.2, 3.8, 3.9)

REGIONS = "gctnbiu"
# PLAY-LEGACY-OUT-1 removed the g-tiles, t-trades and b-alert groups;
# PLAY-LEGACY-OUT-2 the rest: the consent, language, tip and Zone tip cards
# are gone, the Last session card and the zone guide moved to Run and
# history, the full item check to Items and prices (merged into Build and
# items by PLAY-TD-19B-FOUR-TABS).
GONE = ("consent", "consent-yes", "consent-path", "consent-error", "langbox",
        "lang-dismiss", "hintbox", "hint-text", "zone-note-box", "zone-note",
        "campaign-hints")
MOVED = {"summarybox": "panel-run", "zone-guide": "panel-run", "evalbox": "panel-build"}


def test_play_is_seven_regions_with_no_tab_stop_and_no_columns():
    ids = by_id()
    play = ids["panel-play"]
    assert "tabindex" not in play.attrs, play.attrs  # F-096: no panel tab stop
    assert not any(c in n.attrs.get("class", "").split() for n in nodes()
                   for c in ("play-main", "play-side"))
    regions = [c for c in play.children if c.tag == "section"]
    assert [c.attrs.get("id") for c in play.children] == ["play-" + r for r in REGIONS]
    for r, sec in zip(REGIONS, regions):
        assert sec.attrs.get("data-region") == r and "tabindex" not in sec.attrs, sec.attrs
        kids = sec.children
        assert kids[0].tag == "h2" and kids[0].attrs["id"] == sec.attrs["aria-labelledby"]
        assert kids[0].all_text().strip(), r
        # a screen reader never hears the region heading twice (review TD9B-2)
        inner = {n.all_text().strip() for k in kids[1:] for n in k.walk() if n.tag == "h2"}
        assert kids[0].all_text().strip() not in inner, r
        assert kids[1].attrs.get("class") == "slot" and not kids[1].children, r
        assert len(kids) == 2, (r, [k.attrs for k in kids[2:]])  # no legacy group
    assert not [n.attrs for n in nodes() if "data-legacy" in n.attrs]
    ids = by_id()
    for gone in GONE:
        assert gone not in ids, gone
    for card, panel in MOVED.items():
        assert ids[panel] in list(ids[card].ancestors()), (card, panel)
    # the zone guide sits in the Act times card
    assert ids["actsbox"] in list(ids["zone-guide"].ancestors())


def _media_blocks(css):
    out = []
    for m in re.finditer(r"@media \(min-width: ([\d.]+)em\) and \(min-height: ([\d.]+)em\) \{",
                         css):
        depth, k = 0, m.end() - 1
        for n in range(k, len(css)):
            depth += {"{": 1, "}": -1}.get(css[n], 0)
            if depth == 0:
                out.append((float(m.group(1)), float(m.group(2)), css[k + 1:n]))
                break
    return out


def test_cockpit_classes_follow_the_token_block_queries():
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    i = css.index(".panel-play {")
    tokens = [(w, h, re.search(r"--al-size-class:\s*(\w+)", b).group(1))
              for w, h, b in _media_blocks(css[:i]) if "--al-size-class" in b]
    assert len(tokens) == 8, tokens
    classes = []
    for w, h, b in _media_blocks(css[i:]):
        nine = re.search(r"--track-9:\s*([\d.]+)rem", b)
        if nine and "grid-template-areas" not in b:
            classes.append((w, h, {"3.25": "compact", "6": "full"}[nine.group(1)]))
    assert classes == tokens, classes
    # the cockpit starts at the lowest compact threshold; under it is flow
    assert tokens[0][:2] == (64.0, 43.75)
    assert re.search(r"@media \(min-width: 64em\) and \(min-height: 43\.75em\) \{\s*"
                     r"main \{ max-width: 100rem;", css)


def test_the_short_window_query_and_the_play_shell_are_gone():
    """F-086: the 820px query and the Play half of the 900 x 560 shell go;
    the shell stays for the other tabs, and Play is never a scroll box."""
    assert "max-height: 820px" not in CSS
    assert ".play-main" not in CSS and ".play-side" not in CSS
    shell = CSS[CSS.index("@media (min-width: 900px) and (min-height: 560px)"):]
    shell = shell[:shell.index("\n}\n")]
    for sel in (".stat", ".stats", ".panel-play", ".trade", "#panel-play {"):
        assert sel not in shell.replace("#panel-play:not", ""), sel
    assert re.search(r"html \{ font-size: calc\(100% \* var\(--al-s\)\); \}", CSS)


# -- OVL-PARTS-WEB (F-118, TD-17): the 'Overlay shows' group

PART_LABELS = {"part-zone": "Zone name", "part-timer": "Zone timer", "part-level": "Level",
               "part-deaths": "Deaths", "part-status": "Status word",
               "part-trade": "Trade card", "part-item": "Item check card",
               "part-moment": "Zone, act and level-up cards", "part-hint": "Key hint",
               "parts-quiet-town": "Hide the zone line in town and hideout",
               "parts-zone-guide": "Zone guide on the overlay",
               "parts-card-time": "Keep a card for"}  # OVL-TD18-CARD-TIME


def test_overlay_parts_is_one_named_group_with_a_label_on_every_control():
    """Every switch, the town switch and the zone guide choice has its own
    label (S2); the group is one role=group named by its own h4, inside
    Settings, Overlay; the presets and the sample button carry their words."""
    ids = by_id()
    group = ids["overlay-parts"]
    assert ids["set-overlay"] in list(group.ancestors())
    assert group.attrs.get("role") == "group"
    assert group.attrs.get("aria-labelledby") == "parts-title"
    title = ids["parts-title"]
    assert title.tag == "h4" and group in list(title.ancestors())
    assert title.all_text().strip() == "Overlay shows"
    # one group: no nested group inside it
    assert [n for n in group.walk() if n.attrs.get("role") == "group"] == [group]
    labels = {n.attrs["for"]: n.all_text().strip() for n in group.walk()
              if n.tag == "label" and "for" in n.attrs}
    assert labels == PART_LABELS, labels
    for cid in PART_LABELS:
        assert group in list(ids[cid].ancestors()), cid
    assert ids["parts-zone-guide"].tag == "select"
    assert [o.attrs["value"] for o in ids["parts-zone-guide"].walk() if o.tag == "option"] == [
        "entry", "always", "never"]
    words = {b.attrs["id"]: b.all_text().strip() for b in group.walk() if b.tag == "button"}
    assert words == {"parts-full": "Full", "parts-cards": "Cards only",
                     "parts-sample": "Show a sample card for 10 s"}, words
    for bid in ("parts-full", "parts-cards"):
        assert ids[bid].attrs.get("aria-describedby") == "parts-preset-note"
    assert ids["parts-sample"].attrs.get("aria-describedby") == "parts-status"


def test_overlay_parts_adds_no_live_region_beyond_its_status_line():
    """The group's answers go to #parts-status, a plain line inside the
    group; nothing in the group is a live region (the page keeps at most
    6) and web/overlayparts.js makes none."""
    ids = by_id()
    group = ids["overlay-parts"]
    assert not [n.attrs for n in group.walk() if is_live(n)]
    status = ids["parts-status"]
    assert status.tag == "p" and group in list(status.ancestors())
    assert not is_live(status) and not any(is_live(a) for a in status.ancestors())
    src = JS["overlayparts.js"]
    assert "aria-live" not in src and not re.search(r"""role["']?\s*,""", src)


def test_a_refused_log_path_moves_focus_to_the_marked_field():
    """LP-A (design review SEC-LOG-PATH-FIELD): the answer line is not a
    live region, so a refused Client.txt path moves focus to the field,
    which carries aria-invalid and points at the answer (aria-describedby):
    the screen reader reads both with no extra click."""
    src = JS["logpath.js"]
    arm = src[src.index("said.textContent = errorText(e);"):]
    arm = arm[:arm.index("});")]
    assert re.search(r"invalid\(box, bad\);", arm)
    assert re.search(r"if \(bad && typeof box\.focus === \"function\" && stillHere\(doc, box\)\)"
                     r" \{ box\.focus\(\); \}", arm)
    assert arm.index("invalid(box, bad)") < arm.index("box.focus()")
    field = re.search(r"<input id=\"logpath-in\"[^>]*>", HTML, re.S).group(0)
    # the answer is read first, then the static note
    assert 'aria-describedby="logpath-said logpath-note"' in field


def test_reading_word_hint_reads_in_place_order():
    """NDE-2: the hint the reading word and the Web data button point at
    names the place in reading order, the tab first and then its section
    (Settings, then Reading and web data), as the rail shows it."""
    hint = by_id()["reading-to"]
    assert hint.tag == "span" and "hidden" in hint.attrs
    assert hint.all_text().strip() == "Opens Settings at Reading and web data."


def _arms(src, words):
    """The source lines that write a failure's words: each must sit in a
    block that also says them on the polite line."""
    return [m.start() for m in re.finditer(re.escape(words), src)]


def test_failed_saves_are_said_on_the_header_polite_line():
    """SAVE-FAIL-SAY (design findings UN-1, AS-1, WD-3; design 0001 N6: a
    failed save also goes to the header's polite line): a failed update OK
    ack, click-only save, autostart switch save and weights save or reset
    keep their visible line and are said through ALTabs.say on #tab-news,
    the page's one shared polite region; no file adds a region of its
    own."""
    # web/updates.js: one helper, used by the ack's two failure arms and
    # the click-only switch's failure arm
    up = JS["updates.js"]
    assert re.search(r"function say\(doc, text, opts\) \{\s*var t = tabs\(opts\);\s*"
                     r"if \(t && typeof t\.say === \"function\"\) \{ t\.say\(doc, text\); \}", up)
    wire = up[up.index("function wireControls("):]
    assert len(re.findall(r"said\.textContent = T\.notSaved;\s*say\(doc, T\.notSaved, net\);",
                          wire)) == 3
    assert "said.textContent = T.notSaved;" not in re.sub(
        r"said\.textContent = T\.notSaved;\s*say\(doc, T\.notSaved, net\);", "", wire)
    # web/autostart.js: every "Not saved" goes through notSaved(), which says it
    au = JS["autostart.js"]
    assert re.search(r"function notSaved\(doc\) \{\s*doc\.getElementById\(\"autostart-said\"\)"
                     r"\.textContent = T\.notSaved;\s*say\(doc, T\.notSaved\);", au)
    assert re.search(r"function say\(doc, text\) \{\s*var t = tabs\(\);\s*"
                     r"if \(t && typeof t\.say === \"function\"\) \{ t\.say\(doc, text\); \}", au)
    assert au.count("T.notSaved") == 2  # the helper's two uses only
    assert len(re.findall(r"\bnotSaved\(doc\);", au)) == 2
    assert 'require("./tabs.js")' in au and "root.ALTabs" in au
    # web/panels/weights.js: the failure lines of save, row reset and reset.
    # #weights-status is itself a polite region (index.html), so the header
    # line says the words only while that line is not shown (review W1):
    # never twice while the card is open
    we = JS["panels/weights.js"]
    assert is_live(by_id()["weights-status"])
    assert re.search(r"function failed\(text\) \{\s*var line = \$\(\"weights-status\"\);\s*"
                     r"if \(line\) \{ line\.textContent = text; \}\s*"
                     r"if \(statusShown\(line\)\) \{ return; \}\s*"
                     r"var t = window\.ALTabs;\s*"
                     r"if \(t && typeof t\.say === \"function\"\) \{ t\.say\(document, text\); \}", we)
    shown = re.search(r"function statusShown\(node\) \{(.*?)\n  \}", we, re.S)
    assert shown, "statusShown"
    body = shown.group(1)
    assert "node.offsetParent === null" in body
    assert 'data-collapsed=\\"true\\"' in body and "[hidden]" in body
    assert we.count("t.say(") == 1  # failed() is the one place weights.js says
    for words, n in (("Not reset. Try again.", 2),
                     ("Not saved. Check that each value is a number, then try again.", 1)):
        assert len(re.findall(r"failed\(\"" + re.escape(words) + r"\"\);", we)) == n, words
        assert len(_arms(we, words)) == n, words
    # the words fit N6's 12-word cap, and none of the three files makes a
    # live region of its own
    for words in ("Not saved. Try again.", "Not reset. Try again.",
                  "Not saved. Check that each value is a number, then try again."):
        assert len(words.split()) <= 12, words
    for name in ("updates.js", "autostart.js", "panels/weights.js"):
        assert "aria-live" not in JS[name] and not re.search(r"""role["']?\s*,""", JS[name]), name


def test_failed_character_pin_is_said_on_the_header_polite_line():
    """CP-2 (RUN-CHARACTER-PIN design finding S3; design 0001 N6, as
    SAVE-FAIL-SAY): a failed pin save keeps its muted #char-pin-said line
    and is said through ALTabs.say on #tab-news, the page's one shared
    polite region; web/chars.js adds no region of its own."""
    ch = JS["chars.js"]
    assert is_live(by_id()["tab-news"])
    assert re.search(r"function say\(doc, text\) \{\s*var t = tabsLib\(\);\s*"
                     r"if \(t && typeof t\.say === \"function\"\) \{ t\.say\(doc, text\); \}", ch)
    assert 'require("./tabs.js")' in ch and "root.ALTabs" in ch
    # the failure arm writes the muted line and says the same words
    assert len(re.findall(r"if \(said\) \{ said\.textContent = PIN_FAILED; \}\s*"
                          r"say\(doc, PIN_FAILED\);", ch)) == 1
    assert ch.count("PIN_FAILED;") == 1 and ch.count("say(doc, PIN_FAILED)") == 1
    words = re.search(r'var PIN_FAILED = "([^"]+)";', ch).group(1)
    assert len(words.split()) <= 12, words
    assert "aria-live" not in ch and not re.search(r"""role["']?\s*,""", ch)
