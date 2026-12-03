# 0031 - Loot filter snippet as a download only (UTIL-FILTER)

Date: 2026-11-17. Lane AREA-UTIL batch 5. Records the adjudicator ruling
of research 0022 section 3 as built. Inputs: CLAUDE.md "Game ToS floor",
decision 0014 (player-click delivery), research 0022, ROADMAP UTIL-FILTER.

## Decision

- `server/al/theorycraft/lootfilter.py` generates an AshLight-original
  `ashlight.filter`: comments (what it is, the not-affiliated notice, the
  one-line `Import "ashlight.filter" Optional` the player adds) and one
  Show block that highlights rare drops of the item bases the loaded build
  wears. GGG's documented filter syntax only; no text from another filter.
- `GET /api/filter` (token, Host and Origin checks as every API call)
  answers with the text as an attachment. The core writes no file.
- The dashboard's "Download ashlight.filter" button fetches it on the
  player's click and hands it to the browser as a download; the player
  chooses where to save it and adds the Import line themselves.
- AshLight never writes into the game's documents folder or any game
  folder (tests/test_lootfilter.py, tests/test_audit_buildfile.py).
- Not built yet (row UTIL-FILTER-2): price tiers from the cached
  poe.ninja rates and the optional merge into a filter the player hands
  over through the browser file input.

## Alternatives

- Write or refresh the file in the game's filter folder: rejected by the
  adjudicator (game-file modification, GGG's "interact with the game or its
  files" ban).
- Account Item Filters API upload: documented, but OAuth only; blocked on
  TC-OAUTH-REG.
- No feature: fallback only.

## Why

No game-file write, no input to the game; delivery is the player's click,
like the Copy-code clipboard write (decision 0014); the input (the loaded
build) is already local.

## Reverses if

GGG states in writing that filter tools may not be offered or that a
generated filter counts as game-file modification; the operator orders a
filter-folder write in writing; GGG documents such a write as allowed;
the OAuth client exists (then the API upload is added).

## Note 2026-12-02: palette (UTIL-FILTER-CVD, research 0071 section 5 gap 9)

A note, not a change to the download rule above: it records how the
snippet's colours are chosen.

Decision: the snippet's colours are one authored palette,
lootfilter.PALETTE, with three roles: top value (border 240 100 20,
Orange beam, Orange Star icon), worth picking up (border 255 255 255,
White beam, White Circle icon) and the build's own bases (border
80 170 255, Blue beam, Blue Diamond icon). Every block also sets
SetBackgroundColor 0 0 0 240 (LABEL_BACKGROUND), so the border contrast is
measured against a known label, not the game's default.
tests/test_lootfilter_cvd.py proves every pair of borders at least
CIEDE2000 20 apart in normal vision and under protanopia, deuteranopia and
tritanopia simulation (Machado, Oliveira and Fernandes 2009, severity
1.0), and every border at or over the non-text floor of
docs/design/0001-design-system.md section 5.2 (3:1) against that
background over a white scene. Measured 2026-12-02: the closest pair is
CIEDE2000 29.3 (build / pick under protanopia), the lowest contrast 5.97:1
(top); build 7.79:1, pick 19.17:1. The beam words and icon shapes differ
per role, so colour is never the only cue. It is the default; no setting.
The label text keeps the game's own rarity colour (no SetTextColor): that
colour is the player's rarity cue, its value is not documented, and at
font size 40 or 45 it is large text, so its pair against the fixed
background is left unmeasured here (design review S3, recorded, not
fixed).

Alternatives: keep red / white / amber (the old top and build borders are
only CIEDE2000 16 apart under deuteranopia, under the bar); keep red for
top with a blue build colour (red beams and red-orange both fall on the
red-green axis these players lose); a colour-blind switch in Settings
(more clicks for the players who need it; the palette works for everyone).

Why: orange against sky blue keeps the blue-yellow axis red-green colour
blindness leaves intact, and white differs from both by lightness, which
tritanopia leaves intact; a fixed background turns the contrast floor into
a test instead of an assumption about the game's default label.

Reverses if: a player reports two roles look alike in play, GGG changes
the label background or the beam colour words, or the design system's
non-text floor changes.
