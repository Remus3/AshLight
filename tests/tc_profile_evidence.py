"""Evidence for the weight profile (decision 0024 amendment 2026-12-23,
ITEM-PROFILE). Run by hand from the repo root; not a test.

    python tests/tc_profile_evidence.py agree
        how often the hand weights order two lines as Path of Building does,
        from the committed table; needs nothing else
    python tests/tc_profile_evidence.py lines [--mods mods.json] [--moditem ModItem.lua]
        every wording of the cached modifier data that profile.is_offence does
        not count: first those with an offence word, excluded on purpose, then
        those no pattern matches (read these for misses)
    python tests/tc_profile_evidence.py measure OUT.json [--ref build.xml]
        measures again through the optional calc component (LuaJIT, minutes);
        --ref: the PoB XML of the public reference build
        (tests/fixtures/tc_bridge/README.md), which is not ours to commit

The table (tests/fixtures/tc_profile/pob_weights.json) holds, for each build
and slot, PoB v0.26.0's percent DPS per point of each line, and the typical
roll of each line (the median of ModItem.lua's tiers). No build is in it.
"""

import argparse
import itertools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.al.theorycraft import profile  # noqa: E402
from server.al.theorycraft import weights as wm  # noqa: E402

TABLE = ROOT / "tests" / "fixtures" / "tc_profile" / "pob_weights.json"
TIE = 0.5  # percent DPS at a typical roll: closer than this is a tie


def agreement(table):
    """{(basis, held out, lines "all" | "helpful"): (before, after) percent}
    and the same per build. Equal hand weights count half."""
    rolls, total, builds = table["rolls"], {}, {}
    for name, row in table["builds"].items():
        choice = row["choice"]
        tables = [{k.lower(): v for k, v in doc["weights"].items()}
                  for doc in (wm.defaults(), profile.apply(wm.defaults(), choice))]
        keys = [k for k in row["dps"] if profile.is_offence(k) and k in rolls]
        for lines in ("all", "helpful"):
            hits, pairs = [0, 0], 0
            for a, b in itertools.combinations(keys, 2):
                pa, pb = row["dps"][a] * rolls[a], row["dps"][b] * rolls[b]
                if abs(pa - pb) <= TIE or (lines == "helpful" and min(pa, pb) <= TIE):
                    continue
                pairs += 1
                for i, table_ in enumerate(tables):
                    ha, hb = (table_.get(k.lower(), 0) * rolls[k] for k in (a, b))
                    hits[i] += 0.5 if ha == hb else (ha - hb) * (pa - pb) > 0
            builds[(name, lines)] = (hits, pairs)
            sums = total.setdefault((choice["basis"], row["held_out"], lines), [0, 0, 0])
            for i, n in enumerate((*hits, pairs)):
                sums[i] += n

    def percent(hits, pairs):
        return tuple(round(100 * h / max(pairs, 1)) for h in hits)
    return ({k: percent(v[:2], v[2]) for k, v in total.items()},
            {k: percent(*v) for k, v in builds.items()})


def wordings(mods, moditem):
    """The stat keys of an item modifier file and of PoB's ModItem.lua."""
    texts = []
    for m in json.loads(Path(mods).read_text(encoding="utf-8")).values():
        if m.get("text") and m.get("domain") in ("item", "misc", "desecrated", "crafted",
                                                 "flask", "veiled"):
            texts += re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", m["text"]).split("\n")
    for line in Path(moditem).read_text(encoding="utf-8").splitlines():
        found = re.search(r'affix = "[^"]*", (.*?), statOrder', line)
        texts += re.findall(r'"([^"]*)"', found[1]) if found else []
    keys = {wm.stat_key(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\2", t))[0] for t in texts}
    return sorted(k for k in keys if k)


# --- measuring ----------------------------------------------------------------------

_WAND = ("Rarity: MAGIC\nVolatile Wand\n20% increased Cast Speed\n+40 to maximum Mana", "Weapon 1")
_SCEPTRE = ("Rarity: MAGIC\nRattling Sceptre\n+40 to maximum Mana", "Weapon 1")
_BOW = ("Rarity: MAGIC\nRecurve Bow\nAdds 5 to 9 Physical Damage", "Weapon 1")
_MACE = ("Rarity: MAGIC\nSlim Mace\nAdds 5 to 9 Physical Damage", "Weapon 1")
_RING = ("Rarity: MAGIC\nIron Ring\n+20 to maximum Life", "Ring 1")
_SPARK, _BONES = "sorceress_spark", "witch_skeletons"
_ARROW, _SLAM = "ranger_lightning_arrow", "warrior_mace_slam"
# name: (Kindler template, stage, variant, items measured on, main gem swap)
BUILDS = {
    "spark21": (_SPARK, "act1", 0, (_WAND, _RING), None),
    "arc70": (_SPARK, "maps", 1, (_WAND, _RING), None),
    "orb90": (_SPARK, "endgame", 2, (_WAND,), None),
    "arsonist15": (_BONES, "act1", 1, (_SCEPTRE, _RING), None),
    "frostmage70": (_BONES, "maps", 2, (_SCEPTRE,), None),
    "larrow15": (_ARROW, "act1", 0, (_BOW, _RING), None),
    "tornado70": (_ARROW, "maps", 1, (_BOW,), None),
    "mace15": (_SLAM, "act1", 0, (_MACE, _RING), None),
    "boneshatter45": (_SLAM, "act3", 0, (_MACE,), None),
    "H_fireball70": (_SPARK, "maps", 0, (_WAND,), ("Spark", "Fireball")),
    "H_contagion45": (_SPARK, "act3", 0, (_WAND,), ("Spark", "Contagion")),
    "H_gasarrow70": (_ARROW, "maps", 0, (_BOW,), ("Lightning Arrow", "Gas Arrow")),
    "H_rollingslam15": (_SLAM, "act1", 1, (_MACE,), None),
}


def _compose(src, template, stage, variant, swap):
    from server.al.theorycraft import kindler
    t = next(t for t in src["view"]["templates"] if t["id"] == template)
    at = [s["id"] for s in t["stages"]].index(stage)
    xml = kindler.compose_xml(t, at, variant, kindler.tree_ids(src["tree"], t))
    xml = xml.replace("<Spec ", '<Spec treeVersion="1_0" ', 1)
    return xml.replace(f'nameSpec="{swap[0]}"', f'nameSpec="{swap[1]}"') if swap else xml


def measure(keys, ref=None):
    from server.al.theorycraft import bridge, calcwire, delta, kindler, model
    src, index, out = kindler.Sources().inputs(), profile.index(), {}
    todo = [(n, _compose(src, *b[:3], b[4]), b[3]) for n, b in BUILDS.items()]
    if ref:
        todo.append(("ref_iceshot90", Path(ref).read_text(encoding="utf-8"),
                     ("Weapon 1", "Ring 1")))
    link = bridge.Bridge.from_component()
    try:
        calc = calcwire.make_calc(lambda: link)
        for name, xml, items in todo:
            build = model.parse(xml)
            for item in items:
                text, slot = item if isinstance(item, tuple) else (build.equipped(item).text, item)
                dps = {}
                for i in range(0, len(keys), 12):
                    got = delta.mod_weights(calc, build, slot, text, keys[i:i + 12])
                    dps.update({k: v["dps"] for k, v in got["detail"].items()})
                out[f"{name}/{slot}"] = {"held_out": name.startswith("H_"),
                                         "choice": profile.choose(build, index), "dps": dps}
                print(name, slot, len(dps), flush=True)
    finally:
        link.close()
    return out


def main(argv=None):
    from server.al import paths
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("agree")
    lines = sub.add_parser("lines")
    cache = paths.sidecar_dir("Cache")
    lines.add_argument("--mods", default=cache / "gamedata" / "mods.json")
    lines.add_argument("--moditem", default=next(
        iter(sorted((cache / "pob2").glob("*/src/Data/ModItem.lua"))), None))
    run = sub.add_parser("measure")
    run.add_argument("out")
    run.add_argument("--ref")
    args = ap.parse_args(argv)
    if args.mode == "lines":
        keys = wordings(args.mods, args.moditem)
        out = [k for k in keys if not profile.is_offence(k)]
        print(f"{len(keys)} wordings, {len(keys) - len(out)} offence")
        for title, matched in (("excluded", True), ("no offence word", False)):
            some = [k for k in out if bool(profile._OFFENCE.search(k)) is matched]
            print(f"\n{title}: {len(some)}", *some, sep="\n")
        return 0
    table = json.loads(TABLE.read_text(encoding="ascii"))
    if args.mode == "measure":
        keys = sorted({k for b in table["builds"].values() for k in b["dps"]})
        table["builds"] = measure(keys, args.ref)
        Path(args.out).write_text(json.dumps(table, indent=1) + "\n", encoding="ascii",
                                  newline="\n")
    total, builds = agreement(table)
    for (basis, held, kind), (before, after) in sorted(total.items(), key=str):
        print(f"{basis or 'none'}, {'held out' if held else 'sizing'}, {kind}: "
              f"{before}% -> {after}%")
    for (name, kind), (before, after) in builds.items():
        print(f"  {name}, {kind}: {before}% -> {after}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
