# 0116 - Gem and socket parity with the in-game look (GEM-SOCKET-SHAPES, GEM-POPOVER-GAPS)

Date: 2026-12-12. Adjudicator ruling 2026-12-12, taken now under the
operator's standing order for self-adjudication and autonomy (FLEET item
1; decision 0113). The operator asked for UI parity with the in-game
look. Amends decision 0083 (the 2026-11-28 amendment point 4) and
docs/design/0001-design-system.md. Rows: GEM-SOCKET-SHAPES,
GEM-POPOVER-GAPS.

## Decision

1. Sockets are drawn as AshLight's own shapes (circle, diamond), coloured
   by gem type from the cached gem_tags / gem_details (DATA-GEMS-SNAP);
   colour only reinforces shape (design 0001 C4). Links are drawn as
   lines between sockets.
2. Gems show by name, with no icon: decision 0083 has no permitted icon
   source (a DDS path, not a shown image), and GGG art is barred by the
   ToS floor.
3. The popover gaps of decision 0083 (amendment 2026-11-28 point 4:
   quality lines, attack speed multipliers, level and attribute
   requirements, granted skills) are filled only where a local cache
   already permitted holds the value in a safe reading; anything unknown
   stays omitted, never guessed, never computed by own maths.
4. Parity means layout, hierarchy and information, not art. Colours come
   only from the kit tokens, dark and light.

## Alternatives

- Use the game's gem and socket images (rejected: GGG art, ToS floor).
- Icons from a community image host (rejected: no permitted source,
  decision 0083).
- Compute quality and multiplier lines from the export (rejected: the
  game's maths is not in the export; a guess drifts).

## Why

Shape, colour by type, links and the same information order give the
recognition the operator asked for without copying art; every value has
a source already ruled permitted.

## Reverses if

A permitted icon source appears, or GGG states the shapes are too close
to its art.

## Amendment 2026-12-12 (GEM-POPOVER-GAPS, lane self-adjudication)

Decision: point 3 fills two of the four gaps and leaves two out.

- Filled: requirements (level, Str, Dex, Int) per gem level, only where
  the cached skill_gems entry's per_level row for that very level states
  them as positive whole numbers (the shape archetypes.gem_index already
  reads); never carried from a neighbouring level and never computed from
  requirement weights. The export as cached on 2026-11-28 had no such
  value (decision 0083 point 5), so today the row is usually absent; it
  fills itself when repoe-fork ships it. Granted skills: the display
  names skills.json gives the skills a gem grants beside its first one
  (at most 4; a skill with no name or named like the gem is left out).
  Shown as "Requires" and "Also grants" rows (docs/design/copy/iteminfo.md).
- Left out: quality lines (the export holds stat ids and per-quality
  numbers, not worded lines; wording them needs the game's per-quality
  maths and stat_translations rendering, rejected in 0083) and attack
  speed multipliers (a bare number whose tooltip form the game derives
  by its own maths; a guess drifts).
- The gem_details stamp schema moved to 2 so an older derived folder is
  rebuilt by the next snapshot run; the gem file schema stays 1 (the new
  fields are optional).

Alternatives: read PoB-PoE2 skill Lua for levelRequirement and quality
stats as text (0083 rejected a second source for gem fields while
repoe-fork holds them, and the quality numbers still need wording);
compute requirements from the gem's attribute weights (own maths); show
the raw attack speed multiplier (misleads without the game's wording).

Why: both filled fields are read as the export states them, with no
maths; the two left out have no safe reading in a permitted cache.

Reverses if: repoe-fork ships worded quality or attack speed lines (then
they are shown as written), its requirements shape differs from
per_level[n].requirements, or a shown requirement proves different from
the game's tooltip in play.
