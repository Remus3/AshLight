"""LOG-SHAPE-20261130: the twenty-six masked shapes the watch ledger
confirmed on 2026-11-30 (ops/runtime/watch/live1_report.json, new_shapes).

Twenty-four of them were already worked by LOG-SHAPE-20261121 to
LOG-SHAPE-20261129 (fixtures tests/fixtures/client_log_shape_2026112*.txt,
notes in their test files); REPEATS below checks they are still covered
there. The two new shapes get stand-in fixture lines in
tests/fixtures/client_log_shape_20261130.txt that mask to exactly the
reported shapes (the ledger stores only masked shapes, never the raw
line). Both stay unparsed: neither carries a fact an AshLight surface
shows, and the mask hides their content words, so there is no verified
wording to anchor a pattern on. The one-line notes are NOTES below.
"""

from pathlib import Path

from server.al import logshapes, parser

HERE = Path(__file__).parent / "fixtures"
FIXTURE = HERE / "client_log_shape_20261130.txt"
PREV_FIXTURES = (HERE / "client_log_shape_20261121.txt",
                 HERE / "client_log_shape_20261122.txt",
                 HERE / "client_log_shape_20261123.txt",
                 HERE / "client_log_shape_20261129.txt")

# Shapes of this report already worked (with a fixture and a note) by an
# earlier LOG-SHAPE row.
REPEATS = (
    ("sys", "error: failed to <w> instance <w>: the <w> of the <w> <w>."),
    ("sys", "failed to <w> item: item cannot be <w>."),
    ("sys", "failed to <w> item: item has no <w> for more <w>."),
    ("sys", "failed to <w> item: item cannot <w> to the <w> item."),
    ("plain", "[item <w>] <w> online <w>"),
    ("plain", "<w> to <w>() after level generation was <w>"),
    ("plain", "[<w> <w>] (the <w>) <w> <n> <w>"),
    ("plain", "[<w> <w>] (<w> of the <w>) <w> <n> <w>"),
    ("sys", "<w> the <w>?"),
    ("plain", "<w> to <w> a <w> with <n> <w>!"),
    ("plain", "[<w> <w>] (<w>) <w> <n> <w>"),
    ("plain", "[<w> <w>] (<w> <w>) <w> <n> <w>"),
    ("sys", "failed to <w> item: <w> is not <w>."),
    ("sys", "<n> items <w>"),
    ("plain", "[<w> request] <w> to request <w>"),
    ("plain", "connected to <host> in <w>."),
    ("plain", "<w> instance <w> from <w> server"),
    ("plain", "<w> to instance server was <w>"),
    ("plain", "<w> instance <w> <n>"),
    ("plain", "<w> <n>"),
    ("plain", "<w> to <w> to <w>, but <w> a <w> on the <w>; <w> <n>"),
    ("plain", "[<w> <w>] (the <w> <w>) <w> <n> <w>"),
    ("plain", "[item <w>] <w> to <w> online <w>"),
    ("plain", "<w>"),
)

# (kind, reported shape) -> one-line note on why it stays unparsed.
NOTES = {
    ("plain", "<w> found for <w>, but no <w> was found on <w> to <w>."):
        "client-side lookup diagnostic with every content word masked; no "
        "verified wording or surface, stays unparsed",
    ("plain", "[<w> <w>] <w> at <n>"):
        "tagged client debug counter line, content words masked; no "
        "verified wording or surface, stays unparsed",
}

KIND_OF = {"plain": logshapes.KIND_PLAIN, "system": logshapes.KIND_SYSTEM}


def _lines(path=FIXTURE):
    return [ln for ln in path.read_text(encoding="ascii").splitlines() if ln]


def _shapes(path=FIXTURE, strict=True):
    out = []
    for line in _lines(path):
        ev = parser.parse_line(line)
        cls, detail = logshapes.classify(line, ev)
        if not strict and cls not in KIND_OF:
            continue  # the earlier fixtures also hold parsed event lines
        assert cls in KIND_OF, (cls, line)
        out.append((KIND_OF[cls], logshapes.mask(detail)))
    return out


def test_every_new_shape_has_a_fixture_line():
    assert sorted(_shapes()) == sorted(NOTES)


def test_repeats_are_covered_by_the_previous_rows():
    seen = set()
    for path in PREV_FIXTURES:
        seen.update(_shapes(path, strict=False))
    for shape in REPEATS:
        assert shape in seen, shape
    assert not set(REPEATS) & set(NOTES)
    assert len(set(REPEATS)) + len(NOTES) == 26


def test_every_note_is_one_short_ascii_line():
    for (_, shape), note in NOTES.items():
        assert logshapes.is_safe_shape(shape)
        assert note.isascii() and "\n" not in note and 0 < len(note) <= 120


def test_shapes_stay_unparsed():
    for line in _lines():
        ev = parser.parse_line(line)
        if ev is not None:
            assert ev["type"] == "unknown_system_line", line


def test_no_shape_trips_the_drift_counter():
    drift = logshapes.Drift()
    for line in _lines():
        assert not drift.observe(line, parser.parse_line(line)), line


def test_ledger_confirms_each_shape():
    led = logshapes.Ledger()
    for now in (0, logshapes.CONFIRM_S):
        for line in _lines():
            led.observe(line, parser.parse_line(line), now=now)
    assert set(led.confirmed()) == set(NOTES)
