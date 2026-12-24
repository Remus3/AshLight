"""PLAY-ROT-VIEW (decision 0100 item 7, decision 0092 item 8): the
Rotation holder of Play region I, web/panels/rotation.js and
web/panels/rotation.css.

Three parts:
- decide() under node: the holder takes region I by itself on a zone
  entry into a map or a guided boss zone, never on the first paint, a
  town, a hideout or a plain zone; a fresh item check holds the swap until
  the first push after HOLD_S; a new item check, a later Next up move or a
  view that stops being a map or boss view gives the region back;
- the static rules: text through textContent only, no timer, no request,
  no storage, no clipboard, no motion, colours only from the tokens, at
  most 3 rows (server/al/text/rotation.ROWS_MAX), the hold equal to Next
  up's;
- the fit: the assembled page (every stylesheet, every panel script but
  the core's) in one srcdoc iframe per cockpit and flow size of
  tests/test_play_fit.py, region I showing the holder with the worst rows
  (3 rows of 52 wide characters and the waystone note) after a real push
  sequence (first paint, then a map entry), read back by the browser's
  own --dump-dom run: the region keeps its slack (I_SLACK_MIN), clips
  nothing, the page does not scroll, the item card and Next up are not
  drawn under it, the heading reads "Rotation", the region's words stay
  within the G5 cap and no target is under 24 px.
"""

import html as htmllib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tools", ROOT / "tests", ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import htmlscan  # noqa: E402
import srcpaths  # noqa: E402
from browser_util import find_browser  # noqa: E402
from ci_timing import ci_scale  # noqa: E402
from server.al.text import rotation as words  # noqa: E402

VIEW = ROOT / "web" / "panels" / "rotation.js"
CSS = ROOT / "web" / "panels" / "rotation.css"
PROG = ROOT / "web" / "panels" / "progression.js"

COCKPIT = ((1280, 760), (1920, 950), (1264, 821), (1024, 700), (1920, 875))
FLOW = ((1366, 650), (320, 640))
SIZES = COCKPIT + FLOW
I_SLACK_MIN = {"full": 16, "compact": 6}
WORD_CAP_I = 60
OUT = "al-rotation-out"


def _node():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    return node


def run(script, data=None):
    r = subprocess.run([_node(), "-e", script], input=json.dumps(data), capture_output=True,
                       text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def view(kind="map", rows=None, show=True, note=None):
    return {"key": kind + "||", "kind": kind, "show": show, "state": "final",
            "rows": rows if rows is not None else ["Pack skills: Spark", "Boss skill: Spark"],
            "boss": "Boss" if kind in ("map", "boss") else None, "waystone": bool(note),
            "note": note}


# One sequence of pushes through decide(), carrying the state as step()
# does; each push is [snapshot, Next up's mode]; prints the "on" flags.
DECIDE_JS = r"""
const R = require("./web/panels/rotation.js");
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const seq = JSON.parse(data);
  let st = { on: false, armed: false, pending: false, lastEval: null, evalAt: null,
             lastEntry: null, pgMode: null };
  const out = [];
  seq.forEach(([snap, pg]) => {
    const d = R.decide(st, snap, pg);
    const ev = snap.eval && snap.eval.id !== undefined ? String(snap.eval.id) : "";
    if (ev && ev !== st.lastEval) { st.evalAt = snap.now; }
    st.lastEval = ev;
    if (typeof snap.zone_entered_at === "number") { st.lastEntry = snap.zone_entered_at; }
    st.on = d.on; st.armed = d.armed; st.pending = d.pending; st.pgMode = pg;
    out.push(d.on);
  });
  process.stdout.write(JSON.stringify(out));
});
"""


def snap(entry, rot=None, ev=None, now=1000, **kw):
    s = {"zone_entered_at": entry, "rotation": rot, "now": now}
    if ev is not None:
        s["eval"] = {"id": ev}
    s.update(kw)
    return s


def flags(seq):
    return run(DECIDE_JS, seq)


def test_a_map_entry_takes_the_region_but_the_first_paint_does_not():
    assert flags([[snap(10, view("map")), "item"]]) == [False]
    assert flags([[snap(10, view("zone")), "item"],
                  [snap(20, view("map")), "item"]]) == [False, True]
    # a guided boss zone takes it too
    assert flags([[snap(10, view("zone")), "item"],
                  [snap(20, view("boss")), "item"]]) == [False, True]


def test_town_hideout_and_plain_zones_never_take_it():
    assert flags([[snap(10, view("map")), "item"],
                  [snap(20, view("town", rows=[], show=False)), "item"]]) == [False, False]
    assert flags([[snap(10, view("town", rows=[], show=False)), "item"],
                  [snap(20, view("zone")), "item"]]) == [False, False]
    # the plug's view can lag one push behind the zone entry: a map view
    # still published while the snapshot says hideout does not take it
    assert flags([[snap(10, view("zone")), "item"],
                  [snap(20, view("map"), in_hideout=True), "item"]]) == [False, False]
    # nothing to show (no build) never takes it
    assert flags([[snap(10, view("zone")), "item"],
                  [snap(20, view("map", rows=[], show=False)), "item"]]) == [False, False]


def test_a_lagging_view_takes_the_region_on_the_next_push():
    assert flags([[snap(10, view("zone")), "item"],
                  [snap(20, view("zone")), "item"],
                  [snap(20, view("map")), "item"]]) == [False, False, True]


def test_a_fresh_item_check_holds_the_swap_until_a_push_after_the_hold():
    seq = [[snap(10, view("zone"), ev=1, now=1000), "item"],
           [snap(20, view("map"), ev=1, now=1005), "item"],
           [snap(20, view("map"), ev=1, now=1019), "item"],
           [snap(20, view("map"), ev=1, now=1021), "item"]]
    assert flags(seq) == [False, False, False, True]


def test_a_new_item_check_gives_the_region_back():
    seq = [[snap(10, view("zone"), ev=1, now=1000), "item"],
           [snap(20, view("map"), ev=1, now=1100), "item"],
           [snap(20, view("map"), ev=2, now=1110), "item"],
           [snap(20, view("map"), ev=2, now=1200), "item"]]
    # the region stays with the item card until the next zone entry
    assert flags(seq) == [False, True, False, False]
    assert flags(seq + [[snap(30, view("map"), ev=2, now=1300), "item"]])[-1] is True


def test_a_later_next_up_move_or_leaving_the_map_gives_it_back():
    base = [[snap(10, view("zone")), "item"], [snap(20, view("map")), "item"]]
    assert flags(base + [[snap(20, view("map")), "progress"]]) == [False, True, False]
    assert flags(base + [[snap(30, view("town", rows=[], show=False)), "item"]])[-1] is False
    assert flags(base + [[snap(30, view("map"), in_hideout=True), "item"]])[-1] is False
    # a waystone note or a pending read keeps it
    assert flags(base + [[snap(20, view("map", rows=[words.PENDING])), "item"]])[-1] is True


STEP_JS = r"""
/* step() with the real web/panels/progression.js over a tiny fake DOM:
   the heading, the region marks and Next up handing the region over */
const P = require("./web/panels/progression.js");
const R = require("./web/panels/rotation.js");
function node(id) {
  return { id: id, attrs: {}, textContent: "", hidden: false, children: [],
           setAttribute(k, v) { this.attrs[k] = String(v); },
           getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; } };
}
const nodes = { "play-i": node("play-i"), "play-i-h": node("play-i-h") };
const doc = { getElementById: (id) => nodes[id] || null, hidden: false };
let data = "";
process.stdin.on("data", (c) => { data += c; });
process.stdin.on("end", () => {
  const seq = JSON.parse(data);
  // rotation.js finds Next up through require under node (window in the page)
  const out = [];
  seq.forEach((s) => {
    R.step(doc, s);
    out.push([nodes["play-i"].getAttribute("data-rot"), nodes["play-i-h"].textContent,
              P.state().mode]);
  });
  process.stdout.write(JSON.stringify(out));
});
"""


def test_step_marks_the_region_and_names_it():
    seq = [snap(10, view("zone")), snap(20, view("map")), snap(20, view("map"), ev=5)]
    out = run(STEP_JS, seq)
    assert [o[0] for o in out] == ["off", "on", "off"]
    assert out[1][1] == "Rotation"


def test_the_view_files_keep_the_page_rules():
    js = VIEW.read_text(encoding="ascii")
    css = CSS.read_text(encoding="ascii")
    code = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "setTimeout", "setInterval",
                "requestAnimationFrame", "fetch(", "XMLHttpRequest", "localStorage",
                "sessionStorage", "clipboard", "aria-live", "eval("):
        assert bad not in code, bad
    # the holder reads only the snapshot: no route of its own
    assert "/api/" not in code
    plain = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for bad in ("animation", "transition", "@keyframes", "!important", "overflow: auto",
                "overflow: scroll", "overflow-y"):
        assert bad not in plain, bad
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", plain.replace("#play-i", "")), \
        "colours only from the tokens"
    assert not re.search(r"\brgba?\(|\bhsla?\(", plain)
    # the figures of the decisions
    assert "var ROWS = %d;" % words.ROWS_MAX in js
    hold = re.search(r"var HOLD_S = (\d+);", PROG.read_text(encoding="ascii")).group(1)
    assert "var HOLD_S = %s;" % hold in js
    # the core's rows are never longer than the copy sheet allows
    assert words.ROW_MAX == 52 and words.ROWS_MAX == 3


def test_the_holder_words_are_on_the_copy_sheet():
    sheet = (ROOT / "docs" / "design" / "copy" / "rotation.md").read_text(encoding="ascii")
    out = run('const R = require("./web/panels/rotation.js");'
              'process.stdout.write(JSON.stringify(R.WORDS));')
    for w in [out["head"], out["itemCheck"]] + list(out["kinds"].values()):
        assert f"`{w}`" in sheet, w


# --- the fit ------------------------------------------------------------------

def size_class(w, h):
    steps = [s for s in (1, 1.25, 1.5, 2) if w >= 1024 * s and h >= 700 * s]
    if not steps:
        return "flow", 1
    s = max(steps)
    return ("full" if w >= 1200 * s and h >= 760 * s else "compact"), s


def worst_view():
    w = "W" * 40
    rows = [words.keep_row({"name": w, "every_s": 12.25}),
            words.packs_row([{"name": w}, {"name": w}, {"name": w}]),
            words.boss_row({"name": w, "value": "Boss"})]
    assert all(len(r) == words.ROW_MAX for r in rows), rows
    return view("map", rows=rows, note=words.WAYSTONE)


_JS = r"""
(function () {
  var doc = document;
  var send = function (o) {
    o.vw = innerWidth; o.vh = innerHeight;
    parent.document.getElementById(__OUT__).textContent += JSON.stringify(o) + "\n";
  };
  try {
    var rot = __VIEW__;
    Array.prototype.forEach.call(doc.querySelectorAll("[role=tabpanel]"), function (p) {
      p.hidden = p.id !== "panel-play";
    });
    Array.prototype.forEach.call(doc.querySelectorAll("[data-region]"), function (r) {
      r.setAttribute("data-fit", "yes");
    });
    var R = window.ALRotation, P = window.ALProgression;
    var ctx = { api: function () { return Promise.reject(new Error("no core")); },
                getSnap: function () { return snap; } };
    P.wire(doc, ctx); R.wire(doc, ctx);
    var snap = { zone_entered_at: 10, rotation: Object.assign({}, rot, { kind: "zone" }), now: 1000 };
    P.paint(doc, snap); R.paint(doc, snap);
    snap = { zone_entered_at: 20, rotation: rot, now: 1030 };
    P.paint(doc, snap); R.paint(doc, snap);
    window.addEventListener("load", function () {
      try {
        var s2 = Object.assign({}, snap);
        P.paint(doc, s2); R.paint(doc, s2);
        var de = doc.documentElement;
        var shown = function (e) { return !!e && e.getClientRects().length > 0 &&
          getComputedStyle(e).visibility !== "hidden"; };
        var inner = function (e) {
          var cs = getComputedStyle(e), r = e.getBoundingClientRect();
          return r.bottom - parseFloat(cs.paddingBottom) - parseFloat(cs.borderBottomWidth);
        };
        var host = doc.getElementById("rot-mini");
        if (!shown(host)) { send({ error: "no rotation holder shown" }); return; }
        var last = host.getBoundingClientRect().top;
        Array.prototype.forEach.call(host.querySelectorAll("*"), function (k) {
          if (shown(k)) { last = Math.max(last, k.getBoundingClientRect().bottom); }
        });
        var region = doc.getElementById("play-i");
        var small = [];
        Array.prototype.forEach.call(host.querySelectorAll("button"), function (c) {
          if (!shown(c)) { return; }
          var r = c.getBoundingClientRect();
          if (r.width < 24 - 0.01 || r.height < 24 - 0.01) {
            small.push((c.id || c.className) + " " + r.width.toFixed(1) + "x" + r.height.toFixed(1));
          }
        });
        var rows = host.querySelectorAll(".rot-row");
        /* a row cut at its end would hide the recast number (rule 6) */
        var rowClip = 0;
        Array.prototype.forEach.call(rows, function (r) {
          rowClip = Math.max(rowClip, r.scrollWidth - r.clientWidth);
        });
        var o = { rowClip: rowClip, doc: { sh: de.scrollHeight, ch: de.clientHeight, sw: de.scrollWidth,
                      cw: de.clientWidth },
               small: small,
               slack: Math.floor(inner(region)) - Math.ceil(last),
               clip: region.scrollHeight - region.clientHeight,
               hostClip: host.scrollHeight - host.clientHeight,
               slotShown: shown(region.querySelector(".slot")),
               pgShown: shown(doc.getElementById("pg-mini")) || shown(doc.getElementById("pg-offer")),
               rows: rows.length,
               note: shown(doc.getElementById("rot-note")) ? doc.getElementById("rot-note").textContent : "",
               button: shown(doc.getElementById("rot-item")),
               words: (region.innerText || "").split(/\s+/).filter(Boolean).length,
               heading: doc.getElementById("play-i-h").textContent,
               regionH: Math.round(region.getBoundingClientRect().height) };
        /* the Item check button gives the region back and keeps focus */
        var btn = doc.getElementById("rot-item");
        btn.focus();
        btn.click();
        var act = doc.activeElement;
        o.after = { focus: act && act !== doc.body ? (act.id || act.tagName) : "",
                    rot: region.getAttribute("data-rot"), holder: shown(host),
                    heading: doc.getElementById("play-i-h").textContent };
        send(o);
      } catch (e) { send({ error: String(e && e.stack || e) }); }
    });
  } catch (e) { send({ error: String(e && e.stack || e) }); }
}());
"""


def _file_url(path):
    return Path(path).resolve().as_uri()


def page(sizes=SIZES, rot=None):
    html = srcpaths.index_html(encoding="utf-8")
    links = []
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+)">', html):
        if href == "/tokens.css":
            links.append(ROOT / "ops" / "fleet_kit" / "tokens.css")
        elif href.startswith("/web/"):
            links.append(srcpaths.path(href[len("/web/"):]))
    assert any(p.name == "rotation.css" for p in links), "rotation.css not linked"
    body = html[html.index("<body>") + len("<body>"):html.index("</body>")]
    body = htmlscan.cut(body, comments=False, repl="", eat_space=True)
    js = _JS.replace("__OUT__", json.dumps(OUT)).replace("__VIEW__", json.dumps(rot or worst_view()))
    head = "".join(f'<link rel="stylesheet" href="{_file_url(p)}">\n' for p in links)
    scripts = "".join(f'<script src="{_file_url(srcpaths.path(n))}"></script>\n'
                      for n in ("iteminfo.js", "panels/tree.js", "panels/progression.js",
                                "panels/rotation.js"))
    inner = ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
             "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
             f"<title>rotation</title>\n{head}</head>\n<body>\n{body}\n{scripts}"
             f"<script>{js}</script>\n</body>\n</html>\n")
    frames = "".join(f'<iframe width="{w}" height="{h}" style="border: 0; display: block" '
                     f'srcdoc="{htmllib.escape(inner, quote=True)}"></iframe>\n'
                     for w, h in sizes)
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<title>rotation sizes</title>\n</head>\n<body style=\"margin: 0\">\n"
            f"<pre id=\"{OUT}\"></pre>\n{frames}</body>\n</html>\n")


def measure(browser, folder, sizes=SIZES):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / "rotation.html"
    p.write_text(page(sizes), encoding="utf-8")
    cmd = [browser, "--headless=new", "--disable-gpu", "--in-process-gpu", "--no-first-run",
           "--no-default-browser-check", "--disable-extensions", "--hide-scrollbars",
           "--force-device-scale-factor=1", f"--user-data-dir={folder / 'profile'}",
           "--window-size=2000,2400", "--dump-dom", p.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=ci_scale(120))
    found = re.search(r'<pre id="' + OUT + r'">(.*?)</pre>', r.stdout, re.S)
    assert found and found.group(1).strip(), f"no measures; stderr: {r.stderr[-1500:]}"
    out = {}
    for line in htmllib.unescape(found.group(1)).splitlines():
        if line:
            row = json.loads(line)
            h = next(hh for ww, hh in sizes if ww == row["vw"] and hh == row["vh"])
            out[f"{row['vw']}x{h}"] = row
    return out


def failures(measures):
    fails = []
    for key, m in sorted(measures.items()):
        if "error" in m:
            fails.append(f"{key}: {m['error'][:300]}")
            continue
        w, h = (int(v) for v in key.split("x"))
        cls, s = size_class(w, h)
        d = m["doc"]
        if d["sw"] > d["cw"]:
            fails.append(f"{key}: horizontal scroll {d['sw'] - d['cw']} px")
        for c in m["small"]:
            fails.append(f"{key}: target {c} px (min 24)")
        if m["words"] > WORD_CAP_I:
            fails.append(f"{key}: {m['words']} words (max {WORD_CAP_I})")
        if m["slotShown"] or m["pgShown"]:
            fails.append(f"{key}: the item card or Next up still shows under the holder")
        if m["rows"] > words.ROWS_MAX:
            fails.append(f"{key}: {m['rows']} rows (max {words.ROWS_MAX})")
        if m.get("rowClip", 0) > 1:
            fails.append(f"{key}: a row is cut by {m['rowClip']} px")
        if cls == "flow":
            continue
        if d["sh"] > d["ch"]:
            fails.append(f"{key}: page {d['sh'] - d['ch']} px over")
        need = I_SLACK_MIN[cls] * s
        if m["slack"] < need:
            fails.append(f"{key}: slack {m['slack']} px (min {need:g})")
        if m["clip"] > 1 or m["hostClip"] > 1:
            fails.append(f"{key}: clips {max(m['clip'], m['hostClip'])} px")
    return fails


def _fake(**kw):
    m = {"doc": {"sh": 700, "ch": 700, "sw": 1024, "cw": 1024}, "small": [], "slack": 20,
         "clip": 0, "hostClip": 0, "slotShown": False, "pgShown": False, "rows": 3,
         "words": 30}
    m.update(kw)
    return m


def test_failures_catch_each_cut():
    assert failures({"1024x700": _fake()}) == []
    bad = failures({"1024x700": _fake(slack=1, clip=5, words=80, slotShown=True, rows=4,
                                      rowClip=30, small=["x 20x20"],
                                      doc={"sh": 720, "ch": 700, "sw": 1030, "cw": 1024})})
    assert len(bad) == 9, bad
    assert failures({"320x640": _fake(slack=-50, doc={"sh": 2000, "ch": 640,
                                                      "sw": 320, "cw": 320})}) == []


def test_the_sizes_match_the_play_fit_harness():
    import ast
    src = "\n".join((ROOT / "tests" / n).read_text(encoding="utf-8")
                    for n in ("play_fit_util.py", "test_play_fit.py"))
    found = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            try:
                found[n.targets[0].id] = ast.literal_eval(n.value)
            except ValueError:
                continue
    for name, value in (("COCKPIT", COCKPIT), ("FLOW", FLOW), ("I_SLACK_MIN", I_SLACK_MIN)):
        assert found.get(name) == value, name
    assert found["WORD_CAPS"]["i"] == WORD_CAP_I


@pytest.fixture(scope="module")
def measures(tmp_path_factory):
    browser = find_browser()
    if not browser:
        pytest.skip("headless Chrome / Edge not found")
    return measure(browser, tmp_path_factory.mktemp("rotation_fit"))


@pytest.mark.server
def test_the_holder_fits_every_size(measures):
    assert set(measures) == {f"{w}x{h}" for w, h in SIZES}, sorted(measures)
    for key, m in measures.items():
        assert "error" not in m, (key, m)
        assert m["heading"] == "Rotation", key
        assert m["rows"] == 3 and m["button"], key
        assert m["note"] == words.WAYSTONE, key
        assert m["after"] == {"focus": "play-i-h", "rot": "off", "holder": False,
                              "heading": "Item check"}, (key, m["after"])
    fails = failures(measures)
    assert not fails, "\n".join(fails) + "\n" + json.dumps(measures, indent=1)[:3000]
