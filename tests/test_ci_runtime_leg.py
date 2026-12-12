"""REL-CI-RUNTIME-LEG (research 0066 G1): tools/ci_runtime_leg.py.

The CI runtime leg fetches the embeddable CPython of config/runtime_pins.json
from www.python.org only, checks size and SHA-256 before unpacking (the
installer's pinfetch.ensure_runtime), widens the runtime's ._pth by the repo
and the dev-requirements folder, and runs test_select's ungated subset of the
whole tree under that interpreter. No network here: every fetch is injected.
"""

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import ci_runtime_leg as leg  # noqa: E402
from server.al import pinfetch  # noqa: E402

PTH = "python314._pth"
PTH_BODY = "python314.zip\n.\n\n# Uncomment to run site.main() automatically\n#import site\n"


def _zip_bytes():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("python.exe", b"MZ fake")
        zf.writestr(PTH, PTH_BODY)
    return buf.getvalue()


def _pin(body, url="https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip"):
    return {"version": "3.14.10", "file": url.rsplit("/", 1)[1], "url": url,
            "sha256": hashlib.sha256(body).hexdigest(), "size": len(body),
            "licence": "PSF-2.0"}


def _feeder(body, seen):
    def fetch(url, max_bytes):
        seen.append(url)
        yield body
    return fetch


def test_fetch_hosts_is_python_org_only():
    assert leg.FETCH_HOSTS == ("www.python.org",)


def test_real_pin_loads_and_names_python_org():
    pin = leg.load_pin()
    assert pin["url"].startswith("https://www.python.org/")
    assert pin["version"].startswith("3.14.")


def test_pin_off_python_org_is_refused(tmp_path):
    cfg = tmp_path / "config"
    cfg.mkdir()
    doc = json.loads((ROOT / "config" / "runtime_pins.json").read_text("ascii"))
    doc["runtimes"]["python"]["url"] = (
        "https://github.com/x/y/releases/download/v1/"
        + doc["runtimes"]["python"]["file"])
    (cfg / "runtime_pins.json").write_text(json.dumps(doc), "ascii")
    (cfg / "electron_pin.json").write_bytes(
        (ROOT / "config" / "electron_pin.json").read_bytes())
    with pytest.raises(pinfetch.PinError):
        leg.load_pin(config_dir=cfg)


def test_fetch_checks_hash_then_unpacks(tmp_path):
    body = _zip_bytes()
    seen = []
    dest = leg.fetch_runtime(_pin(body), tmp_path / "py", fetch=_feeder(body, seen))
    assert seen == [_pin(body)["url"]]
    assert (dest / "python.exe").read_bytes() == b"MZ fake"


def test_wrong_hash_leaves_nothing(tmp_path):
    body = _zip_bytes()
    pin = dict(_pin(body), sha256="0" * 64)
    with pytest.raises(pinfetch.HashMismatch):
        leg.fetch_runtime(pin, tmp_path / "py", fetch=_feeder(body, []))
    assert not (tmp_path / "py").exists()
    assert list(tmp_path.iterdir()) == []


def test_default_fetch_refuses_other_hosts():
    from server.al import webfetch
    with pytest.raises(webfetch.UrlNotAllowed):
        list(leg.python_org_fetch()("https://github.com/x.zip", 10))


def test_wire_appends_paths_once(tmp_path):
    (tmp_path / PTH).write_text(PTH_BODY, "ascii")
    a, b = tmp_path / "repo", tmp_path / "deps"
    leg.wire_pth(tmp_path, [a, b])
    leg.wire_pth(tmp_path, [a, b])
    lines = (tmp_path / PTH).read_text("ascii").split("\n")
    assert lines.count(str(a)) == 1 and lines.count(str(b)) == 1
    assert lines[:2] == ["python314.zip", "."]
    assert "import site" not in [l.strip() for l in lines]


def _path0_ns():
    ns = {}
    exec(compile(leg.PATH0_SRC, leg.PATH0_MODULE + ".py", "exec"), ns)
    return ns


def test_path0_matches_a_normal_interpreter(tmp_path):
    """CI-TEST-RUNTIME-RED: a ._pth turns on safe_path and drops PYTHONPATH,
    so children lost their script folder / cwd and imported the checkout
    instead of their own copy. The hook rebuilds what a plain python puts
    in front of the stdlib: path0, then PYTHONPATH."""
    entries = _path0_ns()["entries"]
    cwd = str(tmp_path)
    script = tmp_path / "tools" / "loop_merge.py"
    script.parent.mkdir()
    script.write_text("", "ascii")
    assert entries(["-c", "x"], cwd, {}) == [""]
    assert entries(["-m", "server.al"], cwd, {}) == [cwd]
    assert entries([str(script), "hold"], cwd, {}) == [str(script.parent)]
    assert entries(["tools/loop_merge.py"], cwd, {}) == [str(script.parent)]
    assert entries([str(tmp_path)], cwd, {}) == [str(tmp_path)]  # a folder runs __main__
    assert entries([""], cwd, {}) == [""]
    assert entries([], cwd, {}) == [""]
    sep = __import__("os").pathsep
    env = {"PYTHONPATH": "a" + sep + sep + "b"}
    assert entries(["-c", "x"], cwd, env) == ["", "a", "b"]


def test_path0_apply_puts_entries_first():
    ns = _path0_ns()
    fake = type("S", (), {})()
    fake.argv = ["-m", "server.al"]
    fake.path = ["python314.zip", "."]
    ns["apply"](fake, cwd="C0", environ={"PYTHONPATH": "P1"})
    assert fake.path == ["C0", "P1", "python314.zip", "."]
    # no argv yet: nothing guessed, nothing inserted
    bare = type("S", (), {"path": ["z"]})()
    ns["apply"](bare, cwd="C0", environ={})
    assert bare.path == ["z"]


def test_path0_hook_runs_at_site_time_under_safe_path(tmp_path):
    """A real child under -P (safe_path, as a ._pth implies): the hook sees
    argv at site time and restores path0 for -c and -m."""
    import os
    import subprocess
    (tmp_path / (leg.PATH0_MODULE + ".py")).write_text(leg.PATH0_SRC, "ascii")
    (tmp_path / "sitecustomize.py").write_text(
        "import %s\n%s.apply()\n" % (leg.PATH0_MODULE, leg.PATH0_MODULE), "ascii")
    env = dict(os.environ, PYTHONPATH=str(tmp_path))
    work = tmp_path / "w"
    (work / "pkg").mkdir(parents=True)
    (work / "pkg" / "__init__.py").write_text("", "ascii")
    show = "import sys; print(repr(sys.path[0]))"
    (work / "pkg" / "__main__.py").write_text(show, "ascii")
    for args, want in ((["-c", show], ""), (["-m", "pkg"], str(work))):
        out = subprocess.run([sys.executable, "-P"] + args, cwd=str(work), env=env,
                             capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        assert out.stdout.strip() == repr(want), (args, out.stdout)


def test_wire_path0_turns_site_on_and_writes_the_hook_once(tmp_path):
    (tmp_path / PTH).write_text(PTH_BODY, "ascii")
    leg.wire_path0(tmp_path)
    leg.wire_path0(tmp_path)
    lines = [l.strip() for l in (tmp_path / PTH).read_text("ascii").split("\n")]
    assert lines.count("import site") == 1 and "#import site" not in lines
    assert lines[:2] == ["python314.zip", "."]
    mod = tmp_path / (leg.PATH0_MODULE + ".py")
    assert mod.read_text("ascii") == leg.PATH0_SRC
    hook = (tmp_path / (leg.PATH0_MODULE + ".pth")).read_text("ascii")
    assert hook == "import %s; %s.apply()\n" % (leg.PATH0_MODULE, leg.PATH0_MODULE)
    assert b"\r" not in mod.read_bytes() and leg.PATH0_SRC.isascii()


def test_fetch_wires_deps_and_hook_but_never_the_checkout(tmp_path, monkeypatch):
    """The checkout root in the ._pth made every child import the checkout's
    server.al (mode checkout, its consent.json); it is not wired any more."""
    dest = tmp_path / "py"
    dest.mkdir()
    (dest / PTH).write_text(PTH_BODY, "ascii")
    monkeypatch.setattr(leg, "load_pin", lambda: {"version": "3.14.10", "sha256": "0"})
    monkeypatch.setattr(leg, "fetch_runtime", lambda pin, d: d)
    deps = tmp_path / "deps"
    assert leg.main(["fetch", "--dest", str(dest), "--deps", str(deps)]) == 0
    lines = [l.strip() for l in (dest / PTH).read_text("ascii").split("\n")]
    assert str(deps.resolve()) in lines
    assert str(ROOT) not in lines and str(ROOT.resolve()) not in lines
    assert (dest / (leg.PATH0_MODULE + ".pth")).exists()


def test_wire_needs_exactly_one_pth(tmp_path):
    with pytest.raises(leg.LegError):
        leg.wire_pth(tmp_path, [tmp_path])


@pytest.mark.slow  # one whole-tree DirectMap scan, about 3 s
def test_ungated_subset_skips_timing_and_gated_files():
    tmap = leg.direct_map(ROOT)
    files = leg.ungated_files(ROOT, tmap=tmap)
    assert "tests/test_ascii_lf.py" in files
    assert "tests/test_ci_runtime_leg.py" in files
    assert "tests/test_budgets.py" not in files
    assert files == sorted(files)
    for rel in files:
        assert not tmap.modules[rel].timing, rel
        assert not tmap.modules[rel].calc_only, rel


def test_interpreter_must_match_the_pin():
    pin = {"version": "3.14.10"}
    leg.check_interpreter(pin, "3.14.10", embed=True)
    with pytest.raises(leg.LegError):
        leg.check_interpreter(pin, "3.11.9", embed=True)
    with pytest.raises(leg.LegError):
        leg.check_interpreter(pin, "3.14.10", embed=False)


def test_pytest_args():
    args = leg.pytest_args(["tests/a.py", "tests/b.py"])
    assert args == ["-q", "-m", "not calc", "tests/a.py", "tests/b.py"]
