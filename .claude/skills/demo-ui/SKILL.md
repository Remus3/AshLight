---
name: demo-ui
description: See an AshLight dashboard or overlay change on screen - start an isolated demo core, optionally press an item, and take screenshots at several window sizes. Use to check any change under web/, app/overlay/ or player text before calling it done.
---

```bash
python .claude/skills/demo-ui/look.py --out <scratch>/shots                          # Play tab at 3 sizes
python .claude/skills/demo-ui/look.py --out <scratch>/shots --tab build --size 1024x700 --scheme light
python .claude/skills/demo-ui/look.py --out <scratch>/shots --item <file> --gamedata  # after one item press
```

It starts its own demo core (decision 0049: never the live core, log or
config), saves one PNG per size through `app/test/cdp/capture.mjs`, prints the
Play text the core sent, and stops the core. It waits while an AshLight suite
holds the gate (Chrome beside it breaks its time limits) and runs at low
priority; exit 3 means the gate stayed busy. `--item` is a text file holding
one copied item. `--gamedata` gives the demo core a copy of the cached game
data, which item names, gems and price types need. `--fixture <dir>` uses
another log: a folder with `ashlight-demo.json` (`{"ashlight_demo": 1}`) and a
`Client.txt`, which `tools/synth_client.py` can write.

Open the PNGs with Read; a passing script only means that they were taken.

Run these two through the same wait, `python .claude/skills/package/quiet.py --`
in front of the command:

- Every tab, both themes and the overlay: `python tools/shots.py render --out <scratch>/all`
  (about 20 images). Never point it at `docs/shots` unless the change is meant
  to refresh the README images.
- Every Play region at every cockpit size, measured:
  `python -m pytest -q tests/test_play_fit.py`.
