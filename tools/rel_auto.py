#!/usr/bin/env python3
"""One-command automatic release (REL-AUTO-RUN, decision 0102).

Loaded by tools/release.py for one sub-command:

    release.py auto [--rehearse] [--out DIR] [--owner ID] [--root DIR]

It chains the release steps in this order and stops at the first refusal,
printing its reason; nothing after a refusal runs, so nothing after it is
changed:

    next-version  the next SemVer from the commit subjects since the last
                  stable tag (tools/rel_notes.py next_version); nothing due
                  stops here with exit 3 and changes nothing
    source-commits  fewer than MIN_SOURCE_COMMITS (3) source commits since
                  that tag skips the release the same way (exit 3, nothing
                  changed; W50-AL-1): a source commit is a non-merge commit
                  touching a path under SOURCE_PREFIXES (the shipped code),
                  so paperwork-only history never makes a release
    gates         the cheap publish --auto gates first, so a refusal makes
                  no bump, commit or stage: headless, kill, cadence and
                  major (tools/rel_publish.py), plus a clean tree
    bump          release.py bump X.Y.Z (skipped when the source VERSION is
                  X.Y.Z already: a re-run resumes)
    notes         release.py notes X.Y.Z --auto (skipped when the notes file
                  exists without its STUB mark)
    changelog     release.py notes --changelog (skipped when current)
    commit        `release: prepare X.Y.Z: bump and notes`, the changed
                  paths only, through the kit git lock (fleet_gitlock.py run
                  --owner ID -- git commit -F <file>); the message file is
                  unique to the owner and read back (first line and git diff
                  --cached --stat) before the commit; skipped when the tree
                  is clean
    stage         release.py stage X.Y.Z (the whole suite, builds, sweep,
                  round trip); skipped while <out>/stage.json is a PASS of
                  X.Y.Z at HEAD under 24 h old (the publish stage gate's own
                  check); a FAIL stops here
    push          git push origin main through the kit git lock, the one
                  push the go-public policy allows a session after its gated
                  commit, because the ci_dry run is started only while
                  origin/main is the stage commit; skipped when origin/main
                  is HEAD
    ci_dry        the publish ci_dry gate: a green release-dry.yml run on
                  the stage commit; with none it starts one, then re-reads
                  (never starts another) every POLL_S up to DRY_WAIT_S; a red
                  run or a read failure stops at once
    publish       release.py publish --auto (every gate again, then the one
                  tag and its push, then the read-back)

`--rehearse` stops before the tag: the local steps (bump, notes, changelog,
commit, stage) run as above, but nothing leaves this machine: the push of
main is only named, the ci_dry gate is only read (no run is started, no
wait), and publish runs as --rehearse (no tag, no push).

The headless gate of rel_publish stays first among the gates, so a lane,
loop tick or inbox responder is refused before anything is changed
(decision 0102 item 4). git, gh, the git-lock runner, the clock, the sleep,
the environment, the lane locks and every step's effect are injected
(tests). Floor: no game access, no upload; the network use is the publish
module's own (git's read and push of origin, gh's reads and the one
release-dry.yml dispatch). Stdlib only.
"""
import argparse
import importlib.util
import os
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent

DRY_WAIT_S = 30 * 60
POLL_S = 30
NOTHING_DUE = 3
COMMIT_TASK = "rel-auto"
MIN_SOURCE_COMMITS = 3
SOURCE_PREFIXES = ("server/", "app/", "web/", "scripts/", "tools/", "config/")


def _load_tool(name):
    spec = importlib.util.spec_from_file_location(
        "rel_auto_" + name, str(TOOLS / (name + ".py")))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rp = _load_tool("rel_publish")
rv = rp.rv
rb = rp.rb
Refuse = rp.Refuse

# a ci_dry refusal that is worth waiting on (the run is started, queued or
# running, or not listed yet); anything else stops the chain at once
_DRY_WAIT_WORDS = ("dry run started", "is queued", "is in_progress",
                   "is waiting", "is requested", "is pending",
                   "no dry run for")


class Stop(Exception):
    """The chain stops; the text names why."""


# --- the default effects ---------------------------------------------------

def default_next_version(root):
    return _load_tool("rel_notes").next_version("HEAD", Path(root))


def is_source_path(path):
    return str(path).replace("\\", "/").startswith(SOURCE_PREFIXES)


def default_source_commits(root, tag):
    """The number of non-merge commits in tag..HEAD (the whole history with
    no tag) that touch a path under SOURCE_PREFIXES."""
    import subprocess
    span = ["%s..HEAD" % tag] if tag else ["HEAD"]
    proc = subprocess.run(
        ["git", "-C", str(root), "log", "--no-merges", "--format=@%H",
         "--name-only", *span, "--"], capture_output=True, encoding="utf-8",
        errors="replace", check=False)
    if proc.returncode != 0:
        raise OSError("git log failed: %s" % (proc.stderr or "").strip()[:200])
    n, counted = 0, True
    for line in proc.stdout.splitlines():
        if line.startswith("@"):
            counted = False
        elif line and not counted and is_source_path(line):
            n, counted = n + 1, True
    return n


def default_bump(root, version):
    return rv.bump(Path(root), version)


def default_notes(root, version):
    return _load_tool("rel_notes").write(version, root=Path(root), auto=True)


def default_changelog(root, check=False):
    return _load_tool("rel_notes").changelog(check=check, root=Path(root))


def default_stage(version, root, out, owner):
    return _load_tool("rel_stage").stage(version, root=Path(root), out=out,
                                         owner=owner)


def default_msg_dir():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from server.al import paths  # noqa: E402
    return paths.sidecar_dir("Temp")


def make_fx(root=ROOT, **over):
    """Every effect of the chain; tests replace any of them."""
    root = Path(root)
    fx = {
        "git": rp.default_git(root), "gh": rp.default_gh(root),
        "run": rp.default_push(root),     # argv -> exit code (git lock)
        "now": time.time, "sleep": time.sleep, "env": os.environ,
        "lane_locks": rp.default_lane_locks,
        "next_version": default_next_version, "bump": default_bump,
        "source_commits": default_source_commits,
        "source_version": lambda r: rv.source_version(Path(r)),
        "notes": default_notes, "changelog": default_changelog,
        "stage": default_stage, "msg_dir": default_msg_dir,
        "read_back": None, "changelog_current": None, "toolchain": None,
        "out": None, "owner": None,
    }
    fx.update(over)
    return fx


# --- helpers ---------------------------------------------------------------

def _git3(fx, *args):
    got = fx["git"](*args)
    if len(got) == 2:
        return got[0], got[1], ""
    return got


def _first(text):
    return rp._first_line(text)


def owner_of(fx):
    env = fx["env"]
    return fx["owner"] or env.get(rp.OWNER_ENV) or rp.DEFAULT_OWNER


def publish_ctx(root, version, fx, out):
    """A rel_publish --auto context sharing the chain's effects."""
    nv = fx["next_version"]
    return rp.make_ctx(
        version, None, root=root, out=out, git=fx["git"], gh=fx["gh"],
        push=fx["run"], now=fx["now"], env=fx["env"],
        lane_locks=fx["lane_locks"], owner=owner_of(fx),
        changelog_current=fx["changelog_current"],
        read_back=fx["read_back"], sleep=fx["sleep"],
        toolchain=fx["toolchain"], auto=True,
        next_version=lambda ctx: nv(ctx["root"]))


def lock_argv(root, owner, *git_args):
    return [sys.executable, str(Path(root) / rp.GITLOCK_REL), "run",
            "--owner", owner, "--", "git"] + list(git_args)


def changed_paths(fx):
    rc, out, err = _git3(fx, "status", "--porcelain", "--untracked-files=all")
    if rc != 0:
        raise Stop("git status failed: %s" % (_first(err) or rc))
    paths = []
    for line in out.splitlines():
        if len(line) > 3:
            path = line[3:]
            if " -> " in path:
                path = path.split(" -> ", 1)[1]
            paths.append(path.strip('"'))
    return paths


def commit_message(version):
    return "release: prepare %s: bump and notes\n" % version


def _head(fx):
    rc, out, _err = _git3(fx, "rev-parse", "-q", "--verify", "HEAD^{commit}")
    return out.strip() if rc == 0 else ""


# --- the steps -------------------------------------------------------------

def step_gates(st):
    ctx = publish_ctx(st["root"], st["version"], st["fx"], st["out"])
    passed = []
    for name, fn in (("headless", rp.gate_headless), ("kill", rp.gate_kill),
                     ("cadence", rp.gate_cadence), ("major", rp.gate_major)):
        try:
            fn(ctx)
        except (Refuse, rv.VersionError) as exc:
            raise Stop("%s: %s" % (name, exc))
        passed.append(name)
    dirty = changed_paths(st["fx"])
    if dirty:
        raise Stop("tree: the tree is not clean (%d changed: %s)"
                   % (len(dirty), dirty[0]))
    return " ".join(passed) + " pass; tree clean"


def step_bump(st):
    root, version = st["root"], st["version"]
    have = st["fx"]["source_version"](root)
    if have == version:
        return "skip: VERSION is %s already" % version
    try:
        changed = st["fx"]["bump"](root, version)
    except rv.VersionError as exc:
        raise Stop(str(exc))
    return "%s -> %s (%d files)" % (have, version, len(changed or []))


def step_notes(st):
    root, version = st["root"], st["version"]
    path = Path(root) / rv.notes_rel(version)
    if path.is_file() and rv.STUB_MARK not in path.read_bytes().decode(
            "utf-8", "replace"):
        return "skip: %s holds no STUB mark" % rv.notes_rel(version)
    try:
        st["fx"]["notes"](root, version)
    except Exception as exc:  # any notes failure stops the chain
        raise Stop("notes --auto failed: %s" % (_first(str(exc)) or "no detail"))
    if not path.is_file() or rv.STUB_MARK in path.read_bytes().decode(
            "utf-8", "replace"):
        raise Stop("%s still carries the STUB mark" % rv.notes_rel(version))
    return "wrote %s" % rv.notes_rel(version)


def step_changelog(st):
    fn = st["fx"]["changelog"]
    if fn(st["root"], check=True):
        return "skip: CHANGELOG.md is current"
    fn(st["root"], check=False)
    if not fn(st["root"], check=True):
        raise Stop("CHANGELOG.md is still not current")
    return "CHANGELOG.md regenerated"


def step_commit(st):
    fx, root, version = st["fx"], st["root"], st["version"]
    paths = changed_paths(fx)
    if not paths:
        return "skip: nothing to commit"
    rc, _out, err = _git3(fx, "add", "--", *paths)
    if rc != 0:
        raise Stop("git add failed: %s" % (_first(err) or rc))
    owner = owner_of(fx)
    folder = Path(fx["msg_dir"]())
    folder.mkdir(parents=True, exist_ok=True)
    msg = folder / ("commitmsg-%s-%s.txt" % (owner, COMMIT_TASK))
    msg.write_bytes(commit_message(version).encode("ascii"))
    first = msg.read_bytes().decode("ascii").splitlines()[0]
    if first != commit_message(version).strip():
        raise Stop("the commit message read back differs: %r" % first)
    rc, stat, _err = _git3(fx, "diff", "--cached", "--stat")
    st["printed"].append("commit: message: %s" % first)
    for line in (stat or "").splitlines()[-1:]:
        st["printed"].append("commit: staged: %s" % line.strip())
    code = fx["run"](lock_argv(root, owner, "commit", "-F", str(msg)))
    if code != 0:
        raise Stop("git commit through the git lock failed (exit %s)" % code)
    if changed_paths(fx):
        raise Stop("the tree is not clean after the commit")
    return "committed %d paths: %s" % (len(paths), first)


def step_stage(st):
    fx, root, version, out = st["fx"], st["root"], st["version"], st["out"]
    head = _head(fx)
    try:
        rp.check_stage(rp.load_stage(out), version, head,
                       now=fx["now"](), pin=rb.pinned_python())
        return "skip: stage.json is a PASS of %s at %s" % (version, head[:12])
    except (Refuse, rb.BuildError):
        pass
    rep = fx["stage"](version, root, out, owner_of(fx))
    if not isinstance(rep, dict) or rep.get("verdict") != "PASS":
        failed = [r for r in (rep or {}).get("steps", [])
                  if r.get("status") == "fail"]
        why = ("%s: %s" % (failed[0].get("name"), failed[0].get("detail"))
               if failed else "no PASS verdict")
        raise Stop("stage FAIL (%s)" % why)
    return "PASS %s at %s" % (version, str(rep.get("commit", ""))[:12])


def _origin_main(fx):
    rc, out, err = _git3(fx, "ls-remote", rp.REMOTE, "refs/heads/main")
    if rc != 0:
        raise Stop("origin could not be read: %s" % (_first(err) or rc))
    for line in out.splitlines():
        sha, _tab, ref = line.partition("\t")
        if ref.strip() == "refs/heads/main":
            return sha.strip()
    return ""


def step_push(st):
    fx = st["fx"]
    head = _head(fx)
    if _origin_main(fx) == head:
        return "skip: origin/main is HEAD"
    if st["rehearse"]:
        return "rehearse: would push main %s" % head[:12]
    code = fx["run"](lock_argv(st["root"], owner_of(fx), "push", rp.REMOTE,
                               "main"))
    if code != 0:
        raise Stop("the push of main failed (exit %s)" % code)
    if _origin_main(fx) != head:
        raise Stop("origin/main is not HEAD after the push")
    return "pushed main %s" % head[:12]


def step_ci_dry(st):
    fx = st["fx"]
    ctx = publish_ctx(st["root"], st["version"], fx, st["out"])
    ctx["rehearse"] = st["rehearse"]
    try:
        rp.gate_remote(ctx)
        rp.gate_stage(ctx)
    except Refuse as exc:
        raise Stop(str(exc))
    deadline = fx["now"]() + DRY_WAIT_S
    while True:
        try:
            return rp.gate_ci_dry(ctx)
        except Refuse as exc:
            text = str(exc)
        if st["rehearse"] or not any(w in text for w in _DRY_WAIT_WORDS):
            raise Stop(text)
        if fx["now"]() >= deadline:
            raise Stop("not green after %d s: %s" % (DRY_WAIT_S, text))
        ctx["rehearse"] = True   # read only from here: never a second run
        fx["sleep"](POLL_S)


def step_publish(st):
    ctx = publish_ctx(st["root"], st["version"], st["fx"], st["out"])
    res = rp.run(ctx, rehearse=st["rehearse"])
    st["publish"] = res
    for name, status, detail in res["rows"]:
        st["printed"].append("publish: %-9s %-7s %s" % (name, status, detail))
    if res["refusals"]:
        raise Stop("refused (%d): %s" % (
            len(res["refusals"]),
            "; ".join("%s (%s)" % (n, d) for n, d in res["refusals"])))
    if st["rehearse"]:
        return "rehearse: every gate passes (0 tags, 0 pushes)"
    if res["error"]:
        raise Stop(res["error"])
    st["tagged"] = True
    back = res["read_back"] or {}
    if back.get("verdict") != "PASS":
        raise Stop("tagged and pushed %s; read-back: %s"
                   % (rv.tag_for(st["version"]),
                      back.get("hand_off") or "missing"))
    return "tagged and pushed %s; %s" % (rv.tag_for(st["version"]),
                                         back.get("hand_off") or "")


STEPS = [
    ("gates", step_gates),
    ("bump", step_bump),
    ("notes", step_notes),
    ("changelog", step_changelog),
    ("commit", step_commit),
    ("stage", step_stage),
    ("push", step_push),
    ("ci_dry", step_ci_dry),
    ("publish", step_publish),
]


def run(root=ROOT, rehearse=False, fx=None):
    """{version, rows: [(step, 'pass' | 'refused', detail)], stopped (step
    name or None), nothing_due, tagged, printed}."""
    root = Path(root)
    fx = fx or make_fx(root)
    result = {"version": None, "rows": [], "stopped": None,
              "nothing_due": False, "tagged": False, "printed": []}
    try:
        version, tag = fx["next_version"](root)
    except Exception as exc:  # unreadable history: nothing is guessed
        result["rows"].append(("next-version", "refused",
                               "the commits could not be read (%s)"
                               % (_first(str(exc)) or "no detail")))
        result["stopped"] = "next-version"
        return result
    if version is None:
        result["rows"].append(("next-version", "refused",
                               "nothing due since %s (no feat or fix commit)"
                               % (tag or "the start")))
        result["stopped"] = "next-version"
        result["nothing_due"] = True
        return result
    result["version"] = version
    result["rows"].append(("next-version", "pass", "%s (since %s)"
                           % (version, tag or "the start")))
    try:
        n_src = int(fx["source_commits"](root, tag))
    except Exception as exc:  # unreadable history: nothing is guessed
        result["rows"].append(("source-commits", "refused",
                               "the commits could not be read (%s)"
                               % (_first(str(exc)) or "no detail")))
        result["stopped"] = "source-commits"
        return result
    if n_src < MIN_SOURCE_COMMITS:
        result["rows"].append(("source-commits", "refused",
                               "skip: %d source commit(s) since %s, fewer "
                               "than %d" % (n_src, tag or "the start",
                                            MIN_SOURCE_COMMITS)))
        result["stopped"] = "source-commits"
        result["nothing_due"] = True
        return result
    result["rows"].append(("source-commits", "pass", "%d since %s"
                           % (n_src, tag or "the start")))
    out = Path(fx["out"]) if fx["out"] is not None else rb.default_out(version)
    st = {"root": root, "version": version, "fx": fx, "out": out,
          "rehearse": bool(rehearse), "printed": result["printed"],
          "tagged": False, "publish": None}
    for name, fn in STEPS:
        try:
            detail = fn(st)
        except Stop as exc:
            result["rows"].append((name, "refused", str(exc)))
            result["stopped"] = name
            break
        except (Refuse, rv.VersionError, rb.BuildError, OSError) as exc:
            result["rows"].append((name, "refused", str(exc)))
            result["stopped"] = name
            break
        result["rows"].append((name, "pass", str(detail or "")))
    result["tagged"] = st["tagged"]
    return result


# --- command line ----------------------------------------------------------

def _parser():
    p = argparse.ArgumentParser(
        prog="release.py auto",
        description="Chain next-version, bump, notes, changelog, commit, "
                    "stage, push main, the ci_dry run and publish --auto, "
                    "stopping at the first refusal (decision 0102).")
    p.add_argument("--rehearse", action="store_true",
                   help="stop before the tag: no push, no dry-run start, "
                        "publish as --rehearse")
    p.add_argument("--out", help="stage folder (default "
                                 "<sidecar>/Build/release/<version>)")
    p.add_argument("--owner", help="git lock owner (default env %s)"
                                   % rp.OWNER_ENV)
    p.add_argument("--root", default=str(ROOT), help="the repository")
    return p


def main(command, argv, fx=None):
    """Entry from tools/release.py; the exit code: 0 released (or a clean
    rehearsal), 1 refused, 2 usage, 3 nothing due."""
    if command != "auto":
        print("rel_auto: unknown sub-command %r" % command, file=sys.stderr)
        return 2
    try:
        args = _parser().parse_args(list(argv))
    except SystemExit as exc:
        return 0 if exc.code == 0 else 2
    root = Path(args.root)
    if fx is None:
        fx = make_fx(root, out=args.out, owner=args.owner)
    res = run(root, rehearse=args.rehearse, fx=fx)
    word = "rehearse" if args.rehearse else "auto"
    printed = list(res["printed"])
    for name, status, detail in res["rows"]:
        for line in [ln for ln in printed if ln.startswith(name + ":")]:
            print(line)
            printed.remove(line)
        print("%s: %-12s %-7s %s" % (word, name, status, detail))
    if res["stopped"]:
        print("%s: stopped at %s; nothing after it ran" % (word,
                                                           res["stopped"]))
        return NOTHING_DUE if res["nothing_due"] else 1
    if args.rehearse:
        print("rehearse: every step passes up to the tag (0 tags)")
    else:
        print("auto: released %s" % rv.tag_for(res["version"]))
    return 0


if __name__ == "__main__":
    sys.exit(main("auto", sys.argv[1:]))
