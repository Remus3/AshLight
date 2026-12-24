# 0117 - Use the whole machine, and do not hand the operator chores

Date: 2026-12-24. Two operator orders, typed in the interactive session:

> "review the .md's entirely and correct any anti-progression behaviors and
> instructions that are redundant or outdated. be less restrictive on
> computer/machine usage. research and implement any skill
> updates/upgrades/optimizations."

> "again - operator does not wish to do anything manually... you do it."

The points marked "ruling" were decided by the adjudicator agent the same
day. They are its rulings, not the operator's own answers. None of them
changes the Game ToS floor.

## Decision

1. Standing order. A session does not hand the operator a chore and does not
   ask for a manual check. It does the work, takes the evidence from normal
   play, or carries on without it and says plainly what is not confirmed.
   docs/plan/09-operator-acts.md lists what only the operator can do and how
   every other ask was closed.
2. Suite children run at normal CPU priority and no CPU is held back
   (tools/suite_run.py: priority class was below normal, SPARE_CPUS was 4).
   WORKERS stays 12: more workers measured slower (research 0049). Ruling.
3. A test that is red on a proven time limit gets a second look
   (tools/suite_confirm.py). The `timing` mark is not proof: marked tests also
   check PoB numbers, verdicts and memory. The recorded reason must be the
   slow-call ceiling, or one time assertion that TIME_LIMITS lists word for
   word, with the measured time in the report. When every red of the loop's
   suite is such a limit, exactly those tests run again alone, 3 times in a
   row on the same tree, under the same budgets. All green: the suite is
   green, the rescue is logged with its reason and the remaining gates run.
   Any doubt keeps it red: a wrong value, a helper's failure, an unreadable
   reason, more than 10 failures, a crash, a missing count line, a skip, a
   changed tree, or a diff that touches the failing test, a shared test
   helper or the gate code. Only the loop's own gate asks for it
   (al_loop._loop_gate); CI, a release, a preflight, a dependency bump and a
   hand-run suite never do. Every tick names the tests rescued in the last 7
   days (tools/loop_steps/gate_rescues.py). A test rescued 5 times in 7 days,
   and B1 at its first rescue, gets a row (tools/watch_sources/gate_rescue.py).
   Ruling.
   Second review (adjudicator, 2026-12-24): merged narrowed. Two asserts left
   the table: the live item check (run alone it gets the 30 s first-press
   budget instead of 12 s) and the full-stack stage wait (a hang guard). A
   rescued red counts for 0060's split reverses-if. Known limits: a leaked
   thread or an intermittent slowdown can pass alone, and the budgets' load
   factor is read again at each run. Alternatives: rescue only the slow-call
   ceiling; drop the second look.
4. Per-test ceilings: 6 s unmarked (was 1.5) and 30 s slow (was 15), still
   doubled on a parallel worker. The 260 s suite ceiling, the 120 s hang
   guard, the 30 s heavy entries and every product budget stay. Ruling.
5. The 120 s median and 125 s soak bound on the suite's hold are dropped. A
   median above 200 s over the last 20 green holds is worth one ordinary row
   (SUITE-HOLD-WATCH builds that check). Ruling.
6. Idle self-fill: 6 passes a day (was 3), 60 of 120 runs (was 30), none past
   100 (was 80). It may now take up to half of the runs, so 0113's limit of a
   quarter of build spend no longer applies. A requested dive waits at 85
   percent of the runs cap (was 60). One pass per category a day, the 3-day
   rest and the review steps stay. Ruling.
7. LOOP-GATE-PLAY-HOLD (hold the loop's suites while the game is played) is
   withdrawn. It would add waiting, and no record shows that a suite hurt
   play.
8. TC-LOAD-BUDGET-QUIET is closed: "quiet values not measured; estimates
   stand". No ceiling depends on the missing numbers, and the budgets of 0024
   R7 do not move. Ruling.
9. Parked operator choices keep the default in force and are not asked again.
   Rulings:
   - Floor questions A-01, A-02, A-03, Q-01, Q-02 and Q-07: the strict
     defaults are final. AUTO-24 and TC-BUILD-FILEPICK are closed. The 0044
     docs watch stays as it is; whether its four extra pages are within the
     floor is not settled here.
   - Q-09 keys unchanged (OVL-ITEM-KEY-CTRL closed); Q-11 no phone view; Q-06
     keeps 0017; Q-14 the reference monitor; Q-15 "NLM" is natural-language
     messaging; Q-21 updates as 0065, 0102 and 0108 say; Q-22 unsigned
     releases; logon autostart stays off; the Electron watch waits for
     web_data.
   - No rotation line on the overlay. This settles the question 0100 item 7
     left open; 0075 already keeps the HUD at 2 lines plus one card. The
     dashboard shows the rotation. OVL-ROT-LINE is closed.
   - No further reads of peer tool B's host: its robots file names ClaudeBot.
     The findings already made stay.
   - The local history rebuild of session 59 stands (identical trees, never
     pushed) and sets no precedent. Any later rewrite of main needs MAIN's
     ORDER, pushed or not.
10. Work a session does instead of the operator. Rulings:
    - pob.codes: one read of robots.txt, then of the terms page (0050
      addendum 2026-12-24).
    - The PoB GUI reference: a session reads it from the hash-pinned v0.26.0
      portable build, with no synthesized input, capturing only that window,
      while the game is idle. If that is not possible the row stays "not GUI
      confirmed".
    - Item fixtures are written from research 0003 and labelled "authored,
      not confirmed in game". An unrecognised line shows nothing, never a
      guess. A real sample later replaces its fixture. The sample switch stays
      off.
    - The Windows Sandbox stage: an interactive session runs it while the game
      is idle, from local artifacts, with no tag and no publish.
11. Closed without proof, and worded so. The .build file, the filter snippet,
    the merged filter and the search strings are "not confirmed in game". The
    app was never run with a real screen reader. No text for players claims
    otherwise. A new Refused verdict files a row; a Worked verdict records the
    confirmation.

## Evidence

- The suite verdict cache since 2026-12-17 held 67 red of 200; 22 of the reds
  were timing tests only.
- Of 213 loop items since 2026-12-01, 67 name a timing test in their record.
- 14 days of suite-gate records for this tree: 519 runs, 9.5 hours of waiting.
- Self-fill since 2026-12-05: 42 of 58 passes merged, about 26 percent of the
  spend. The runs of a day were 8 to 62 of 120.
- The batch gate of 2026-12-24 ran while ungated agents and other trees
  loaded the machine: its parallel phase took 453 s (93 s in an earlier run)
  and 103 tests went red only on the old 3 s limit for an unmarked test on a
  worker. The new limit there is 12 s; 101 of the 103 were under it (the
  other two took 12.86 and 13.42 s).
- That run also shows that more suites side by side is not the fix for this
  tree. Point 2 therefore concerns the gated suite only: it runs at normal
  priority. An agent's own test run outside the gate waits while this tree
  holds the gate, stays small and runs below normal, so the gate comes first.
- The same day test_math_e2e_live failed on a value, EHP 31661.47 against
  32253.27. That test carries the `timing` mark, which is why point 3 reads
  the reason and not the mark.

## Alternatives

- Two reruns instead of three (weaker against an intermittent regression);
  no rerun (the loop keeps parking good work).
- Normal priority only while the game is idle (keeps the slow suites during
  the hours the operator works).
- Leave the operator's list open (it had been asked in several sessions and
  the order says to stop).
- Judge a slow test by CPU time instead of wall time. Many of the slow tests
  wait on git, PowerShell or Node child processes, which the test's own CPU
  time does not show, so real slowness would pass unseen. Reconsider if the
  wider limits still red under load.
- Copy the Path of Building spec texts as fixtures (third-party content, and
  not the form the game copies).

## Why

The order asks for progress and names machine use. What was loosened saves
only machine time or protects only the suite's length. Gates that find
defects still decide: a functional red, or a timing red that repeats alone,
stays red.

## Reverses if

- a defect reaches main through a rescued red (then point 3 goes); a listed
  assert proves to depend on test order or to guard a hang (then it leaves
  the table);
- the operator reports a stutter in play during a suite (point 2);
- the 260 s ceiling reds because slow tests grew (points 4 and 5);
- over half of the self-fill rows are rejected in 2 weeks, two usage-limit
  backoffs fall in 7 days, or row or order work is refused at the cap (point
  6 goes back to 3 / 30 / 80 and 60 percent);
- a real press does not parse where an authored fixture said it would, a
  player reports a clash with the item key, SmartScreen blocks installs, or
  a site objects to being read (that point only);
- the operator answers any closed question.
