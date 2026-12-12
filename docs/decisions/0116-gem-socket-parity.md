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
