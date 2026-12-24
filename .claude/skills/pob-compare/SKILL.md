---
name: pob-compare
description: Check an AshLight item verdict or build number against Path of Building itself - the app's own swap beside an independent load of the edited build XML. Use when a DPS, EHP or upgrade number looks wrong, or a theorycraft change needs live proof.
---

```bash
python .claude/skills/pob-compare/compare.py --build <build.xml or share code file> --item <copied item text file> [--slot "Ring 1"] [--empty "Weapon 2"]
```

For each slot the item fits, it prints the build's own numbers, the app's
numbers with the item in (`delta.item_delta` through the bridge), and the same
item written into the build's XML and loaded by PoB as a file. `AGREE` means
the app's swap path is right, so a verdict that still looks wrong comes from
the build or the scoring. On `DIFF`, check quality first: the app's path
scores a weapon or armour below 20% quality as if it had 20% (PoB's own rule
for pasted items, decision 0093) and the XML path does not. Add
`Quality: +20% (augmented)` to the item text and run it again; a `DIFF` that
remains is a fault in the swap path. Use `--empty "Weapon 2"` for a two-handed
weapon.

- No `--item` prints the build's numbers only.
- Reference build: `Cache/tc_bridge/pobbin_*.xml` under the AL sidecar, the one
  the GUI reference numbers are for.
- It needs the optional calc component and stops with the reason when that is
  missing. It waits while an AshLight suite holds the gate (exit 3: it stayed
  busy), then starts one confined luajit process and closes it.
- A new number that must stay right belongs in a live test
  (`tests/test_math_e2e_live.py`, helpers in `tests/tc_live_util.py`), not only
  in this output.
