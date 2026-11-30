"""FEATURE-VERIFY-CLOSE (decision 0102): docs/ops/feature-verify/README.md
folds the ten FEATURE-VERIFY records into one line per area (PASS count,
FAIL count, fix row ids), and every fix row it names is filed.

The counts are re-read from each record: a feature line is a '- ' item of
the record whose first ': PASS' / ': FAIL' gives its verdict ('- FIX-FV'
items are fix row notes, not features).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FV_DIR = ROOT / "docs" / "ops" / "feature-verify"
README = FV_DIR / "README.md"
NEW_DIR = ROOT / "docs" / "roadmap" / "new"
ROADMAP = ROOT / "ROADMAP.md"
ARCHIVE_DIR = ROOT / "docs" / "roadmap" / "archive"

AREAS = (
    "FV-LOG-HUD", "FV-OVERLAY", "FV-ITEM-PRICE", "FV-CALC", "FV-KINDLER",
    "FV-PROGRESSION", "FV-DOWNLOADS", "FV-UPDATE-INSTALL", "FV-DASHBOARD",
    "FV-CHECKS",
)
LINE = re.compile(
    r"^- (FV-[A-Z-]+) \(.*\): PASS (\d+), FAIL (\d+), fix rows: (.+)$")
FIX_ID = re.compile(r"FIX-FV-[A-Z-]+-\d+")
VERDICT = re.compile(r":\s*(PASS|FAIL)\b")


def _text(path):
    return path.read_text(encoding="utf-8")


def _filed(row_id):
    """A fix row is filed while its row file waits in docs/roadmap/new, and
    stays filed once the session fold moves it into ROADMAP.md or an archive
    month file (the fold removes the row file)."""
    if (NEW_DIR / (row_id + ".md")).is_file():
        return True
    row = re.compile(r"^- \[[ x]\] " + re.escape(row_id) + r"(?![-\w])", re.M)
    texts = [_text(ROADMAP)] + [_text(p) for p in sorted(ARCHIVE_DIR.glob("*.md"))]
    return any(row.search(t) for t in texts)


def _area_lines():
    out = {}
    for line in _text(README).splitlines():
        m = LINE.match(line)
        if m:
            assert m.group(1) not in out, "area listed twice: " + m.group(1)
            out[m.group(1)] = (int(m.group(2)), int(m.group(3)),
                               m.group(4))
    return out


def _record_counts(area):
    passed = failed = 0
    for item in re.split(r"\n(?=- )", _text(FV_DIR / (area + ".md"))):
        if not item.startswith("- "):
            continue
        item = " ".join(item.split())
        if item.startswith("- FIX-FV"):
            continue
        m = VERDICT.search(item)
        if m is None:
            continue
        if m.group(1) == "PASS":
            passed += 1
        else:
            failed += 1
    return passed, failed


def test_readme_lists_all_ten_areas():
    lines = _area_lines()
    assert sorted(lines) == sorted(AREAS)


def test_counts_match_each_record():
    lines = _area_lines()
    for area in AREAS:
        passed, failed, _fixes = lines[area]
        assert (passed, failed) == _record_counts(area), area


def test_every_fail_has_a_fix_row_of_its_area():
    for area, (_p, failed, fixes) in _area_lines().items():
        ids = FIX_ID.findall(fixes)
        if failed:
            prefix = "FIX-" + area + "-"
            assert any(i.startswith(prefix) for i in ids), area
        else:
            assert ids or fixes == "none", area


def test_every_named_fix_row_is_filed():
    named = set(FIX_ID.findall(_text(README)))
    assert named
    for row_id in sorted(named):
        assert _filed(row_id), row_id


def test_every_filed_fv_fix_row_is_named():
    named = set(FIX_ID.findall(_text(README)))
    filed = {p.stem for p in NEW_DIR.glob("FIX-FV-*.md")}
    assert filed <= named, sorted(filed - named)


def test_every_record_fix_row_is_in_the_readme():
    lines = _area_lines()
    for area in AREAS:
        in_record = set(FIX_ID.findall(_text(FV_DIR / (area + ".md"))))
        assert in_record <= set(FIX_ID.findall(lines[area][2])), area
