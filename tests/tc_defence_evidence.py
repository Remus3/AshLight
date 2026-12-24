"""Evidence for DEFENCE-UNUSED (decision 0024 amendment 2026-12-24): may the
calc-off item check ignore a defence the loaded build does not use? Used by
tests/test_item_judge.py; the rule itself is in no product code.

The table (tests/fixtures/tc_defence/pob_swaps.json) holds the constructed
items, and for each build Path of Building's defence totals, the defences its
gear prints, and [DPS, EHP] with each item in its slot. No build is in it:
the reference build is a player's public export, not ours to commit.

    python tests/tc_defence_evidence.py OUT.json --ref build.xml
        measures again through the optional calc component (about 7 minutes);
        --ref: the PoB XML of the reference build
        (tests/fixtures/tc_bridge/README.md)
"""

import argparse
import contextlib
import functools
import itertools
import json
import re
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al.theorycraft import delta, model, printed  # noqa: E402
from server.al.theorycraft import evaluate as ev  # noqa: E402

TABLE = ROOT / "tests" / "fixtures" / "tc_defence" / "pob_swaps.json"
SLOTS = {"Helmet": ("helmet", "Helmets"), "Body Armour": ("body", "Body Armours"),
         "Gloves": ("gloves", "Gloves"), "Boots": ("boots", "Boots")}
TOTALS = {"armour": "Armour", "evasion": "Evasion", "es": "EnergyShield"}
PRINTS = {"armour": "Armour", "evasion": "Evasion Rating", "es": "Energy Shield"}
LIFE, INCREASED = (40, 80), (0, 80)
OPPOSITE = {ev.UPGRADE: ev.DOWNGRADE, ev.DOWNGRADE: ev.UPGRADE}
# lines added to the reference build's amulet, as a unique or an anoint
# gives them: each turns one defence into something else
VARIANTS = {
    "reference": None,
    "iron_reflexes": "Iron Reflexes",
    "eldritch_battery": "Eldritch Battery",
    "chaos_inoculation": "Chaos Inoculation",
    "ruinic_helm": "Allocates Ruinic Helm",
    "leather_bound_gauntlets": "Allocates Leather Bound Gauntlets",
}


# --- the rule under test --------------------------------------------------------

def unused(row, rule):
    """The defences a build "does not use". "total": Path of Building's total
    is 0. "gear": no armour piece of the build prints it."""
    if rule == "total":
        return frozenset(d for d in TOTALS if not row["totals"][d])
    return frozenset(TOTALS) - set(row["gear"])


@contextlib.contextmanager
def ignoring(names):
    """The item check with the printed defences `names` read as 0."""
    real = printed.defences

    def defences(parsed):
        got = real(parsed)
        return got and {k: 0 if k in names else v for k, v in got.items()}
    with mock.patch.object(printed, "defences", defences):
        yield


def item_text(item):
    """The game's own text shape of a constructed item (a table row)."""
    slot, base, numbers, life, increased = item
    names = [PRINTS[d] for d in PRINTS if d in numbers]
    mods = ["+%d to maximum Life" % life]
    if increased:
        mods.append("%d%% increased %s" % (
            increased, names[0] if len(names) == 1
            else " and ".join(n.replace(" Rating", "") for n in names)))
    return "\n--------\n".join((
        "Item Class: %s\nRarity: Rare\nTest Piece\n%s" % (SLOTS[slot][1], base),
        "\n".join(["Quality: +20% (augmented)"]
                  + ["%s: %d (augmented)" % (PRINTS[d], numbers[d]) for d in PRINTS if d in numbers]),
        "Item Level: 80", "\n".join(mods))) + "\n"


@functools.lru_cache(maxsize=None)
def judge(new, old, slot, ignored=frozenset()):
    """(verdict, reason) of the check with the calc off and `old` worn."""
    held = model.Item(id=0, text=old, rarity="RARE", name="Test Piece", base="")

    class Worn:
        @staticmethod
        def worn(s):
            return held if s == slot else None

        @staticmethod
        def complete(_slot):
            return True
    with ignoring(ignored):
        r = ev.evaluate(new, None, slot=slot, baseline=Worn())
    return r["verdict"], r["reason"]


def pob_verdict(new, old):
    """What the check says with the calc on, from two swaps' [DPS, EHP]."""
    return delta.verdict(round(delta.combined(
        {k: delta.pct(o, n) for k, n, o in zip(delta.OUTPUTS, new, old)}), 4))


def compare(table, name, rule):
    """Counts of one build, and the pairs the rule contradicts Path of
    Building on: [(new item, old item, the rule's verdict)]. Only pairs that
    read "Can't tell" for their defences today can change; a contradiction
    is a verdict of the rule that is the opposite of PoB's."""
    row, items = table["builds"][name], table["items"]
    drop = unused(row, rule)
    count = dict.fromkeys(("pairs", "trades", "settled", "agree", "about_same", "contradicted"), 0)
    bad = []
    for i, j in itertools.permutations(range(len(items)), 2):
        slot = items[i][0]
        if items[j][0] != slot:
            continue
        count["pairs"] += 1
        a, b = item_text(items[i]), item_text(items[j])
        if judge(a, b, slot) != (ev.UNSURE, "defence_conflict"):
            continue
        count["trades"] += 1
        said = judge(a, b, slot, drop)[0]
        if said == ev.UNSURE:
            continue
        count["settled"] += 1
        pob = pob_verdict(row["swaps"][i], row["swaps"][j])
        if said == pob:
            count["agree"] += 1
        elif OPPOSITE.get(said) == pob:
            count["contradicted"] += 1
            bad.append((items[i], items[j], said))
        else:  # one of the two says "about the same"
            count["about_same"] += 1
    return count, bad


# --- measuring ------------------------------------------------------------------

def items(src):
    """The constructed items: per slot the strongest base of each defence
    kind, read from PoB's own base files, with each life and defence roll at
    20 percent quality."""
    out = []
    for slot, (stem, _cls) in SLOTS.items():
        best = {}
        text = (src / "Data" / "Bases" / (stem + ".lua")).read_text(encoding="utf-8")
        for key, body in re.findall(r'itemBases\["([^"]+)"\] = \{(.*?)\n\}', text, re.S):
            name = re.search(r'\bname = "([^"]+)"', body)
            armour = re.search(r"armour = \{([^}]*)\}", body)
            if not name or not armour or "Unique" in key or "hidden = true" in body:
                continue
            got = dict(re.findall(r"(\w+) = ([\d.]+)", armour[1]))
            nums = {d: int(got[k]) for d, k in TOTALS.items() if k in got}
            if nums and len(nums) < 3 and "Ward" not in got:
                kind = tuple(nums)
                if kind not in best or sum(nums.values()) > sum(best[kind][1].values()):
                    best[kind] = (name[1], nums)
        for kind in sorted(best):
            base, nums = best[kind]
            for life, inc in itertools.product(LIFE, INCREASED):
                shown = {d: round(n * (100 + inc) / 100 * 1.2) for d, n in nums.items()}
                out.append([slot, base, shown, life, inc])
    return out


def with_amulet_line(xml, line):
    """The build with one more line on its amulet."""
    if line is None:
        return xml
    text = model.parse(xml).equipped("Amulet").text.rstrip()
    at = xml.index(text) + len(text)
    return xml[:at] + "\n" + line + xml[at:]


def measure(link, xml, rows, name):
    """(totals, gear, [[DPS, EHP] of each of `rows`]) of one of VARIANTS."""
    from server.al.theorycraft import calcwire
    calc = calcwire.make_calc(lambda: link)
    build = model.parse(with_amulet_line(xml, VARIANTS[name]))
    raw = calc.raw(build, list(TOTALS.values()))
    gear = "\n".join(build.equipped(s).text for s in SLOTS)
    prints = [d for d, word in (("armour", "Armour"), ("evasion", "Evasion"),
                                ("es", "Energy Shield"))
              if re.search(r"(?m)^\s*%s: [1-9]" % word, gear)]
    swaps = []
    for item in rows:
        slot, _base, shown = item[:3]
        got = delta.outputs(calc, build, {slot: item_text(item)})
        on = link.outputs(keys=[k + "On" + slot for k in TOTALS.values()])
        for d, k in TOTALS.items():  # PoB gives the item the numbers we print
            seen = on.get(k + "On" + slot) or 0
            assert abs(seen - shown.get(d, 0)) <= 1, (item, d, seen)
        swaps.append([round(got["dps"], 1), round(got["ehp"], 1)])
    return {d: raw[k] for d, k in TOTALS.items()}, prints, swaps


def dumps(table):
    """The table as JSON, one item and one swap a line."""
    def lines(rows):
        return "[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]"
    builds = ",\n".join('%s: {"totals": %s, "gear": %s, "swaps": %s}' % (
        json.dumps(n), json.dumps(b["totals"]), json.dumps(b["gear"]), lines(b["swaps"]))
        for n, b in table["builds"].items())
    return '{"pob": %s,\n"items": %s,\n"builds": {\n%s\n}}\n' % (
        json.dumps(table["pob"]), lines(table["items"]), builds)


def load():
    return json.loads(TABLE.read_text(encoding="ascii"))


def main(argv=None):
    from server.al import paths
    from server.al.theorycraft import bridge, pobtext
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--ref", required=True)
    args = ap.parse_args(argv)
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    rows = items(Path(pobtext.checkout_root(pins)) / "src")
    xml = Path(args.ref).read_text(encoding="utf-8")
    table = {"pob": pins["pob2"]["tag"], "items": rows, "builds": {}}
    link = bridge.Bridge.from_component()
    try:
        for name in VARIANTS:
            totals, gear, swaps = measure(link, xml, rows, name)
            table["builds"][name] = {"totals": totals, "gear": gear, "swaps": swaps}
            print(name, *(compare(table, name, rule)[0] for rule in ("total", "gear")),
                  flush=True)
    finally:
        link.close()
    Path(args.out).write_text(dumps(table), encoding="ascii", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
