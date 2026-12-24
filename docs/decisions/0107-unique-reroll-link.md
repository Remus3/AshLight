# 0107 - Unique reroll link (UTIL-UNIQUE-REROLL-LINK)

Date: 2026-12-02. Amends 0017 and 0037 (adds a second offline link, no new id source).

## Decision

A press of a unique item adds `reroll_url` to the price doc and card: the same
name + base search as the price link plus one "and" stat group with a minimum
(the pressed roll) per modifier. trade.reroll_query / reroll_link build it
offline; price.reroll_stats picks the modifiers. Ids come only from the
decision 0037 index (cached repoe-fork, web_data on); a missing id means no
filter. With no usable filter there is no second link. The player opens it in
their own browser; no trade2 call (decision 0017). The dashboard shows it as
"Find <item> with at least these rolls (some mods left out)".

## Modifiers left out (never guessed)

- no trade id in the index; several numbers in the line ("Adds # to #");
- a value that is not positive (a "reduced" line reads negative);
- a "(Local)" twin exists for the stat (the slot is unknown here, so the
  global id could be the wrong stat);
- implicit, rune and enchant lines; more than 12 modifiers.

## Alternatives

- Show the link only when every mod got a filter: rejected, most uniques have
  a mod with no id and would never get the link.
- Resolve the slot to pick local ids: rejected, the price press knows no slot.
- Min = bottom of the roll range: rejected, the row asks for at least the
  pressed roll.

## Reverses if

GGG documents trade endpoints or bars the ?q= form (0017), the omitted-mods
wording misleads players, or a reroll search proves to over-filter in play.

## Amendment 2026-12-24 (TRADE-LINKS-OPT-IN)

The reroll link shows only while "Show trade links" is on (off by default,
decision 0017 amendment 2026-12-24). Nothing else changes.
