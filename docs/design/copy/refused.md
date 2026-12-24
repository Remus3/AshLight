# Copy sheet: refused

The reason when Path of Building refuses to load the player's build:
`server/al/text/refused.py` (`CARD`, `BUILD`, `OTHER_TREE`, `WHY`), by the
code of `server/al/theorycraft/refused.py` (decision 0022, amendment of 2026-12-24).
The rules that bind every template stay in design 0001 section 9
([0001-design-system.md](../0001-design-system.md)). A new or changed text is
edited here and in the module together, in one change.
tests/test_tc_refused.py pins every text and this list.

`CARD` ends the item card's "Scored with your stat weights. DPS and EHP are
not shown because ...":

- `this build comes from a newer Path of Building than AshLight knows.` (newer)
- `Path of Building can't load this build.` (other)

`BUILD` is the Build health message while the build's saved numbers show:

- `This build comes from a newer Path of Building than AshLight knows, so item checks show no DPS or EHP.` (newer)
- `Path of Building can't load this build, so item checks show no DPS or EHP.` (other)

`OTHER_TREE` stands where the numbers of a followed tree would be:

- `No saved numbers for this tree: the build comes from a newer Path of Building than AshLight knows.` (newer)
- `No saved numbers for this tree: Path of Building can't load this build.` (other)

`WHY` is the breakdown popover's answer for a DPS or EHP figure:

- `This build comes from a newer Path of Building than AshLight knows, so there is no breakdown.` (newer)
- `Path of Building can't load this build, so there is no breakdown.` (other)

The Numbers page of the Build health card then says, in place of the sentence
about turning the calc on (`NO_CALC_REFUSED`, web/health.js):

- `Ailment and stun avoidance, flask and charm numbers need Path of Building to load this build.`
