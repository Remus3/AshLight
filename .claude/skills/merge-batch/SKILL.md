---
name: merge-batch
description: Merge finished AshLight package branches into main - integration worktree, one whole suite for the batch, fast-forward under the loop's merge lock. Use when an integrator agent lands one or more reviewed worktree branches.
---

The commands of `docs/plan/08-orchestration.md` section 4 in order. Read that
section when the suite is red, main moved, or a merge conflicts.

Run this as an agent without worktree isolation: Claude Code refuses an
isolated agent's git commands outside its own worktree.

LOCK and HOLD below stand for these; type them out in every command (the
claims hook refuses an owner id held in a shell variable). `<OWNER>` is
`<session_id>.<your agent id>`.

- LOCK: `python ops/fleet_kit/fleet_gitlock.py run --owner <OWNER> --`
- HOLD, the loop's merge lock: `python tools/loop_merge.py hold --wait-s 1800 --`

1. **Integration worktree**, from the main checkout. It prints the path; run
   again, it reuses the same worktree. Steps 2 to 4 run there.

   ```bash
   echo '{"hook_event_name": "WorktreeCreate", "cwd": ".", "name": "<batch>-int"}' | python tools/wt_sidecar_hook.py
   ```

2. **Each branch**, in merge order:
   `LOCK git merge --no-ff -m "merge: <what it does> (<ID>)" <branch>`.
   For a planned wave package, first run
   `python tools/wave_stats.py scope <ID> <base>..<tip>`; exit 1 sends the
   package back. Commit the integrator's own edits before the suite.
3. **One whole suite for the batch**, in the background, with the output in a
   log; it queues for the merge lock and the gate by itself:
   `HOLD python ops/fleet_kit/fleet_suite_gate.py run --owner <OWNER> -- python tools/suite_run.py`,
   then `python .claude/skills/package/quiet.py -- npm test --prefix app` and `python tools/leak_sweep.py --tree`.
   Read the counts. While it runs, prepare the next batch in another worktree.
4. **Red:** run the failing files on each branch tip to find the culprit.
   Files with a `timing` or `calc` test go through the suite gate, the others
   behind `python .claude/skills/package/quiet.py --`. A small fix found at
   once is committed on the integration branch; otherwise revert the culprit's
   merge there (`LOCK git revert --no-edit -m 1 <merge>`) and defer it. Either
   way repeat the whole of step 3: main moves only on a green suite.
5. **Move main**, from the main checkout, then read it back:

   ```bash
   HOLD LOCK git merge --ff-only worktree-<batch>-int
   git rev-parse main worktree-<batch>-int     # must match
   ```

   Refused because main moved: merge main into the integration branch and
   repeat step 3.
6. **Release** the claims of each branch that landed, never a deferred one's:
   `python .claude/skills/package/claim.py --release --branch <branch>`.
   When the package had also written its hold by hand, end that one too:
   the same command with `--branch "(hand)" <its paths>`.

Report the merge commits, the suite counts, anything deferred with its
failing test, and the tree the suite passed on (`git rev-parse main^{tree}`),
so /done does not run it again.
