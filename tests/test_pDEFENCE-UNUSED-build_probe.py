"""DEFENCE-UNUSED (decision 0024 amendment 2026-12-24): the evidence helper's
own parts. No Path of Building process; the counts are in
tests/test_item_judge.py."""

import tc_defence_evidence as de
from judge_fixtures import build, planned
from server.al.theorycraft import item as item_parser
from server.al.theorycraft import model, printed


def test_the_recorded_table_is_whole_and_written_as_measured():
    table = de.load()
    assert de.TABLE.read_text(encoding="ascii") == de.dumps(table)
    assert set(table["builds"]) == set(de.VARIANTS)
    for slot in de.SLOTS:
        assert sum(i[0] == slot for i in table["items"]) == 24
    for row in table["builds"].values():
        assert len(row["swaps"]) == len(table["items"])
        assert all(dps > 0 and ehp > 0 for dps, ehp in row["swaps"])


def test_each_item_prints_its_recorded_numbers():
    for row in de.load()["items"]:
        parsed = item_parser.parse(de.item_text(row))
        want = {d: row[2].get(d, 0) for d in de.TOTALS}
        assert printed.defences(parsed) == want and parsed.quality == 20
        with de.ignoring({"armour"}):
            assert printed.defences(parsed) == dict(want, armour=0)
        assert printed.defences(parsed) == want


def test_a_variant_adds_one_line_to_the_amulet_only():
    b = build(90, Amulet=planned("Example Amulet", "+10 to maximum Life"),
              Gloves=planned("Example Gloves", "+20 to maximum Life"))
    assert de.with_amulet_line(b.raw_xml, None) == b.raw_xml
    got = model.parse(de.with_amulet_line(b.raw_xml, "Iron Reflexes"))
    assert got.equipped("Amulet").text.splitlines()[-1] == "Iron Reflexes"
    assert got.equipped("Gloves").text == b.equipped("Gloves").text
