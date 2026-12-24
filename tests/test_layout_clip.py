"""LAYOUT-CLIP-FIX: text the player needs is never cut off by its own layout.

One headless Chrome on one demo state paints the longest texts the core
composes (its character caps, tests/play_states.py) and measures, at the four
window sizes of the row and the cockpit sizes of tests/test_play_fit.py:

- region I: the item name has a row of its own and is whole beside the
  longest keep-or-vendor verdict (it had 0 px at 1024 px);
- region N: a notice shows its sentence, whole, in every size class, and
  its button covers none of it;
- Settings: no section page runs past its pane, so the lower pager is
  never cut off (it was at 1024x700 and 1280x875).

The guide half needs no browser: no layout tip sends the player away from
a zone another entry's goal needs. Skips without Chrome (or Edge) or node.
Never touches the game, the live Client.txt or port 8960.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tests", ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import play_states as ps  # noqa: E402
import test_play_fit as pf  # noqa: E402
from server.al import verdicts  # noqa: E402

GUIDE = ROOT / "server" / "al" / "data" / "zone_guide.json"
SIZES = tuple(dict.fromkeys(((1024, 700), (1280, 875), (1500, 950), (1920, 1080)) + pf.COCKPIT))

VERDICT = "Vendor - 0 of 5 met, Lv 21"  # the 26 character head cap (CARD_LINE)
NAME = "Seething Greater Life Flask of the Distiller"  # a magic item's full name
ITEM = {"kind": "verdict", "state": "idle", "glyph": "[-]", "word": VERDICT, "name": NAME,
        "sentence": list(ps.LONG_ROWS["item_sentence"]), "full": "Full sentence.",
        "compare": {"label": ps.text_at(36, start=2, stop=False),
                    "rows": [{"text": ps.text_at(28, start=i, stop=False), "value": "+123.4"}
                             for i in range(5)]},
        "price": {"value": "About 123 exalted", "source": "poe.ninja, 14 min ago"},
        "links": [{"label": "Trade search", "url": "https://example.invalid/a"},
                  {"label": "Upgrade search", "url": "https://example.invalid/b"}],
        "can_wear": True}


def _notice(kind, word, title, action, rows=None):
    return {"kind": kind, "state": "needs-operator", "glyph": "[?]", "word": word,
            "title": title, "action": action,
            "rows": rows or [ps.LONG_ROWS["notice_row"], ps.text_at(ps.CAP_NOTICE_ROW, start=6)]}


NOTICES = {
    "caps": [_notice(1, "Language", ps.text_at(ps.CAP_NOTICE_TITLE, start=8, stop=False),
                     "Open Checks"), _notice(4, "Setup", "2 steps left", "Settings")],
    "setup": [_notice(4, "Setup", "3 steps left", "Settings",
                      ["Still to set: your build, prices and the overlay.",
                       "All optional; Settings has the controls."])],
    "tip": [_notice(6, "Tip", "Campaign deaths", "")],
}
# 20 check rows, some with the long calc sentence, one with a fix line
CHECKS = [{"id": f"c{i}", "label": f"Check number {i}", "status": "off" if i % 3 else "note",
           "detail": ps.text_at(127 if i % 4 == 0 else 60, start=i),
           "fix": ps.text_at(90, start=i) if i == 5 else None} for i in range(20)]

# the tallest 'Tried in game' card: every check refused with the longest
# note the store takes
VERDICTS = {"max_note": verdicts.MAX_NOTE, "reask": [],
            "checks": [{"id": cid, "label": label, "verdict":
                        {"result": "refused", "at": 1798000000,
                         "note": ("wrong text shown " * 20)[:verdicts.MAX_NOTE].strip()}}
                       for cid, label in verdicts.CHECKS]}

PROBE = r"""async (a) => {
  const $ = (id) => document.getElementById(id);
  const shown = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
  const frames = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const cut = (e) => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1;
  const line = (e) => ({ text: e.textContent, cut: cut(e), w: Math.round(e.clientWidth) });
  const slack = (id) => {
    const n = $(id), cs = getComputedStyle(n), b = n.getBoundingClientRect();
    let low = 0;
    for (const e of n.querySelectorAll("*")) {
      if (shown(e) && cs.clipPath === "none" && getComputedStyle(e).clipPath === "none") {
        low = Math.max(low, e.getBoundingClientRect().bottom);
      }
    }
    return Math.floor(b.bottom - parseFloat(cs.paddingBottom) - 1) - Math.ceil(low);
  };
  const out = { notices: {}, settings: [], s: parseFloat(getComputedStyle(document.documentElement).fontSize) / 16 };
  ALTabs.show(document, "play", false);
  await frames();
  // paint and measure in one task: a live state push cannot come between
  ALItemCard.paint(document, { play: { item: a.item } });
  $("ic-details").hidden = false;
  $("ic-wear").hidden = false;
  out.name = line($("ic-name"));
  out.word = line($("ic-word"));
  out.item = [...document.querySelectorAll("#play-i .ic-sent, #play-i .ic-cmp-text, #ic-label, #ic-pval")].map(line);
  out.itemSlack = slack("play-i");
  for (const [k, list] of Object.entries(a.notices)) {
    ALNotice.paint(document, { play: { notices: list } });
    const act = document.querySelector("#play-n .notice-act");
    const title = document.querySelector("#play-n .notice-title");
    const rows = [...document.querySelectorAll("#play-n .notice-row")];
    const over = (r) => {
      if (!act) { return false; }
      const p = r.getBoundingClientRect(), q = act.getBoundingClientRect();
      return p.right > q.left && p.left < q.right && p.bottom > q.top && p.top < q.bottom;
    };
    out.notices[k] = { rows: rows.filter(shown).map((r) => ({ ...line(r), covered: over(r) })),
      title: title ? line(title) : { text: "", cut: true }, slack: slack("play-n") };
  }
  ALTabs.show(document, "settings", false);
  const card = $("verdicts");
  while (card.children.length > 1) { card.lastElementChild.remove(); }
  await ALVerdicts.wire(document, () => Promise.resolve(a.verdicts));
  const pane = $("panel-settings");
  for (const [button] of ALRail.RAIL) {
    $(button).click();
    if (button === "rail-checks") { ALChecks.paint(document, { diag: { summary: "All checks pass.", failed: 0, checks: a.checks } }); }
    await frames();
    const look = (what) => {
      const bars = [...pane.querySelectorAll(".al-pager")].filter(shown);
      const edge = pane.getBoundingClientRect().bottom;
      out.settings.push({ button, what, over: pane.scrollHeight - pane.clientHeight,
        past: Math.round(Math.max(0, ...bars.map((b) => b.getBoundingClientRect().bottom - edge))) });
    };
    look("first");
    const ends = (b) => !b || !shown(b) || b.getAttribute("aria-disabled") === "true";
    if (button === "rail-checks") {
      // the last size left both pagers on their last page
      for (const back of [document.querySelector("#checks .rail-pager button"), $("checks-prev")]) {
        for (let i = 0; i < 20 && !ends(back); i++) { back.click(); await frames(); }
      }
      look("start");
      const seen = new Set();
      const rows = () => [...$("checks-list").children].forEach((li, i) => { if (!li.hidden) { seen.add(i); } });
      rows();
      for (let i = 0; i < 20 && !ends($("checks-next")); i++) {
        $("checks-next").click();
        await frames();
        rows();
        look("rows " + $("checks-count").textContent);
      }
      out.rowsSeen = seen.size;
    }
    for (let i = 0; i < 20; i++) {
      const next = [...pane.querySelectorAll(".rail-pager button")].filter(shown)[1];
      if (ends(next)) { break; }
      next.click();
      await frames();
      look("page " + (i + 2));
    }
  }
  ALTabs.show(document, "play", false);
  return out;
}"""


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    browser, node = pf.find_browser(), shutil.which("node")
    if not browser or not node:
        pytest.skip("headless Chrome / Edge or node not found")
    root = tmp_path_factory.mktemp("layout_clip")
    drv = pf.Driver(node, browser, root / "chrome")
    try:
        with ps.open_state("long", root / "long") as st:
            r = drv.call({"cmd": "probe", "url": st.url, "sizes": [list(x) for x in SIZES],
                          "fn": PROBE, "arg": {"item": ITEM, "notices": NOTICES, "checks": CHECKS,
                                  "verdicts": VERDICTS}})
    finally:
        drv.close()
    assert r["live"] and not r["missing"], r["missing"]
    assert set(r["sizes"]) == {pf.size_key(w, h) for w, h in SIZES}
    return r["sizes"]


@pytest.mark.server
@pytest.mark.xdist_group("play-fit")
def test_the_item_name_is_whole_beside_the_longest_verdict(probe):
    for key, m in probe.items():
        assert m["name"]["text"] == NAME and not m["name"]["cut"], (key, m["name"])
        assert m["word"]["text"] == "[-] " + VERDICT and not m["word"]["cut"], (key, m["word"])
        assert not [x for x in m["item"] if x["cut"]], (key, m["item"])
        cls, _s = pf.size_class(*pf.parse_key(key))
        assert m["itemSlack"] >= pf.I_SLACK_MIN[cls], (key, m["itemSlack"])


@pytest.mark.server
@pytest.mark.xdist_group("play-fit")
def test_a_notice_shows_its_whole_sentence_at_every_size(probe):
    for key, m in probe.items():
        assert set(m["notices"]) == set(NOTICES)
        for kind, n in m["notices"].items():
            assert [r["text"] for r in n["rows"]] == NOTICES[kind][0]["rows"], (key, kind, n)
            assert not [r for r in n["rows"] if r["cut"] or r["covered"]], (key, kind, n)
            assert not n["title"]["cut"], (key, kind, n["title"])
            assert n["slack"] >= pf.SLACK_MIN.get(m["s"], 3), (key, kind, n["slack"])


@pytest.mark.server
@pytest.mark.xdist_group("play-fit")
def test_no_settings_page_runs_past_its_pane(probe):
    for key, m in probe.items():
        assert m["rowsSeen"] == len(CHECKS), (key, m["rowsSeen"])  # paging loses no row
        assert {x["button"] for x in m["settings"]} >= {"rail-checks", "rail-about"}
        bad = [x for x in m["settings"] if x["over"] > 1 or x["past"] > 1]
        assert not bad, (key, bad)


# -- the guide ------------------------------------------------------------------

def _zones():
    acts = json.loads(GUIDE.read_text(encoding="ascii"))["acts"]
    return {(a, z): e for a, act in acts.items() for z, e in act["zones"].items()}


def test_no_layout_tip_says_to_skip_a_zone_on_the_main_path():
    """The Red Vale said "skip it if you are rushing" while the Grelwood's
    goal needs its runes. Only a zone marked "main": false is optional."""
    zones = _zones()
    named = {z for (act, z) in zones for (a2, other), e in zones.items()
             if a2 == act and other != z and z.removeprefix("The ") in (e.get("objective") or "")
             and zones[(act, z)].get("main") is not False}
    assert "The Red Vale" in named
    for (act, z), e in zones.items():
        if e.get("main") is False:
            continue
        text = e.get("layout") or ""
        assert not re.search(r"\bskip\b|\brushing\b|\boptional (side )?zone\b", text, re.I), (act, z, text)


def test_layout_tips_name_the_way_their_own_goal_names():
    zones = _zones()
    assert "vault" not in zones[("G3", "The Drowned City")]["layout"]
    assert "waterways" not in zones[("G3", "Infested Barrens")]["layout"]
    assert "seals" in zones[("G2", "Valley of the Titans")]["layout"]
    assert "Grelwood" in zones[("G1", "The Red Vale")]["layout"]
