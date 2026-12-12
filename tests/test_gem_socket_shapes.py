"""GEM-SOCKET-SHAPES (decision 0116): sockets as own shapes (circle for a
skill gem, diamond for a support gem), colour from the kit tokens only
reinforcing the shape, links as lines, no icon."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from server.al.theorycraft import progression

ROOT = Path(__file__).resolve().parents[1]
SOCKET_JS = ROOT / "web" / "panels" / "gemsocket.js"
SOCKET_CSS = ROOT / "web" / "panels" / "gemsocket.css"

SCRIPT = """
const G = require('./web/panels/gemsocket.js');
const d = { createElement: t => ({ tag: t, className: '', attrs: {}, kids: [],
  setAttribute(k, v) { this.attrs[k] = v; }, appendChild(c) { this.kids.push(c); } }) };
const chain = G.chain(d, [{role:'skill'}, {role:'support'}, {role:'support', kind:'spirit'}]);
const sockets = chain.kids.filter(k => k.className.indexOf('gem-socket ') === 0);
console.log(JSON.stringify({
  shapes: sockets.map(k => k.attrs['data-shape']),
  links: chain.kids.filter(k => k.className === 'gem-link').length,
  kinds: sockets.map(k => k.className.split(' ').pop()),
  hidden: chain.attrs['aria-hidden']
}));
"""


def test_socket_shapes_differ_by_role_and_colour_only_reinforces():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    r = subprocess.run([node, "-e", SCRIPT], capture_output=True, text=True,
                       encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert r.returncode == 0, r.stderr[-2000:]
    out = json.loads(r.stdout)
    assert out["shapes"] == ["circle", "diamond", "diamond"]
    assert out["links"] == 2
    assert out["kinds"] == ["gem-kind-unknown", "gem-kind-unknown", "gem-kind-spirit"]
    assert out["hidden"] == "true"


def test_socket_css_uses_kit_tokens_only_and_no_motion():
    css = SOCKET_CSS.read_text(encoding="ascii")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb|hsl", css)
    assert "animation" not in css and "transition" not in css
    assert "gem-socket-circle" in css and "gem-socket-diamond" in css
    assert "forced-colors" in css and "--fk-accent" not in css
    for kind in ("active", "support", "spirit", "unknown", "nofit"):
        assert f".gem-kind-{kind}" in css
    assert "<img" not in SOCKET_JS.read_text(encoding="ascii")


def test_progression_rows_carry_gem_kind_from_the_cache():
    rows = [{"name": "A", "supports": [{"name": "S"}]}]
    progression.tag_kinds(rows, lambda n: {"A": "spirit", "S": "support"}.get(n))
    assert rows[0]["kind"] == "spirit" and rows[0]["supports"][0]["kind"] == "support"
    rows = [{"name": "A", "supports": []}]
    progression.tag_kinds(rows, lambda n: "bogus")
    assert "kind" not in rows[0]


def test_both_stage_views_draw_the_sockets():
    assert "ALGemSocket" in (ROOT / "web" / "panels" / "progression.js").read_text(encoding="ascii")
    assert "ALGemSocket" in (ROOT / "web" / "kindler.js").read_text(encoding="ascii")
