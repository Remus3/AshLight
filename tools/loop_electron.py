"""ELECTRON-BUMP-SMOKE (decision 0070 note 2026-12-24): the loop never
merges a commit that moves the Electron pin until the pinned zip is fetched and
the isolated overlay smoke passed on that binary.

held(t, rec) is asked by MergeMixin.merge. It is False for a commit that keeps
the pin. Otherwise it fetches the zip the commit pins (tools/electron_pin.py,
size and SHA-256 checked), and while AshLight's core says the game is idle
(decision 0029) it unpacks it into a throwaway worktree of the commit and runs
tests/test_overlay_smoke.py live there. Anything short of a green run parks the
record as electron-hold; the next tick asks again by itself. A red smoke runs
again at most once a local day.

Seams on t.d: electron_fetch(spec) -> zip path, electron_dir (parent of the
smoke worktree), overlay_smoke_idle(root), overlay_smoke_run(root, cmd, env,
limit_s). Without them the real ones are used only on this checkout. Python
stdlib only.
"""

import json
import shutil
from pathlib import Path

import electron_pin
from loop_base import ascii_text
from loop_steps import overlay_smoke

PIN_REL = "config/electron_pin.json"
PKG_REL = "app/package.json"
HOLD_STATE = "electron-hold"
PIN_KEYS = ("zip_name", "zip_url", "zip_size", "zip_sha256", "exe_size", "exe_sha256")


def _show(t, rev, rel):
    r = t.d.git(["show", f"{rev}:{rel}"], t.d.main_tree)
    return r.stdout if r.returncode == 0 else ""


def _read(t, rev):
    """(pin document or None, package.json electron version or None) at rev."""
    try:
        doc = json.loads(_show(t, rev, PIN_REL))
    except ValueError:
        doc = None
    try:
        pkg = json.loads(_show(t, rev, PKG_REL))["dependencies"]["electron"]
    except (ValueError, KeyError, TypeError):
        pkg = None
    return doc, pkg


def _identity(doc, pkg):
    """What a bump changes; eol and verified dates are not the binary."""
    try:
        arch = sorted((a, tuple(str(s.get(k)) for k in PIN_KEYS))
                      for a, s in doc["arch"].items())
        return doc["version"], arch, pkg
    except (KeyError, TypeError, AttributeError):
        return None


def moves_pin(t, commit):
    """True when merging commit changes the Electron pin, or that cannot be
    read (fail closed)."""
    r = t.d.git(["diff", "--name-only", f"HEAD...{commit}"], t.d.main_tree)
    if r.returncode != 0:
        return True
    if not {PIN_REL, PKG_REL} & {n.strip() for n in (r.stdout or "").splitlines()}:
        return False
    old, new = _identity(*_read(t, "HEAD")), _identity(*_read(t, commit))
    return new is None or old != new


def _seam(t, name, default):
    fn = getattr(t.d, name, None)
    if fn is not None:
        return fn
    return default if overlay_smoke.live(t) else None


def _smoke(t, iid, commit, zpath, spec, run):
    """(verdict, detail) of the live smoke in a worktree of commit that holds
    the pinned binary where the smoke looks first."""
    import al_lane
    from loop_merge import _gate_worktree
    base = getattr(t.d, "electron_dir", None) or al_lane.sidecar_temp()
    if base is None:
        return overlay_smoke.RED, "no AL sidecar Temp folder"
    wt, main, g = Path(base) / f"electron-smoke-{iid}", t.d.main_tree, t.d.git
    if not _gate_worktree(g, main, wt, commit):
        return overlay_smoke.RED, "smoke worktree not made"
    try:
        pkg = electron_pin.electron_dir(wt / "app")
        pkg.mkdir(parents=True, exist_ok=True)
        (pkg / "package.json").write_text('{"name": "electron"}\n', encoding="ascii")
        electron_pin.unpack(zpath, spec, app_dir=wt / "app")
        rc, text = run(wt, overlay_smoke.command(), overlay_smoke.smoke_env(),
                       overlay_smoke.TIME_LIMIT_S)
        return overlay_smoke.verdict(rc, text)
    except Exception as exc:  # noqa: BLE001 - no proof, the bump stays held
        return overlay_smoke.RED, f"{type(exc).__name__}: {exc}"
    finally:
        g(["worktree", "remove", "--force", str(wt)], main)
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
        g(["worktree", "prune"], main)


def _missing_proof(t, rec, state):
    """Why the bump cannot merge yet, or None once it is proven. state is the
    record's hold dict; a red smoke is noted there."""
    commit = rec["commit"]
    doc, pkg = _read(t, commit)
    problems = electron_pin.validate_pin(doc, False)
    if problems:
        return "pin: " + "; ".join(problems)
    if pkg != doc["version"]:
        return f"pin {doc['version']} differs from app/package.json electron {pkg}"
    spec = doc["arch"].get(electron_pin.machine_arch())
    if spec is None:
        return "no pin for this architecture, the binary cannot be started here"
    fetch = _seam(t, "electron_fetch", electron_pin.ensure_zip)
    read = _seam(t, "overlay_smoke_idle", overlay_smoke.read_idle)
    run = _seam(t, "overlay_smoke_run", overlay_smoke.run_smoke)
    if fetch is None or read is None or run is None:
        return "no smoke runner outside this checkout"
    try:
        zpath = fetch(spec)
    except Exception as exc:  # noqa: BLE001 - network or hash: no zip, no merge
        return f"zip not cached: {type(exc).__name__}: {exc}"
    day = overlay_smoke._day(t)
    if state.get("red_day") == day and state.get("red_commit") == commit:
        return state.get("why") or "smoke red"
    if read(t.root) is not True:
        return "game not idle, the smoke waits"
    v, detail = _smoke(t, rec["id"], commit, zpath, spec, run)
    if v == overlay_smoke.GREEN:
        return None
    if v == overlay_smoke.RED:
        state.update(red_day=day, red_commit=commit)
    return f"smoke {v}: {detail}"


def held(t, rec):
    """True (record parked as electron-hold) while rec's commit moves the pin
    without a passed smoke."""
    commit = rec.get("commit")
    if not commit or not (Path(t.d.main_tree) / PIN_REL).is_file() \
            or rec.get("electron_smoke") == commit or not moves_pin(t, commit):
        rec.pop("electron_hold", None)
        return False
    state = dict(rec.get("electron_hold") or {})
    why = _missing_proof(t, rec, state)
    if why is None:
        rec["electron_smoke"] = commit  # a deferred merge does not run it again
        rec.pop("electron_hold", None)
        t.step(f"{rec['id']}: Electron smoke passed")
        return False
    why = ascii_text(why, 160)
    if rec.get("state") != HOLD_STATE or state.get("why") != why:
        t.step(f"{rec['id']}: Electron bump held, {why}")
    state["why"] = why
    rec["state"], rec["electron_hold"] = HOLD_STATE, state
    t.items.put(rec)
    return True
