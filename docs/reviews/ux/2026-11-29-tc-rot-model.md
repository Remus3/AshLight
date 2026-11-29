# TC-ROT-MODEL - rotation words review, 2026-11-29

Scope: server/al/text/rotation.py, docs/design/copy/rotation.md, the copy
sheet index line in docs/design/0001-design-system.md, and the row tests in
tests/test_tc_rotation.py. Reviewer: design-reviewer agent
(.claude/agents/design-reviewer.md), measured against
docs/design/0001-design-system.md section 9 and the Play region I rules.

## Round 1 (first review, before refute round 1)

verdict=PASS WITH FINDINGS S1=0 S2=1 S3=3 S4=1. The S2 was the boss row
"Boss: {skill}", which started like the campaign hint's "Boss: <element>"
row; fixed as "Boss skill: {skill}". The S3 "Pack skills", partial, failed
and no-gem-list wordings were fixed; the S4 (a partial order with both a
pack and a boss row shows no keep-up row) is recorded in the copy sheet.

## Round 2 (refute round 1 re-review)

verdict=PASS WITH FINDINGS S1=0 S2=0 S3=2 S4=4. The round 1 S2 is
confirmed fixed. Findings, all fixed in this round:

- F1 S3: OFF called the part "the calc" (the Checks row is "Calc
  component") and ran two commas together. Now "Rotation needs the calc
  component: Settings, Checks." (52 characters).
- F2 S3: NO_SKILLS ("No skill to order in this build.") was untrue when
  the boss row is left out for a zone. Now "No keep-up or pack skill in
  this build."
- F3 S4: NO_TAGS named "the gem list"; the Checks row is "skill gem
  list". Now "Packs need the skill gem list: Settings, Checks."
- F4 S4: FAILED named only a build change as the rerun trigger. Now
  "Rotation failed. It reruns on a new build or zone."
- F5 S4: "Pinnacle skill" read as a kind of skill. Now "Pinnacle boss
  skill: {skill}".
- F6 S4: a skill name with no ASCII character left gave a row with an
  empty gap. keep_row, boss_row and packs_row now return None for it and
  rows() drops it; test_a_name_with_no_ascii_left_gets_no_row pins it.

## Round 3 (confirmation)

The F6 test first held raw non-ASCII bytes (S1, tests/test_ascii_lf.py
red); it now builds the name from code points. Final verdict: PASS
S1=0 S2=0 S3=0 S4=0. tests/test_tc_rotation.py and tests/test_ascii_lf.py:
38 passed.
