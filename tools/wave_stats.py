"""Wave record helpers (Order Nc2607a, MAIN W48 items AL-5, AL-6, AL-7).

Three read-only subcommands the wave orchestrator runs (docs/plan/08
sections 4 and 7):

  merges <base>..<tip>   Count package merges and sync merges apart (AL-5).
                         A package merge is a merge commit whose subject
                         starts "merge: " (08 section 4 step 2); every
                         other merge commit (main into a package branch,
                         main into the integration branch, a loop sync) is
                         a sync merge. Prints
                         "merges: package <p>, sync <s>" for the wave line.
  tokens <path>...       Sum the output and cache tokens of sub-agent
                         transcripts (AL-6): every *.jsonl file under the
                         paths, each line's message.usage output_tokens,
                         cache_read_input_tokens and
                         cache_creation_input_tokens. Prints
                         "tokens: output <o>, cache <c>, total <o+c>"
                         (<n> transcripts) for the wave record.
  scope <ID> <base>..<tip>
                         Refuse a package that touches a shared test
                         registry it does not own (AL-7): the files the
                         diff names against the package's packages.json
                         "files" plus "new_files". A registry path outside
                         that list exits 1 naming it; other strays are
                         listed as warnings (the verifier's file check, 08
                         section 5, stays the judge of those).

Standard library only; reads git and files, writes nothing.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = ROOT / "docs" / "plan" / "packages.json"

# Shared test registries: one test file several packages' rows land in
# (route table, Checks rows, marks lists, layout lists; the Settled list
# lives in CLAUDE.md, an integrator file, so it is not listed here).
# A package may edit one only when its packages.json files name it.
SHARED_REGISTRIES = (
    "tests/test_security_surface.py",
    "tests/test_marks.py",
    "tests/test_test_layout.py",
    "tests/test_structure.py",
    "tests/test_diag_self.py",
    "tests/test_docs_index.py",
    "tests/test_provenance.py",
    "tests/test_a11y.py",
    "tests/test_play_fit.py",
    "app/test/registry.test.js",
)

PACKAGE_PREFIX = "merge: "


def git(*args, cwd=ROOT):
    out = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                         text=True, encoding="utf-8", check=True)
    return out.stdout


def classify_merges(subjects):
    """(package, sync) counts from merge commit subjects."""
    package = sum(1 for s in subjects if s.startswith(PACKAGE_PREFIX))
    return package, len(subjects) - package


def merge_subjects(rev_range, cwd=ROOT):
    return [s for s in git("log", "--merges", "--format=%s", rev_range, cwd=cwd).splitlines()
            if s.strip()]


def merges_line(package, sync):
    return f"merges: package {package}, sync {sync}"


def _usage_tokens(obj):
    """(output, cache) tokens of one transcript line object."""
    if not isinstance(obj, dict):
        return 0, 0
    msg = obj.get("message")
    usage = msg.get("usage") if isinstance(msg, dict) else obj.get("usage")
    if not isinstance(usage, dict):
        return 0, 0

    def num(key):
        v = usage.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and v > 0 else 0
    return num("output_tokens"), num("cache_read_input_tokens") + num(
        "cache_creation_input_tokens")


def transcript_files(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.jsonl")))
        elif p.is_file():
            files.append(p)
    return files


def sum_tokens(paths):
    """(output, cache, transcripts) over every transcript under paths; a
    line that is not JSON is skipped."""
    out = cache = 0
    files = transcript_files(paths)
    for f in files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o, c = _usage_tokens(json.loads(line))
                except ValueError:
                    continue
                out += o
                cache += c
    return out, cache, len(files)


def tokens_line(out, cache, n):
    return f"tokens: output {out}, cache {cache}, total {out + cache} ({n} transcripts)"


def package_files(pkg_id, packages_path=PACKAGES):
    doc = json.loads(Path(packages_path).read_text(encoding="utf-8"))
    for p in doc.get("packages", []):
        if p.get("id") == pkg_id:
            return set(p.get("files", [])) | set(p.get("new_files", []))
    raise KeyError(pkg_id)


def scope_check(changed, owned, registries=SHARED_REGISTRIES):
    """(refused registry paths, other strays), both sorted."""
    strays = sorted(set(changed) - set(owned))
    refused = [p for p in strays if p in registries]
    return refused, [p for p in strays if p not in registries]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wave_stats.py", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("merges")
    m.add_argument("range")
    t = sub.add_parser("tokens")
    t.add_argument("paths", nargs="+")
    s = sub.add_parser("scope")
    s.add_argument("id")
    s.add_argument("range")
    s.add_argument("--packages", default=str(PACKAGES))
    a = ap.parse_args(argv)
    if a.cmd == "merges":
        print(merges_line(*classify_merges(merge_subjects(a.range))))
        return 0
    if a.cmd == "tokens":
        print(tokens_line(*sum_tokens(a.paths)))
        return 0
    try:
        owned = package_files(a.id, a.packages)
    except KeyError:
        print(f"scope: unknown package {a.id}")
        return 2
    changed = [p for p in git("diff", "--name-only", a.range).splitlines() if p.strip()]
    refused, strays = scope_check(changed, owned)
    for p in strays:
        print(f"scope: warning {a.id} touches {p} outside its files")
    for p in refused:
        print(f"scope: REFUSED {a.id} touches shared test registry {p} it does not own")
    if refused:
        return 1
    print(f"scope: ok {a.id} ({len(changed)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
