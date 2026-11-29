"""tools/wave_stats.py (Order Nc2607a, MAIN W48 AL-5, AL-6, AL-7): package
and sync merges counted apart, sub-agent transcript token totals, and the
package-scope check against shared test registries."""

import json
import subprocess

from tools import wave_stats as ws


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True)


def _repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _git(r, "config", "user.name", "t")
    _git(r, "config", "user.email", "t@example.com")
    _git(r, "config", "commit.gpgsign", "false")
    _git(r, "config", "core.hooksPath", "nohooks")
    (r / "a.txt").write_text("a\n")
    _git(r, "add", "a.txt")
    _git(r, "commit", "-q", "-m", "base")
    return r


def _branch_commit(r, name, path):
    _git(r, "checkout", "-q", "-b", name, "main")
    (r / path).write_text(name + "\n")
    _git(r, "add", path)
    _git(r, "commit", "-q", "-m", name)


def test_merges_counts_package_and_sync_apart(tmp_path):
    r = _repo(tmp_path)
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(r), capture_output=True,
                          text=True, check=True).stdout.strip()
    _branch_commit(r, "pkg", "p.txt")
    # main moves, then main into the package branch: a sync merge
    _git(r, "checkout", "-q", "main")
    (r / "m.txt").write_text("m\n")
    _git(r, "add", "m.txt")
    _git(r, "commit", "-q", "-m", "main moves")
    _git(r, "checkout", "-q", "pkg")
    _git(r, "merge", "-q", "--no-edit", "main")
    # the package into main: a package merge
    _git(r, "checkout", "-q", "main")
    _git(r, "merge", "-q", "--no-ff", "-m", "merge: PKG-1 a title (wave 9)", "pkg")
    subjects = ws.merge_subjects(base + "..HEAD", cwd=r)
    assert ws.classify_merges(subjects) == (1, 1)
    assert ws.merges_line(1, 1) == "merges: package 1, sync 1"
    assert ws.classify_merges(["merge: A x (wave 1)", "Merge branch 'main' into w1",
                               "merge: B y (wave 1)"]) == (2, 1)


def test_tokens_sum_output_and_cache(tmp_path):
    d = tmp_path / "subagents"
    (d / "deep").mkdir(parents=True)
    lines = [
        {"type": "assistant", "message": {"usage": {
            "output_tokens": 10, "cache_read_input_tokens": 100,
            "cache_creation_input_tokens": 5, "input_tokens": 7}}},
        {"type": "user", "message": {"content": "x"}},
        {"usage": {"output_tokens": 3, "cache_read_input_tokens": True}},
    ]
    (d / "a.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
    (d / "deep" / "b.jsonl").write_text(json.dumps(
        {"message": {"usage": {"output_tokens": 2, "cache_creation_input_tokens": 1}}}) + "\n")
    (d / "skip.txt").write_text("{}")
    out, cache, n = ws.sum_tokens([d])
    assert (out, cache, n) == (15, 106, 2)
    assert ws.tokens_line(out, cache, n) == "tokens: output 15, cache 106, total 121 (2 transcripts)"
    assert ws.sum_tokens([tmp_path / "missing"]) == (0, 0, 0)


def test_scope_refuses_an_unowned_shared_registry(tmp_path):
    owned = {"server/al/x.py", "tests/test_x.py"}
    refused, strays = ws.scope_check(
        ["server/al/x.py", "tests/test_security_surface.py", "web/y.js"], owned)
    assert refused == ["tests/test_security_surface.py"]
    assert strays == ["web/y.js"]
    # owning the registry makes it fine
    assert ws.scope_check(["tests/test_security_surface.py"],
                          owned | {"tests/test_security_surface.py"}) == ([], [])
    # packages.json lookup: files plus new_files
    pj = tmp_path / "packages.json"
    pj.write_text(json.dumps({"packages": [
        {"id": "P-1", "files": ["a.py"], "new_files": ["tests/test_a.py"]}]}))
    assert ws.package_files("P-1", pj) == {"a.py", "tests/test_a.py"}


def test_every_listed_registry_exists():
    for path in ws.SHARED_REGISTRIES:
        assert (ws.ROOT / path).is_file(), path


def test_scope_cli_on_the_real_plan():
    # an unknown id is exit 2; the plan file parses
    assert ws.main(["scope", "ZZQ-NOT-A-PACKAGE", "HEAD..HEAD"]) == 2
