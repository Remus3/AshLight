#!/usr/bin/env python3
"""One item in one build, two ways: the app's swap and PoB loading edited XML.

    compare.py --build FILE [--item FILE] [--slot NAME ...] [--empty NAME ...]

Waits while an AshLight suite holds the gate. Exit 0 = every slot agrees (or
no item), 1 = a slot differs, 2 = cannot run, 3 = the gate stayed busy.
"""

import argparse
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.dont_write_bytecode = True
sys.path[:0] = [str(ROOT), str(ROOT / ".claude/skills/package")]

import quiet  # noqa: E402
from server.al.theorycraft import bridge, calcwire, codec, delta, evaluate, model  # noqa: E402

ITEM_ID = 9001  # above any id a PoB export uses


def with_items(xml, gear):
    """xml with gear {slot: item text or None (emptied)} in its active item set."""
    block = re.search(r"<Items\b.*?</Items>", xml, re.S)
    if not block:
        raise ValueError("the build has no <Items> block to edit")
    old = block[0]
    active = re.search(r'<Items\b[^>]*\bactiveItemSet="(\d+)"', old)
    sets = list(re.finditer(r"<ItemSet\b[^>]*>.*?</ItemSet>", old, re.S))
    chosen = [s for s in sets if active and re.search(rf'\bid="{active[1]}"', s[0][:200])]
    if not chosen:
        raise ValueError("the build has no active <ItemSet> with content")
    body = chosen[0][0]
    items = ""
    for i, (slot, text) in enumerate(gear.items()):
        body = re.sub(rf'<Slot\b[^>]*\bname="{re.escape(slot)}"[^>]*/>', "", body)
        ref = ITEM_ID + i if text else 0
        body = body.replace("</ItemSet>", f'<Slot name="{slot}" itemId="{ref}"/></ItemSet>')
        if text:
            items += f'<Item id="{ref}">\n{html.escape(text, quote=False)}\n</Item>'
    new = old[:chosen[0].start()] + body + old[chosen[0].end():]
    new = new.replace("<ItemSet", items + "<ItemSet", 1)
    return xml[:block.start()] + new + xml[block.end():]


def show(o):
    return f"dps {o['dps']:.1f} ehp {o['ehp']:.1f}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True, type=Path)
    ap.add_argument("--item", type=Path)
    ap.add_argument("--slot", action="append")
    ap.add_argument("--empty", action="append", default=[])
    ns = ap.parse_args(argv)
    raw = ns.build.read_text(encoding="utf-8").strip()
    build = model.parse(raw if raw.startswith("<") else codec.decode(raw))
    if not quiet.enter():
        return 3
    try:
        pob = bridge.Bridge.from_component()
    except bridge.BridgeUnavailable as exc:
        print(f"compare: {exc}", file=sys.stderr)
        return 2
    differ = 0
    try:
        calc = calcwire.make_calc(lambda: pob)
        base = delta.outputs(calc, build)
        print(f"build: {build.class_name} level {build.level}: {show(base)}")
        if not ns.item:
            return 0
        text = ns.item.read_text(encoding="utf-8").strip()
        slots = ns.slot or evaluate.slots_for_build(text, build)
        if not slots:
            print("compare: this item class fits no gear slot", file=sys.stderr)
            return 2
        for slot in slots:
            d = delta.item_delta(calc, build, slot, text, base=base)
            app = {k: d[k]["new"] for k in ("dps", "ehp")}
            edited = with_items(build.raw_xml, {slot: text, **dict.fromkeys(ns.empty)})
            own = calcwire.map_outputs(calc.load_read(edited, list(calcwire.OUTPUT_KEYS))[0])
            same = all(abs(app[k] - own[k]) <= max(0.1, 0.001 * abs(own[k])) for k in app)
            differ += not same
            print(f"{slot}: {'AGREE' if same else 'DIFF'} | app {show(app)} "
                  f"({delta.verdict(d['score_delta'])}) | PoB from the XML {show(own)}")
    except (delta.CalcError, bridge.BridgeError, ValueError) as exc:
        print(f"compare: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    finally:
        pob.close()
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
