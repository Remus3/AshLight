---
name: package
description: The setup, test and commit commands for one change made in an isolated AshLight worktree - claim the files, report progress, run the selected tests, commit. Use at the start of any task that edits this repo from a worktree under the sidecar.
---

Commands are for the Bash tool, run from the worktree root. Print your owner id
once and type it out wherever `<OWNER>` stands: the claims hook refuses a git
lock command that holds it in a shell variable.

```bash
echo "$CLAUDE_CODE_SESSION_ID.$(basename "$PWD" | sed 's/^agent-//')"   # <OWNER>
```

`<S>` is `<your scratchpad folder>/<task>`, the start of your log names.

**Claim** the files you will change (repo-relative, exact files, not
folders). This keeps the loop from merging over them:

```bash
python .claude/skills/package/claim.py <path> ...
```

It prints `already held` for a path another package claimed first: read that
package's branch before you edit the file, or leave the file to it. A missing
or stale hold file is started new. The claim belongs to your branch and ends
when the integrator releases it after the merge, or after 48 h: work that runs
longer renews it with `claim.py --renew` before then. If you drop the work, run
`python .claude/skills/package/claim.py --release` yourself.

**Progress**, at the start and after each step (pct 100 and `done` at the end):

```bash
python ops/fleet_kit/fleet_headless.py progress --root . --task <task> --pct 20 --step "<step>" --eta-s 600 --status running
```

**Tests.** `tools/test_select.py` picks the files for your diff and prints
ready commands. The ungated list runs through `quiet.py`, which waits while an
AshLight suite holds the gate and lowers the priority; put it in front of any
other test, demo or browser run too. The gated list waits in the machine-wide
queue by itself; leave it out when the coordinator says the batch run covers
it. Start this with `run_in_background` and do other work until it exits; no
status polling is needed.

```bash
python tools/test_select.py
AL_FUZZ_S=0.1 python .claude/skills/package/quiet.py -- python -m pytest -q <ungated files> > "<S>-ungated.log" 2>&1
AL_FUZZ_S=0.1 python ops/fleet_kit/fleet_suite_gate.py run --owner <OWNER> -- python -m pytest -q <gated files> > "<S>-gated.log" 2>&1
```

Type the `run-ungated:` and `run-gated:` commands out like this; piped into a
shell, the claims hook cannot see them.

Run the `npm:` line too when it is not `none`. Read the passed and failed
counts, not only the exit code. A gate exit of 3 with no test output means the
tests never ran (an hour in the queue, or another agent's uncommitted edits in
this tree): its last line says which. The whole suite is the merge's job.

**Commit** named files only, with the message in
`<scratchpad>/commitmsg-<OWNER>-<task>.txt`, written with the Write tool first:

```bash
git add -- <paths>; git diff --cached --stat; head -1 "<message file>"
python ops/fleet_kit/fleet_gitlock.py run --owner <OWNER> -- git commit -F "<message file>"
```

A changed page, overlay or player text needs the `design-reviewer` agent
before the commit.
