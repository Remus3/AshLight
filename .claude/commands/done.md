---
description: End-of-session ritual - gate, commit (push main through fleet_gitlock when origin exists, never force-push), paperwork, rewrite AL-NEXT-SESSION.txt carrying forward every unacted item, then print ONLY "Done ritual complete, safe to clear".
---

> **CHAT OUTPUT CONTRACT (FLEET items 2, 3, 5).** /done's ONLY chat output is the
> single line `Done ritual complete, safe to clear`, or one line
> `/done stopped: <reason>`. No banner, recap, checklist, hand-off or
> next-session prompt in chat. Everything else goes into `AL-NEXT-SESSION.txt`.

> **DISPATCH (kit v10):** the main session runs no tool for /done; it dispatches
> the whole ritual to ONE background sub-agent and relays only that agent's
> final line verbatim.

Every step is idempotent: re-running /done after a partial run finishes the
remaining steps and repeats nothing destructive.

### 0. Pre-flight

- Every session-checklist task is done or carried into the hand-off (FLEET
  item 13). Triage `moon_sync_inbox/` with `fleet_inbox.classify()`; ANSWER /
  ACK / INFORMATION / TERMINAL are recorded, never answered.

### 1. Local gate - commit only when green

- `git status -s` - identify this session's files.
- `python tools/leak_sweep.py --tree` - must print no HALT. Always run it.
- **Skip the whole suite and npm** when both already passed on this code: a
  log of this session (an integrator's batch run counts, decision 0060 item 3)
  shows green counts for a commit, and `git diff --name-only <that commit>`
  plus the untracked files names only `docs/`, `ROADMAP.md`, `CLAUDE.md`,
  `AL-NEXT-SESSION.txt` or other `.md` prose. Then run what
  `python tools/test_select.py --base <that commit>` prints, which covers the
  tests that read those files, and record the log and commit in the hand-off's
  Status line. In every other case run both:
- `python ops/fleet_kit/fleet_suite_gate.py run --owner <id> -- python tools/suite_run.py`
  (`<id>` = this agent's claims owner id `<session_id>.<agent_id>`).
- `npm test --prefix app` when `app/node_modules` exists.
- Read the counts in the log itself, never only a sub-agent's word for them.
  RED: fix and re-run; a pre-existing unrelated red becomes the hand-off's
  first action.
- Wave gate (decision 0060, CLAUDE.md Gates): package agents run the files
  `python tools/test_select.py` prints; the whole suite runs once per merge
  batch. This run is that one when no integrator ran it.

### 2. Commit (batched, coherent), then push main when origin exists

- Refuse to stage `config/local.json`, `config/leak_needles.json`, `.env*`,
  `*.key`, `*.pem`, anything under `ops/runtime/` or the sidecar.
- Stage named files only, never `git add -A`.
- `python ops/fleet_kit/fleet_gitlock.py run --owner <id> -- git commit -F <file>`
  (a message file of your own, FLEET 16a).
- Body records adjudicated decisions (decision / alternatives / why).
- No AI / bot attribution line (FLEET-COMMON 17). Never `--amend`, never
  `--no-verify`.
- When `git remote get-url origin` succeeds, push main through the git lock:
  `python ops/fleet_kit/fleet_gitlock.py run --owner <id> -- git push origin main`
  (the guarded pre-push hook applies; never force-push, no other ref).

### 3. Background work

- Running agents / lane runs are NOT killed; record each as in flight with its
  progress file and ETA.

- Release the file claims of every branch this session merged or dropped:
  `python .claude/skills/package/claim.py --release --branch <branch>`.
  A branch still in flight keeps its claims.

### 4. Paperwork

- `ROADMAP.md` (one writer, once a session): run
  `python tools/roadmap_fold.py fold --write`. It appends each
  `docs/roadmap/new/<ID>.md` row under its lane, flips each
  `docs/roadmap/done/<ID>.md` row, git-rms the applied row files and
  prunes every done row into `docs/roadmap/archive/<YYYY-MM>.md`. Then
  commit ROADMAP.md, the archive file and the removed row files in one
  commit through the git lock. Never hand-edit ROADMAP.md rows here; file a
  new row with `python tools/roadmap.py new` and close one with
  `python tools/roadmap.py done <ID> <who>`. Exit 1 (a bad row file)
  changes nothing: its stderr line becomes a hand-off `NOTE:` bullet.
- New settled decisions: `docs/decisions/` plus one CLAUDE.md "Settled"
  bullet, short: the rule, the decision number and `Reverses if`; the detail
  stays in the decision doc (decision 0110).

### 5. Reap finished worktrees (kit v22)

    python ops/fleet_kit/fleet_done.py reap --apply

Record its summary line in the hand-off as a `NOTE:` bullet.

### 6. Hand-off - ALWAYS, never skipped

1. READ the current `AL-NEXT-SESSION.txt`.
2. Every unacted item is copied forward verbatim or tighter. Never drop one.
3. Add this session's items from ground truth.
4. Under `Carried forward`, a `- ` bullet is loop work ONLY when its text
   starts with `LOOP:` (tools/loop_roadmap.py handoff_items); every other
   bullet is for a session and the loop never takes it.
5. Keep the counter line shape `SESSION: <n+1>   (...)` exactly: the
   word, a colon, the number first (tools/al_loop.py handoff_session).

```
AL NEXT SESSION
---------------
SESSION: <n+1>   (FLEET item 13 counter: the previous SESSION line plus one)
Next action: <the one thing "continue" should work on>
Carried forward (not acted on yet):
- LOOP: <an item the loop may work unattended>
- <an item for a session: no LOOP: prefix>
Context: <files / live state to probe first>
Acceptance: <how the next session knows it is done>
Do NOT redo: <shipped this session that still looks open>
In flight: <lane / agent, progress file, ETA>
Status: <commits / gates / server health>
Start with: read this file, then CLAUDE.md, ROADMAP.md, git log -10.
```

Overwrite the whole file and read it back (the read-back is the recorded act).
Then `python ops/fleet_kit/fleet_done.py archive --auto`, then commit the
hand-off (and any archive file) through the git lock.

### 7. Status board (FLEET-COMMON item 18 - LOCAL ONLY)

Skip unless ops/status_board.json holds "opt_in": true or the operator asked
for the board this session (AL board is opt-out, operator order 2026-11-17).
Otherwise pipe the last printed checklist into
`python ops/fleet_kit/fleet_board.py render --final --session <n>`. A failed
render is one hand-off line, never a ritual failure.

### 8. Done marker, then ONE line

    python ops/fleet_kit/fleet_done.py mark --session <n> --status done

(on a stop: `--status failed --reason "<step>"`). Then print
`Done ritual complete, safe to clear` - or `/done stopped: <reason>`.

### Safety rails

- Never run `/clear` yourself. Never touch the game client in any step.
