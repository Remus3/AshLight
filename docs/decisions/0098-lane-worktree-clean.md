# 0098 - Lane worktree clean before dispatch (LOOP-LANE-WT-CLEAN)

Date: 2026-11-29. Row: LOOP-LANE-WT-CLEAN (wave 63, session 48). Touches
`tools/al_lane.py` and `tools/al_loop.py` only; the fleet kit
(`ops/fleet_kit/`) is unchanged.

## Context

The kit's lane claim (`fleet_lanes.run_lane`) refuses a lane worktree with
untracked files, and the tick's `free_lanes()` stops at the first such
index. A lane run that wrote a findings file which was later merged to main
by another route leaves that file untracked in its detached worktree, so
the lane stays refused until someone removes it by hand (session 46 removed
three merged findings files that way).

## Decision

1. `python tools/al_lane.py clean [--dry-run]` (`al_lane.clean`,
   `clean_lanes`, `clean_worktree`) works on every lane index below the
   live lane cap whose kit lock row is not RUNNING, whose worktree exists
   and whose `.git` file names THIS repo's main git dir (read by the kit's
   `fleet_lanes.main_tree`, no git process). Any other folder is never
   touched.
2. In each such worktree it lists the untracked, not ignored files
   (`git ls-files --others --exclude-standard`; the gitignored seeds of
   `seed_config` are never listed) and byte-compares each with main's
   COMMITTED copy at the same path (`git cat-file blob main:<path>`), not
   the main checkout's working file, which may hold an uncommitted edit.
3. A file whose bytes are identical goes to the Recycle Bin through
   `lane_samples.recycle` (FLEET item 9, never a direct unlink). Every
   other file is kept and named with its reason: differs from main, not on
   main, not a plain file, too large to compare (over 64 MB), unreadable,
   or recycle failed. A differing file is never removed.
4. `git status --porcelain` is read back after, and the result says clean
   or dirty with up to 20 status lines. The CLI prints one line per
   worktree and exits 0 only when every examined worktree reads clean.
5. The loop tick runs it once per tick right before its work dispatch
   (`al_lane.tick_clean(tick, work)` at the dispatch call in
   `al_loop.Tick.tick`, which hands the work back unchanged; the WorkMixin
   and the Tick method layout of LOOP-SPLIT-TICK are unchanged; an
   injected `deps.lane_clean` is the test seam). It skips worktrees that hold an item's unmerged work
   (`held_worktrees`), waits while a dispatched worker has not claimed its
   lane yet, and in a dry tick only reports what would go. It is fail
   safe: any error is one log line ("lane clean failed: ...") and dispatch
   goes on; the kit still refuses a tree that stays dirty.

## Alternatives

- A. Leave cleaning to the operator (status quo). Rejected: the refusal
  parks a lane until a session notices, against the minimal interaction
  order.
- B. `git clean -f` the lane worktree before each claim. Rejected: a
  direct unlink of files that may be a crashed run's only copy of its
  work (FLEET item 9).
- C. Compare with the main checkout's working file. Rejected: an
  uncommitted edit in main would make a lane file look "identical" to
  bytes that are not on main and may never land.
- D. Add the clean to the kit's claim. Rejected: the kit is vendored and
  never edited locally; a kit defect report can still move it there.

## Why

Only bytes that main already holds in a commit are removed, so nothing is
lost that main cannot give back, and they go to the Recycle Bin anyway. A
file that differs is exactly the case that needs a person, so it is named
in the tick log and on the CLI instead of guessed at. The ownership check
on the `.git` file keeps the tool off any tree that is not this repo's
lane worktree (a test root, another tree's lane), and RUNNING and held
trees are skipped, so a live run or unmerged work is never touched.

## Reverses if

The kit gains its own lane worktree clean (then drop this one), or a kept
file blocks lanes in practice often enough to need another rule.
