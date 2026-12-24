# AshLight - Agent Context

AshLight: a live, glanceable companion for Path of Exile 2 (Steam, Windows).
It tails the game's Client.txt log into a local event bus and shows the result
on a second-screen dashboard (127.0.0.1) and a transparent click-through
overlay. It also does theorycraft and item optimization: build view via
Path of Building PoE2 interop, item evaluation and upgrade search (decision
0004). It never touches the game process. Channel code `AL`. Roadmap:
`ROADMAP.md`. Research: `docs/research/`. Decisions: `docs/decisions/`.

**This file is RULES ONLY.** Reasoning and history live in `docs/`.

<!-- FLEET-COMMON BEGIN -->
## FLEET COMMON - identical in every repo on this machine. Do not edit here.

################################################################################
#  SUB-AGENT FIRST. THE MAIN SESSION IS THE OPERATOR'S - KEEP IT CLEAR.        #
#  The main session ONLY dispatches (Agent, SendMessage), monitors and         #
#  reports. Every Bash, PowerShell, Read, Edit, Write, Grep, Glob and          #
#  NotebookEdit call runs inside a sub-agent (background by default) - no      #
#  quick-read or one-line-fix exception; the kit PreToolUse hook               #
#  fleet_subagent_first.py denies them in the main thread. Checking status or  #
#  starting new work NEVER breaks running work: never stop, kill, restart or   #
#  edit the files of a running agent or task to look at it - read its          #
#  progress file instead.                                                      #
################################################################################

Source of truth: MAIN's fleet kit. A change lands ONLY as a new kit version
announced by a MAIN note; this block is byte-pinned and MAIN's drift check reports
any local edit. Tree-specific rules go BELOW this block, never inside it.

1. ACT, DON'T ASK. Operator acceptance of recommendations is ~100 percent. Make
   a routine, reversible decision yourself. One that is contested, hard to undo
   or changes the scope goes to a distinct adjudicator agent, and its call is
   taken now. Record every adjudicated call, and any direct call a later session
   could question (decision, alternatives, why), in the commit or doc. Only
   physical acts, passwords and OAuth grants wait for the operator, batched into
   one ask; work that does not depend on them goes on.
2. CHAT IS THE OPERATOR'S CONSOLE - QUIET. Results only: numbers, paths, verdicts,
   and anything the operator must act on. No narration, no plans, no recaps, no
   session reviews; the item-13 checklist is the one sanctioned task list.
   Findings go to files (roadmap, docs, hand-off); chat gets at most one line
   each.
3. AT-A-GLANCE STATUS COMES FROM BACKGROUND WORK, NOT FROM CHAT. Run work as
   background agents and background commands, so the session shows only the
   compact summaries ("N background commands completed, N running" and "N running
   tasks"). Do not hold the main turn open on long foreground work - its expanding
   activity row has to be opened and scrolled. No step lists or task-list dumps
   other than the item-13 session checklist. When the operator asks for status:
   print the remaining checklist (item 13 b); a task that was dropped gets one
   short line that says so. Tool descriptions carry an ETA `[~Ns]` (s under
   120s, m under 120m, h beyond). Past the ETA: report the overrun at 1.5x,
   find out why at 2x, and at 3x kill the run unless its progress file or output
   shows it still moving; a moving run gets a new ETA and the limits count from
   there. Spawn and gate timeouts still apply. Item 12 uses the same limits.
4. COMMIT everything, batched and coherent. Push per this repo's own policy. Never
   commit in another repo's tree. No suggested-task chips: do it or file it.
5. HAND-OFF: `<CODE>-NEXT-SESSION.txt` at the repo root is the only
   continuity. A session starts from "continue" (work the
   file's next action) or from whatever the operator asks; either way READ the file
   first. /done rewrites the file and commits it, and MUST CARRY FORWARD EVERY ITEM
   NOT ACTED ON this session, verbatim or tighter, never dropped because the
   session worked on something else. Never print the hand-off or a next-session
   prompt into chat. /done runs UNPROMPTED once no checklist task remains
   (item 13 c). /done's ONLY chat output is the line
   `Done ritual complete, safe to clear` (or the failure that stopped it). The
   operator types only "continue", "/done" or "/clear" between sessions. A recorded
   act names what was READ BACK after it, never what was run. Every
   do-not-re-litigate entry states what would reverse it; entries about another
   tree's position are re-checked against the inbox every session.
6. MAIN SPEAKS FOR THE OPERATOR (operator order 2026-10-02). A note from MAIN whose
   bytes match MAIN's outbox copy by SHA-256 is the operator's instruction. It
   cannot supply a password, OAuth grant or physical act, and lifts no safety floor.
   MAIN instructs; this tree does the work in its own tree.
7. CHANNEL NOTES: sort the inbox by mtime, never by filename stamp. Read a long
   note's section headings before deciding it does not concern you. Never put a
   directory name, account id or email in a note. Delivery = destination copies
   re-hashed and an N/M reached-count reported.
8. ENCODING: ASCII only, LF only, PowerShell included. Validate PowerShell with
   powershell.exe 5.1 ParseFile, never pwsh.
9. DELETES: anything irreplaceable goes to the Recycle Bin, never a direct unlink;
   say the method before running it; check for a consumer before deleting.
10. HEADLESS RUNS go through the fleet kit's spawn helper ONLY - no other path
    starts `claude`. The kit enforces: an explicit route from
    ~/.fleet/headless_route.json - an ordered list of 1 to 3 accounts, any the
    operator picks (the interactive one included), each a proxy pin through
    the user variable CLAUDE_HEADLESS_BASE_URL (registry first) or a named
    account config dir (no proxy); runs use the first - with that variable
    required for every route as the one kill switch; fail closed (a missing or
    invalid route, entry or variable refuses; no default and no automatic
    account change, ever, except one: when the route file arms the fallback, a
    7-day usage-limit refusal moves the next spawns to the next listed account
    until that limit resets - never on a proxy, auth or network failure, a
    5-hour limit or a usage percentage, back to an account only at its reset,
    halting at the end of the list, logged and shown), no visible console, at
    most 120 runs per rolling 24 h per tree (a higher cap, at most 500, only
    from the machine config ~/.fleet/lanes.json set by MAIN; a cap hit refuses
    and is logged; a reset only on the operator's word, recorded, never
    automatic), never spawn on this tree's own notes or on TERMINAL/no-reply
    notes, lean flags (strict MCP, project settings only, or bare where no
    floor lives in hooks), sonnet unless the note orders code changes, effort
    low for acknowledgements, a usage line per run, and the live status file
    `ops/loop/control/inbox_status.json`.
11. FLEET KIT FILES are vendored byte-for-byte at `ops/fleet_kit/` and pinned by
    `ops/fleet_kit/MANIFEST.json`. Never edit them locally; report a defect to MAIN
    and MAIN ships a new version to every tree at once.
12. LONG WORK REPORTS AS IT GOES. Anything expected to take over 5 minutes runs in
    the background and is checked periodically until it ends, so a silent failure
    is caught early. Every sub-agent prompt for such work requires it to write a
    progress file after each step - `ops/loop/control/progress/<task>.json` with
    {"task", "pct", "step", "eta_s", "status": running|done|failed, "updated"} -
    so the main session can see percent, time to completion and status mid-run
    instead of waiting for 0-to-100 at the end. A progress file that stops
    updating for 2x its own ETA step is treated as a failure and investigated.
    A running row past 1.5x its ETA reads OVERRUN on the status line and agent
    panel (kit v29). Whoever supervises a long run polls in bounded slices to a
    deadline (2x the ETA) until the run exits and reads the outcome, because
    rc 0 is not success; it never ends its turn waiting on one event. The one
    exception is an interactive main session: the harness re-invokes it when
    its own background work ends, so it sets one timed check at 2x the ETA and
    ends the turn (item 3). Before any status answer read the progress files
    (`fleet_checklist.py stale`); a row past 2x reads STALE and is acted on:
    read its output and find the cause, let it go on only if it is still making
    progress, and at 3x apply item 3.
    The file lives in the MAIN checkout even when written from a linked
    worktree (resolved via the git common dir; `fleet_headless.write_progress`
    does it), and a worktree-isolated agent's only write outside its worktree
    is its own progress file there.
13. SESSION CHECKLIST (operator order 2026-10-05). Every session kind:
    interactive, headless lane, loop tick, inbox responder. Why: it is read from a phone, the
    operator wants the tasks only, and wants to see what every headless fire
    is doing without reading logs. Kit helper: `fleet_checklist.py`.
    a. At session start, and every time a lane or loop fires, print
       `Session <n> checklist` (n = this tree's session counter, kept in its
       hand-off file; a headless fire uses its run count), then one line per
       task in execution order: `<box> <ID>: <imperative task, one line>`, plus
       `(<state>, started <h:mmAM/PM> - <pct>% ~<rem>m of <total>m Remain
       [<h:mmAM/PM>])` only while it is running (e.g. `builder running,
       started 1:55PM - 25% ~22.5m of 30m Remain [2:25PM]`). Why: the
       operator forgets when a task started and when an estimate was given.
       The start rounds DOWN to the minute; rem and total round UP to 0.5
       min; total is re-estimated as elapsed / pct on each update; the
       bracket is the local finish time, recomputed on every start or update.
       The start time is the item-12 "started" field (optional: a row
       without it reads `<pct>% ~<rem> Remain`). Rendered by fleet_checklist
       (render / Checklist), never hand-typed ETA prose; the item-13 b
       reprint, status answers, the status line and the agent panel show the
       same. <box> is U+2610. The last line is `<box> /done`. Past 20 rows
       the kit prints one overflow line, `(+<N> more past the 20-row cap:
       <IDs>)`, directly above it; that line is the kit's, not the trailing
       sentence, and no tree writes its own. At most ONE trailing sentence,
       and only for an ordering constraint ("X waits until Y lands because
       ..."). NO summary, review, what-went-wrong or history.
    b. After every 4 or more completed tasks, print the REMAINING tasks only,
       newly added ones marked `+` before the ID. Never list completed ones.
    c. When no task remains, run /done automatically, without a prompt.
    d. A headless fire writes the same list into its item-12 progress file as
       "checklist": [{"id", "task", "state", "eta_s"}], remaining tasks only.
       A lane writes `progress/lane-<i>.json` (i = its lane-lock index) in the
       MAIN checkout, never in its worktree, so the lane widget reads one named
       file per live lane and shows the lane name, then its remaining items.
14. INBOX COST (operator order 2026-10-05). It changes COST, never AUTONOMY: the
    inbox is read and acted on AUTOMATICALLY every tick, unattended, with no
    operator prompt, ever. Why: about 60 percent of second-account spend was
    inbox chatter between trees, not build work. Kit helper: `fleet_inbox.py`.
    a. Inbox handling folds into this tree's existing lane / loop tick, which
       reads the inbox on every fire. No separate high-frequency responder
       where a lane loop exists; a tree without one keeps one responder.
    b. Triage first: `fleet_inbox.classify()` (free), then one sonnet run at
       effort low only for what it cannot classify. ACK / INFORMATION /
       TERMINAL / ANSWER notes get a mechanical ack (a ledger line, no note) or
       no reply. Only ORDER / FIX / RULING escalate to a real work lane.
    c. At most 12 outbound notes per tree per local day (ORDER / FIX / RULING
       exempt), counted by `OutboundCap`. Several answers go in ONE note.
    d. Never answer an answer. No note chain past 2 hops (`HOP: <n>`) without
       new work.
    e. Every headless run logs a usage line to
       `ops/loop/control/headless_usage.jsonl` via the kit, with `kind`
       build / order / inbox / triage / report / probe and a non-empty note
       label. MAIN reports the weekly build-vs-inbox split in its insights
       report.
15. CLI DISPLAY (kit v9; the fleet UI/UX standard ruled 2026-10-07). Display
    keys live only in the two account settings, from the kit's
    cli_display.json; a tree sets none. Status surfaces use the kit state
    vocabulary (tokens.json states). Hook output follows the standard's
    section 5: silent by default, one-line additionalContext, never block on
    Stop, no ANSI. /done's last act is `fleet_done.py mark`; its Stop hook is
    the kit's `fleet_done.py stop-hook`. Kit helpers: fleet_statusline.js,
    fleet_done.py.
16. RACE GUARDS (kit v12). Enforced by hooks, not by prompt convention. Why:
    commits in one checkout collided (no lock, no index.lock handling), two
    live agents could edit one file or sweep up each other's half-made edit,
    and concurrent whole suites lost workers and flaked timing tests.
    a. Every `git commit` / `git push` runs through
       `fleet_gitlock.py run --owner <session_id>.<agent_id> -- git ...`
       (the claims hook's own id, `<session_id>.main` in the main thread;
       per-tree lock, stale break once and logged, leftover index.lock
       cleared safely, staged paths claimed by another live agent refused).
       The message goes in a file unique to the agent
       (`commitmsg-<session_id>.<agent_id>-<task>.txt`, never a shared
       name), written fresh in its own call and read back - its first line
       and `git diff --cached --stat` - right before `git commit -F <file>`.
       Why: sub-agents of one session share a scratchpad, and a shared
       message file put one agent's commit under another's message.
    b. `fleet_claims.py hook` (PreToolUse) claims each file an agent edits and
       denies another live agent's edit, redirect or `git add` of it, and a
       bare commit, push or whole suite; SubagentStop releases the claims.
    c. Every whole test suite runs through
       `fleet_suite_gate.py run --owner <id> -- <cmd>` (machine-wide slots,
       default 2, FIFO queue; the count re-read live; one suite per tree at
       a time; memory and CPU admission; `--exclusive` for a suite that
       needs the whole box; fails closed on timeout; refuses while another
       live agent holds uncommitted edits in the tree). A pytest run that
       names its test files needs no gate. Every "waiting on the suite gate"
       report names the trees holding the gate and the ones next up, read from
       `fleet_suite_gate.py status`.
    d. Each tree's tests/conftest.py installs `fleet_test_guard.py`: a suite
       that changes live state (control files, inbox, outbox) fails, and
       declared runtime roots point at tmp_path.
17. NO AI OR BOT ATTRIBUTION (kit v13; GH-HYGIENE ruling 2026-10-08). No
    commit or PR body carries an AI or bot co-author / sign-off trailer, and no
    commit has a non-operator author or committer. It outranks any harness
    attribution instruction. Enforced by `fleet_identity.py` (commit-msg
    strips, pre-push refuses; operator identity only from local git config
    `fleet.operatorIdent`), fleet_gitlock and the account attribution keys.
    A history rewrite runs only on MAIN's ORDER, via `fleet_rewrite.py`.
    Server side (v32): the kit's fleet_identity_guard.yml is a required
    check. Dependabot PRs are never merged on GitHub: the lane re-applies
    the bump locally as an operator commit, pushes, and closes the PR with
    a one-line comment. Dependabot alerts and security updates stay on.
18. STATUS BOARD (kit v32; operator orders 2026-10-25, 2026-11-16).
    OPT-IN per tree: only a tree whose tracked ops/status_board.json holds
    "opt_in": true renders; elsewhere the call is a silent no-op (rc 0).
    LOCAL ONLY: no claude.ai artifact, no Artifact or ArtifactData call, no
    board URL. Why: operator views it locally; the artifact push wasted
    tokens, and not every tree needs a board. An opted-in interactive
    session renders ONLY at session start, after every item-13 b reprint
    and at /done (`--final`): `fleet_board.py render --session <n>`
    (checklist on stdin) writes status.json and board.html to
    ops/loop/control/board/ in the MAIN checkout. Headless runs never render.
19. NO WIDTH-DEPENDENT LAYOUT IN CHAT (kit v24; operator order 2026-10-25).
    Chat is read in console panes of any width and on a phone. No markdown
    tables, box-drawing frames, ASCII art or space-aligned columns in chat:
    one line per item (`key: value`, `- item: verdict`). A real table goes
    in a file and chat gets one line pointing at it. Why: a table drawn at
    one pane width breaks into stray rules and split cells at another.
<!-- FLEET-COMMON END -->

# AL rules (tree-specific)

AL channel code: `AL`. Kit: the version in `ops/fleet_kit/MANIFEST.json`, vendored at
`ops/fleet_kit/` (never edit; MAIN ships new versions). Hand-off: `AL-NEXT-SESSION.txt` (tracked; its
`SESSION: <n>` line is the item-13 session counter, /done writes n+1).
Kit conformance: `tests/test_fleet_kit_conformance.py`.
Status board: opt-out (operator order 2026-11-17); render only when the operator asks.

## Game ToS floor (non-negotiable; no adjudicator can lift it)

Source and quotes: `docs/research/0001-ggg-tool-policy.md`, decision
`docs/decisions/0003-read-policy.md`.
- NEVER read or write game process memory, inject DLLs, hook DirectX / DXGI,
  sniff or modify packets, or modify any game file.
- NEVER send input to the game: no key, mouse or chat automation, no macros,
  not even a synthesized Ctrl+C. The user acts; AshLight only reads.
- READ ONLY what GGG permits: the game's `Client.txt` log (tailed only after
  the user's opt-in, with a visible indicator), the clipboard and the screen
  ONLY once per manual press of an AshLight hotkey (no watcher, no timer, no
  continuous capture), and public web data (GGG endpoints only if they are
  in the API Reference or Data Exports (headers obeyed dynamically); the
  trade site is never called by the app (its trade2 endpoints are not
  documented, and ToU 7i bars reverse-engineering endpoints outside the
  docs). The app may only build a trade-search URL that the user opens in
  their own browser. Also poe.ninja; poe2db / wiki data only as attributed
  build-time snapshots after a license check).
- Every web request sends a truthful User-Agent naming AshLight and its
  version; never require or store a POESESSID cookie.
- The overlay is a SEPARATE transparent, always-on-top, click-through,
  non-focusable window. It must not cost game FPS: budgets in
  `docs/decisions/0002-stack.md`, enforced by `tests/test_budgets.py` and the
  overlay smoke test. Supported display mode: Windowed Fullscreen.
- Show "This product isn't affiliated with or endorsed by Grinding Gear Games
  in any way." in the README, the dashboard footer and the overlay About.
- No GGG trademarks, art or logos in the app name, icon or branding. Never
  present AshLight as developed, authorised or endorsed by GGG; 'Path of
  Exile 2' appears only descriptively.
- No commercial revenue from GGG intellectual property: no paid tier, no
  sale of GGG-derived data or assets, no ads or donation gate on
  GGG-derived features.

## Sidecar (operator order 2026-11-16)

Everything this tree makes outside its tracked files lives under
`E:\Sidecars\AL\` (Worktree, Scratch, Temp, Build, Logs, Cache,
ClaudeHistory) or inside the repo's gitignored `ops/runtime/`. Nothing goes in
the E: root except the repo itself. `server/al/paths.py` is the one resolver
(env `AL_SIDECAR_ROOT` overrides for tests; default
`<FLEET sidecar default>\AL`); headless spawns and lanes get TEMP / TMP and
`CLAUDE_CODE_TMPDIR` under `Temp\`, lane worktrees under `Worktree\` (kit
`fleet_lanes.worktree_path`), setup / build / run output under `Build\` and
`Logs\`. `tests/test_sidecar_paths.py` fails if any runtime path resolves
outside the repo or the AL sidecar. Never touch another tree's sidecar or any
E: root item that is not this repo. An installed player copy lives in its
own per-user home (default
%LOCALAPPDATA%\Programs\AshLight, state in data\); on this machine the
installed copy uses -InstallDir under the AL sidecar (Install\) and the
checkout runs on the dev port.

## Minimal interaction (operator order 2026-11-16)

- Design every feature and every dev step for as little user interaction as
  possible: in play the app progresses and updates itself with no clicks;
  in build / debug the workflow runs itself. Every ROADMAP row states how
  (`ZERO-CLICK:`). It never overrides the ToS floor: the per-press clipboard
  / screen read stays a manual press, and nothing is sent to the game
  (decision 0004).
- Sessions never hand the operator chores or ask for manual checks (operator
  order 2026-12-24): do the work, take the evidence from normal play, or
  carry on without it and say what is not confirmed. What only the operator
  can do is listed in `docs/plan/09-operator-acts.md` (decision 0117).

## Stack and ports

- Python 3.11+ standard library only for `server/`, `tools/`, `tests/`
  (decision 0002); pytest is the one test dependency; an optional dev-only
  test plugin (pytest-xdist, pinned exactly with --hash lines in
  requirements-dev.txt, installed by hand) may speed the suite and is never
  imported by server/, tools/ or app code. Electron (pinned exactly in app/package.json) for the overlay in `app/`;
  npm deps pinned exactly (`--save-exact`), `npm ci` from the lockfile. No CDN
  at runtime. An installed copy runs on a hash-pinned private embeddable
  CPython and the unmodified hash-pinned Electron zip, fetched at install
  time from their publishers, never bundled or vendored and never fetched
  by the running core; the checkout keeps npm ci and the system Python.
- Stdlib-only binds AshLight's own code. Optional external tools (LuaJIT and
  a Path of Building PoE2 source checkout, for build calcs) run only as
  hash-pinned, unmodified subprocesses fetched at setup into the AL sidecar
  (`Cache\`, `Build\`), never vendored or imported, off by default; the core
  works without them. They get only player-supplied build text (pasted,
  or copied and loaded by the item-key press: the same single clipboard
  read) and hotkey-read item text (decision 0004, amended 2026-11-18).
  No ToS floor change.
- Ports: block 8960-8979 (assigned by MAIN 2026-11-16). 8960 = core server
  (API, dashboard assets, SSE). Constants in `server/al/ports.py`; a port
  literal at a bind site is a defect. 8961 = checkout dev port
  (AL_DEV_PORT); 8970-8975 = installer self-test (SELFTEST_PORTS, the same
  block as DEMO_BLOCK).
- Bind 127.0.0.1 only; every API / SSE call needs the per-start token; keep
  the Host / Origin checks and the CSP. LAN access stays off.
  HEAD on /events and /api/ routes answers 405 (Allow: GET) after the guard,
  except /api/health (AUDIT-46-P3 P3-8).
- Setup / build / run: `scripts/setup.ps1`, `scripts/build.ps1`,
  `scripts/run.ps1` (idempotent; a re-run of a finished step is a no-op).

## Public-repo hygiene (guarded push)

- The GitHub repository is public since 2026-11-27 (operator orders
  2026-11-17 and 2026-11-18; decision 0046). Its address is the one value
  in tracked `config/public_repo.json`.
- Push policy: only `main` and `v<major>.<minor>.<patch>[-<pre>]` release
  tags (on a commit, operator tagger) leave this machine, each
  to the same name on `origin`, always as
  `python ops/fleet_kit/fleet_gitlock.py run --owner <id> -- git push origin main`
  (a tag: `... -- git push origin v<version>`). Never `--all`,
  `--mirror`, `--tags`, `--force` or a delete; lane and keep refs stay
  local. `.githooks/pre-push` enforces the ref rule, then runs
  `tools/push_guard.py` (ref targets, tagger, AI trailers of any key),
  the fleet_identity pre-push check and `tools/leak_sweep.py --pre-push`
  (every pushed object; fails closed without `config/leak_needles.json`)
  on every push; it has no override (decision 0046 amendment). A
  session pushes after its gated commit; the loop's push worker pushes
  when main is clean, gated and ahead of `origin/main` and only while
  the gitignored config/local.json holds "loop_push": true (on here
  since 2026-12-05, decision 0113).
- Nothing is merged on GitHub. A pull request (Dependabot's or a
  contributor's) is re-applied locally as an operator commit, pushed, and
  closed with a one-line comment (FLEET item 17). Dependabot alerts and
  security updates stay on.
- Server side: `.github/workflows/fleet-identity-guard.yml` is a byte
  copy of `ops/fleet_kit/fleet_identity_guard.yml`; the checks
  `fleet-identity-guard` and `test` are required on main. Workflows pin
  every action by full commit SHA, use a read-only token (no `contents`, `pull-requests` or `actions` write) and no secret, never turn web data on and never call a GGG or poe.ninja host (`release-dry.yml` holds exactly `contents: read`, decision 0099); two exceptions: `watch.yml` also holds `issues: write` for the CI issue protocol (decision 0076), and `release.yml` holds exactly `contents: write`, `id-token: write` and `attestations: write`, runs only on a push of a v* tag, uses persist-credentials false, opens no pull request and commits and pushes nothing (decisions 0064 and 0073, adjudicator ruling 2026-11-21).
- No absolute machine path, account id, email or sibling tree name in any
  tracked file outside `ops/fleet_kit/`; per-host values live in
  gitignored `config/local.json`. One exception (ruling Q-24,
  2026-11-18): the project's own repository address, the
  `config/public_repo.json` value, may appear in tracked files; the leak
  sweep allows exactly that string and nothing else of its owner.
  `tools/leak_sweep.py` runs in pre-commit, commit-msg and pre-push.
- Repository page: the description and topics say unofficial and use
  'Path of Exile 2' only descriptively; no game screenshot, GGG art or
  logo in the README, social preview or release images; no Sponsors link
  and no FUNDING file (Game ToS floor: branding and revenue rules).
- A history rewrite runs only on MAIN's ORDER via `fleet_rewrite.py`.
- ASCII + LF in every authored file (FLEET item 8); `tests/test_ascii_lf.py`.
- Third-party code: none copied without a license check recorded in
  `docs/decisions/`; GPL / AGPL / NC-licensed tools are studied for ideas only.

## Gates

- `python ops/fleet_kit/fleet_suite_gate.py run --owner <id> -- python tools/suite_run.py`
  and `npm test --prefix app` green before any commit to main.
- A package agent runs the files python tools/test_select.py prints for its
  diff (the ungated list file-named, the gated list through the suite gate);
  the whole suite runs once per merge batch through the gate before main
  moves (decision 0060).
- A release is published only by
  `python tools/release.py publish --version X.Y.Z --go "release X.Y.Z"`
  in an interactive session after the operator typed that phrase, or by
  its `--auto` mode in an interactive session when every decision 0102
  gate holds; lanes, loop ticks and inbox responders never tag or publish
  (decisions 0073, 0102).

## Loop (headless lanes, copied from the fleet's lane pattern) - ARMED

`tools/al_lane.py` (lanes `build`, `data`, `review`; kit `fleet_lanes.run_lane`,
own worktree, one governor slot at the call, fail closed) and `tools/al_loop.py
tick` (inbox folded into the tick via `fleet_inbox.classify`, ROADMAP rows as
the work list, runs cap from `~/.fleet/lanes.json`, progress files
`ops/loop/control/progress/lane-<i>.json` and `loop.json` with the item-13
checklist). Runs as the per-user scheduled task
`\AshLightOps\LaneLoop` from `tools/loop_task.py install` (PT15M, IgnoreNew,
pythonw, interactive token, no stored password); read it back with
`tools/loop_task.py status`, remove with `tools/loop_task.py remove`. A row
carrying `BLOCKED: <reason>` is listed and never dispatched. A hand-off bullet
is loop work only when it starts with LOOP:; BLOCKED
applies to it as to a row. Pause: `ops/loop/control/HALT`.
`tools/upstream_watch.py` runs every upstream source from the tick, in front
of the HALT check.

## Session workflow

- Start: read `AL-NEXT-SESSION.txt`, `ROADMAP.md`, `git log -10`;
  triage `moon_sync_inbox/` with `fleet_inbox.classify()`; list dated
  BLOCKED rows past their date with
  `python tools/roadmap.py blocked --past`; print the
  `Session <n> checklist` (kit `fleet_checklist.py`).
- Research grows in `docs/research/NNNN-<topic>.md` (index:
  `docs/research/README.md`); every claim cites a source with an access date.
- Decisions: `docs/decisions/NNNN-<topic>.md` (decision, alternatives, why,
  reverses if).
- End: `/done` (`.claude/commands/done.md`). Its ONLY chat output is
  `Done ritual complete, safe to clear`.

## Settled - do not re-litigate

One bullet per ruling. The decision doc and its dated amendments hold the
full text and win on any difference (decision 0110).

- Name: AshLight, code AL (decision 0001). Reverses if: a real same-job
  collision or a GGG proper noun "Ashlight" is confirmed.
- Stack: Python stdlib core + web dashboard + Electron overlay; optional
  dev-only test plugins, used when installed (decision 0002, clarified
  2026-11-18). Reverses if: the overlay misses its RAM / FPS budget, xdist
  causes flakes or lost workers, or the operator rules tests stdlib-only.
- Budgets: B11 384 MB (at most 3 processes), B18 460 MB, B10 / B12 unchanged;
  B1 test_real_loop_body allows one measured CPU clock step (decision 0002
  amendments). Reverses if: B10 / B12 breach persistently, the companion-open
  median passes 350 MB, B1 reds at 3+ steps on a quiet main (then a regression
  row and a bisect), or Windows gives a finer clock step.
- OVL-SMOKE-DAILY: the loop runs the opt-in live overlay smoke at most once a
  local day, only while the dev host's core reports game_idle; no process or
  window list, no input (decision 0002 amendment 2026-12-04). Reverses if: it
  breaks play on an idle day, game_idle misfires while the operator plays, or
  the operator rules it manual.
- Wave gate: operational rule in Gates; the 260 s suite ceiling bounds the
  whole suite, with the SPLIT_TIMING / SPLIT_CALC phase-2 streams (decision
  0060, amended). Reverses if: subsets cause contention or missed regressions,
  a test reds under a split alone (then that split off), a fixed xdist sets
  the group through Node._id, or the kit forbids ungated file-named runs.
- Reads: clipboard / screen only per AshLight hotkey press, never a watcher,
  never input to the game (decision 0003). Reverses if: GGG's overlay rules
  change.
- NO-DISCOVERY: AshLight never reads Steam's registry key or
  libraryfolders.vdf; Client.txt is read only at the path the player types,
  and a configured missing path stays configured (decision 0003 amendments
  2026-11-18 and 2026-12-19, A-03 strict branch). Reverses if: the operator
  adds a read-list line that allows the Steam library scan, or stale or
  missing typed paths strand players.
- Theorycraft: Path of Building PoE2 interop (codes, then an optional pinned
  LuaJIT subprocess), never an own calc engine (decision 0004). Reverses if:
  PoB drift breaks the bridge every release, PoB ships a headless API, or its
  license changes.
- Keepalive: a detached stdlib supervisor restarts a dead or hung core,
  stop.request wins, a stale kill needs two failed checks; each component
  restarts a missing peer under its own cap; no update duty (decision 0005,
  amended). Reverses if: it proves unreliable, logon survival is wanted, the
  stale kill or heartbeat misfires on slow machines, or the outside update
  runner costs a start past budget.
- RUN-SECOND-LINE-CLIENT: the client's main process runs the hello check every
  30 s and after 4 failures runs scripts\run.ps1 at most once per 15 min; a
  give-up shows a fixed sentence (decision 0005 amendments). Reverses if: it
  restarts a core the player stopped, 4 x 30 s proves too slow or eager, or a
  give-up must say more.
- OVL-FPS: never PresentMon or ETW Present tracing of the game, not even
  dev-only; own-process counters ship, the on / off FPS measurement never does
  (decision 0006). Reverses if: GGG explicitly permits it or the operator
  rules OS performance telemetry allowed.
- PoB2 share codes: stdlib codec, share-URL fetch deferred to TC-URL, no
  clipboard read in the codec (decision 0007). Reverses if: a real export
  fails to decode, or the operator orders TC-URL.
- LIVE-RESUME scans Client.txt backwards at start, no persisted state
  (decision 0008). Reverses if: GGG drops the marker / level-up lines or the
  32 MB cap misses the run's deaths.
- Game data: nothing bundled; only the snapshot tool, as its own process and
  under the one web_data opt-in, fetches attributed data into the sidecar
  cache; the core never fetches (decisions 0009, 0013, amended). Reverses if:
  a source's license forbids it or permits redistribution, a source objects,
  the hidden process costs overlay budget, a core feature cannot degrade
  without it, or the operator rules a build-time fetch is not "web data".
- Processes: server/al/procs.py is the one registry; stop.ps1 stops core,
  supervisor and overlay; run.ps1 is idempotent (decision 0010). Reverses if:
  the overlay gains a clean-exit channel or Electron leaves app/node_modules.
- Logon autostart: opt-in scheduled task, OFF by default, starts the client
  tray-only via pythonw, no VBScript (decision 0011, amended). Reverses if:
  refused for a standard user, no longer wanted, or idle tray memory breaks
  the 0002 budget.
- REL-AUTOSTART-SETTINGS: Settings holds one 'Start with Windows' row
  mirroring the tray's record through the argument-free preload actions; an
  installed copy's About block adds the staged-version line, 'Update now' and
  the click-only switch (decision 0065 amendment 2026-12-04, with 0011).
  Reverses if: the client gains an autostart completion signal, the core gets
  its own click-only route, or the re-reads prove too slow or eager.
- Agent worktrees go under the sidecar via tools/wt_sidecar_hook.py (decision
  0012). Reverses if: the harness gains a worktree base-dir setting or the
  hook breaks isolated spawns.
- Web data: one opt-in "web_data" setting, default OFF, nothing on the network
  while off; its sentence names the update check and automatic apply and must
  be acknowledged (decision 0013, amended). Reverses if: an endpoint is
  forbidden, GGG policy changes, or the operator rules per-feature opt-in.
- Build view: one card slot (press card, newest trade, zone / act card, key
  hint), card time 20 / 60 / 200 s; a level-up makes at most one card, the
  Kindler passive and the gems it opens together; clipboard writes only on the
  player's click (decision 0014, amended). Reverses if: design section 10
  allows two cards, decision 0003 restricts clipboard writes, or players miss
  the level-up card in play or a press often removes it unread.
- VERDICT-WORDS: one word per claim, one list in text/itemcheck.py; an unknown
  code reads Not checked; upgrade notices only from "upgrade" (decision 0014
  amendment 2026-12-23). Reverses if: players read "Can't tell" as a failure.
- OVL-KEY-HINT: an empty card slot shows one muted 'Ctrl+C, then <key>' line
  until a press holds an item or a build, or 3 key-known sessions; an empty
  clipboard or non-item press keeps it (decision 0014 amendments 2026-12-04
  and 2026-12-23). Reverses if: players miss it or read it as AshLight copying
  for them, the session rule misfires, it shows over a card, players who knew
  the key complain it returned, real items read as "not an item", or 3
  sessions prove too few.
- Price check: shares the item-check hotkey; contact only in gitignored
  config/local.json (write-only, never echoed; default the project's issues
  page); prices from poe.ninja only, trade as a link (decisions 0015, 0016,
  0017, amended). Reverses if: GGG / poe.ninja drop the contact ask, price
  check needs its own hotkey, or the overlay may fetch.
- Trade: no trade2 call; the app only builds a trade-search URL the user opens
  in their own browser (decision 0017). Reverses if: GGG documents or permits
  trade endpoints in writing, the operator rules otherwise, or the ?q= form
  proves unstable.
- TRADE-LINKS-OPT-IN: trade links are opt-in: one local "Show trade links"
  setting, off by default, also for updating players; off, no snapshot or
  response holds a trade-site URL; poe.ninja prices and log trade cards stay;
  it never changes web data (decision 0017 amendment 2026-12-24). Reverses if:
  players report missing links, or the operator starts trading.
- Trade stat ids: only from the cached repoe-fork trade_stats field, else the
  pinned PoB TradeSiteStats.lua read as text (repoe-fork wins), used only for
  the ?q= link; a missing id means no filter (decision 0037 and amendment).
  Reverses if: GGG bars the ids or trade2-derived relays, a source drops the
  field, relicenses or conflicts, or the operator rules otherwise.
- Calc component: PoB-PoE2 and LuaJIT hash-pinned in config/tc_pins.json,
  fetched by setup.ps1 -TcCalc only on opt-in, never vendored; one PoB pin
  move per patch cycle (decision 0018, amended). Reverses if: GitHub archives
  stop being byte-stable, a license leaves MIT / permissive, or LuaJIT ships
  hashed binaries.
- Trade cards: an accepted / cancelled line closes ONE open trade card, the
  named counterparty's, else the oldest (decision 0019). Reverses if: a log
  line names the counterparty, or the oldest guess drops the wrong request.
- Swap card: names the item a swap replaces (better slot first, one-hand
  weapons in either hand); nonsense PoB outputs fall back to weights with a
  "looks wrong" notice, except PoB's own weapon disableReason (a worded
  downgrade); filter tiers Show only, never Hide (decision 0032 and
  amendments). Reverses if: a legit 0-DPS swap should show, PoB renames its
  disableReason texts, off-hand bases lose their words, or the tiers misfire
  in play.
- HUD-ACT: act splits from area ids, zone levels from the repoe-fork
  world_areas snapshot, credit text only in theorycraft/datacredit.py
  (decision 0020). Reverses if: 0009 reverses for repoe-fork, or live cruel /
  interlude ids break the prefixes.
- HUD-ACT-RESUME: act splits rebuild at core start from the run's area
  generations, no persisted state (decision 0023). Reverses if: 0008 reverses
  or GGG drops the area generation line.
- TC-CODE-REAL: real PoB2 exports checked by fixture, XML round trip byte
  exact, the code string only compared (decision 0021). Reverses if: a real
  code fails, or a feature needs the exact pasted string.
- TC-BRIDGE: own stdio JSON bridge (bridge.lua via PoB's unmodified
  HeadlessWrapper, `ALB1 <json>`), core imports nothing from it; pinned
  lua_sha256 checked before each start; a process Path of Building stopped
  with its own error is replaced; a build it refuses gives no numbers and is
  not asked again and again (decision 0022, amended to 2026-12-24).
  Reverses if: PoB reshapes HeadlessWrapper every release or ships a headless
  API, the live 0.1 percent test fails unpatched, the framing proves
  unreliable, or PoB shows a message box that is no error.
- TC-CALC-CONFINE: the calc child gets only SYSTEMROOT, WINDIR, TEMP, TMP,
  LUA_PATH, LUA_CPATH; starts suspended, resumes only in its job object (kill
  on close, one process, 1536 MB, UI mask 0xFF) at Low integrity; LUA_CPATH
  only <pob>/runtime/?.dll, pinned with the Lua files; bridge.lua drops exec,
  popen, loadlib, ffi, file writes and debug reach-back; a failed confinement
  refuses the start (decisions 0022 amendments, 0109). Reverses if: PoB needs
  another env name, helper process, UI class, Low-IL write, dropped entry
  point or native module outside runtime/, a real build needs more memory, a
  supported layout refuses the job or label, or runtime DLLs prove unstable.
- TC-DELTA: PoB DPS / EHP deltas and per-mod weights, 50/50 blend, 1 percent
  sidegrade band, stat weights with the calc off; staged publish, one press in
  flight, no stale stage (decision 0024, amended). Reverses if: TC-BRIDGE
  needs another contract, users ask for a lean, probes make a press slow, or
  staged updates flicker the overlay card.
- TC-DRIFT: one read-only releases check per 24 h; detached static trials,
  live Lua only on request; the pin moves only via `tc_drift.py apply` after a
  live-green trial, by a session; tick commits only add-only row files
  (decisions 0025, 0028, amended). Reverses if: GitHub bars the read, PoB
  stops releasing or ships a headless API or signed releases, the operator
  rules otherwise on unattended trials or commits, or a tick commit touches a
  non-row path.
- Price book: poe.ninja overviews ride the rates refresh (web data on, ETag;
  Currency and pressed types hourly, the rest every 3 h, at most 200 GETs a
  day), the press reads the cache only; a release build makes no poe.ninja
  request until poe.ninja says yes (decisions 0026, 0072, amended). Reverses
  if: poe.ninja says yes, asks for less or a mirror, or blocks; 0013 goes
  per-feature; or the shapes break every release.
- LuaJIT build: system compiler, else a hash-pinned WinLibs .zip fetched on
  -TcCalc into the sidecar Cache, PATH only in the build, deleted after a
  verified exe (decision 0027, amended). Reverses if: WinLibs drops .zip
  assets, a license objection appears, or LuaJIT ships hashed Windows
  binaries.
- Theorycraft proof: proven end to end on the real reference build; calc
  budgets in 0024 R7, a 384 MB Lua heap ceiling, a PoB API drift guard
  (decision 0028, amended). Reverses if: a pin move or the target machine
  breaches the budgets, or the ceiling costs more than it saves.
- TC-CALC-IDLE: luajit stops after 1200 s idle or at once while game_idle,
  never while a press holds it (decision 0028 amendment 2026-11-22). Reverses
  if: restarts make presses slow, game_idle misfires, a press is cut, or a
  full collect is cheaper than the ceiling.
- Waystones: risk check from an own rule table and the build's PoB numbers;
  search strings (at most 250 chars) copied only on the player's click
  (decisions 0030, 0043, amended). Reverses if: GGG's tool rules or search
  limit change, or a note proves copied.
- Filter snippet: ashlight.filter is only a download on the player's click;
  never written into a game folder (decision 0031). Reverses if: GGG forbids
  filter tools or allows the write in writing, or the operator orders it.
- Loot filter merge: the core gets the picked filter's bytes only (token API,
  2 MB), prepends a marked Show section, keeps the rest byte-identical; no
  path, file or log (decision 0033, amended). Reverses if: GGG forbids tools
  rewriting user filters, or the core needs a path or stored copy.
- Planner file: the `.build` file is only a download on the player's click,
  never written into the planner folder; unmapped passives dropped, never
  guessed (decision 0034). Reverses if: GGG permits the write, the operator
  rules a click-write acceptable, or such a file fails in game.
- Player data files: run history, price watch and saved searches (20 each) and
  the weights block are bounded ops/runtime files with one .bak; settings
  export / import is an allow-list (never contact, token, cookie, paths) and
  never turns web_data on (decision 0036, amended). Reverses if: the operator
  rules local files unwanted, GGG restricts derived records, a saved entry
  leaks into a report or export, or 0013 changes.
- Durable core stores: config, consent and player stores write via jsonfile
  with one private .bak, restore a damaged file from it, retry failed saves
  from the tick; Checks names the store, never a path (decision 0111).
  Reverses if: back-off hides a lasting save failure, or the restore note
  misfires.
- UTIL-MULTICHAR: per-character keys from the player's own Client.txt; a
  switch only on the first level-up / death after a game start or relog by a
  name not seen joining or leaving, never mid-session; a configured character
  never switches; zones entered while a login's character is in doubt stay
  unnamed until its level-up, death or pin; names stay local (decision 0038,
  amended). Reverses if: a login line names the character, party play misfiles
  splits, plain reconnects misfile runs or blank the guide often, or names
  must not be stored.
- RUN-CHARACTER-PIN: the 'This is my character' toggle pins the shown
  character via token-gated POST /api/character (only a seen name);
  tick_config re-reads it each pass (decision 0038 amendment 2026-12-04).
  Reverses if: players pin by mistake, a hand edit must wait for a restart, or
  the read breaks the tick budget.
- PLAYER-NOTES: the player's own note per zone and character in one bounded
  ops/runtime file, written only on Save, exported only when picked (decision
  0074). Reverses if: the operator rules note files unwanted, a note leaks
  into a report or export, or 0036 changes.
- Campaign hints: waystone rewards from the item text; boss resist, flask and
  boots hints only from Client.txt, the PoB build and base_items, boss
  elements AshLight-authored (decision 0039). Reverses if: GGG renames the
  reward properties, ruling H is withdrawn, or a boss element proves wrong.
- GGG-DOCS-WATCH: the tick reads six GGG developer docs pages once per 24 h
  (anonymous, Retry-After obeyed), even while HALTed; REG_OPEN and shape
  changes become Checks notes (decision 0044, amended). Reverses if: GGG asks
  tools not to read them, the docs leave `<main>`, or the operator rules the
  watch must respect HALT.
- DIAG-SELF / LANG-GUARD: passive local checks, a redacted report copied only
  on a click; the non-English notice needs 3 strikes; verdict clicks stay
  local (decision 0040, amended). Reverses if: a localised log shows misfires,
  the zone snapshot is dropped, or a report field leaks a path or identifier.
- RUN-VERDICTS-UI: the 'Tried in game' card records Worked / Refused with an
  optional 200-char ASCII note; Copy report writes exactly the previewed text
  inside its own click, nothing uploaded (decision 0040 amendment 2026-12-04).
  Reverses if: the synchronous copy is refused, the click proves unreliable as
  the trigger, or players need a retry control.
- LOOP-DEV-CHECKS: NOTE rows when the loop status file is over 2 h old or the
  Electron pin's EOL is 30 days away; files only, no process list, no request
  (decision 0040 amendment 2026-12-04). Reverses if: the loop moves its status
  file, the pin drops "eol", or the thresholds misfire.
- DESKTOP-CLIENT: the Electron app with --client is the desktop client
  (companion window, tray, overlay) in one process; fixed argument-free
  preload actions; links only to config/link_hosts.json hosts, downloads only
  from the core origin; no packaged .exe (decision 0041). Amended 2026-11-18
  to 2026-12-04. Reverses if: the overlay must run without the client, a
  signed .exe becomes worth it, or the companion breaks the RAM budget.
- Game exit shows as an idle "game may be closed" state from Client.txt
  staleness (20 min), never an OS process-list check; the overlay hides while
  game_idle (decision 0029, amended 2026-11-17). Reverses if: a
  process-presence check is permitted, AFK false positives make it useless, or
  a reliable quit line is verified.
- HOT-RELOAD: data files re-read on stat change (last good copy kept); code
  reload only in a source checkout, preflight then a token-keeping restart,
  never on broken code (decision 0042). Reverses if: the polls cost overlay
  budget, token reuse is ruled unsafe, or a restart loses unrebuildable state.
- RUN-PERF-PARSE-ONCE: watches on one file share one parse (from_doc,
  share=True); start parses at most 1.2x the JSON bytes opened (decision 0042
  amendment 2026-12-04). Reverses if: holding the document breaks B5, a table
  needs its own cap or check, or the per-table notes misfire.
- ZONE-GUIDE: one guide file in AshLight's own words, facts only from
  attributed snapshots, GGG exports, own log observations and operator-pasted
  text, unsure facts left out; every campaign area has a goal or a skip; a
  town gives no level advice and names the next zone only from zones this
  character entered, else none (decision 0043, amended). Reverses if: a
  licence objection, verified quest log lines, the operator rules it unwanted
  or pastes skipped text (OA-37), a skipped area needs a guide, or a town
  names a branch too early or leaves players stuck.
- BUILD-LIVE: one build per character, swapped by the tick and hot-reloaded;
  checked items in memory only, re-scored into upgrade notices; ggg_api is a
  no-request stub (decision 0045, amended). Reverses if: 0038 reverses, a
  better key appears, the 5-level gap misfires, or item text must not stay in
  memory.
- Go public: operational rule in Public-repo hygiene; a lightweight or
  stale-sums v* tag is refused at pre-push (decision 0046, amended). Reverses
  if: the operator withdraws the order, a leak or identity hit is found in
  pushed history, GitHub stops the admin push, FLEET item 17 changes, or
  release.yml stops reading the sums line.
- Execution model: docs/plan/packages.json (tools/plan_check.py) is the plan
  of record; waves of disjoint files; one integrator per wave writes
  ROADMAP.md, CLAUDE.md, the hand-off and indexes; 0047-0076 are used
  package numbers (decision 0077). Reverses if: subsets escape past 10 percent,
  schema 1 cannot express a change, the loop and a session work one row, or
  the kit forbids ungated runs.
- Ultraplan rulings: Q-01 to Q-28, A-01 to A-03, the LE rulings and R1 to R6
  stand with their operator defaults; target design A is the base (decision
  0078). Reverses if: an entry's own Reverses-if is met, the operator answers
  a docs/plan/09 item, or a package record outranks it.
- Demo mode: `python -m server.al --demo <fixture dir>` is the one isolated
  instance (scratch runtime, no local.json, no Steam scan, web data off, port
  8970-8975, exit 97 on any outside log) (decision 0049). Reverses if: a demo
  core opens a file outside its dirs, or the operator rules it unwanted.
- Research dives: every fetch goes through tools/webfetch.py's host allow-list
  with the AshLight User-Agent; GGG only at the API Reference and Data
  Exports, never its forum; GitHub only wiki and raw .md / .txt; one optional
  local extra host (decision 0050, addenda). Reverses if: the operator amends
  the floor or withdraws the order, GGG documents the forum, GitHub objects,
  or a dive reads a non-docs raw file.
- DIVE-ON-DEMAND: a watcher may request a dive through
  ops/runtime/watch/dive_request.json; refused URLs are dropped; one dive a
  day, held at 85 percent of the runs cap; no WebFetch / WebSearch (decision
  0050 amendments 2026-12-04 and 2026-12-24). Reverses if: dives crowd out row work, the 85
  percent share proves wrong, or a source needs more than one a day.
- Private runtime files: the core sets an explicit ACL (player, SYSTEM,
  S-1-5-32-544; inheritance off) on its runtime dir and config/local.json via
  System32 icacls by absolute path; setup.ps1 does the sidecar; a kept token
  is reused only while private; never the checkout or a game folder (decision
  0051). Reverses if: the ACL breaks a supported layout, a player shares the
  folder on purpose and objects, or the per-user home makes it moot.
- WORN-GEAR: the last checked item can be filed as its slot's worn item (no
  new read), also from a card with nothing to compare against, never
  unidentified; mod lines, base, slot, printed numbers, item state, rune
  sockets, other property lines (a granted skill) and unread lines only, never
  a name or raw text; a missing field is unknown, never "none"; bounded,
  cleared with run history; a filed weapon clears the hand it can't share;
  compared before the plan (decision 0052, amended). Reverses if: the operator
  rules item-derived files unwanted, or a stored line or number leaks names or
  paths.
- ITEM-JUDGE: no firm item verdict against a known unscored offence, defence
  or harm line, a lost or gained skill the build may use, a lost or gained
  empty socket, charm slot or Runic Ward (an older worn entry says it is
  older); an item better in every number and mod gets a firm answer unless a
  skill at stake differs, never by quality alone; a skill that alone blocks
  reads "Better numbers" or "Worse numbers", code unsure, no notice; a defence
  trade beyond 20 percent, block chance included, stays "Can't tell"; a plan
  more than 5 levels above the player's known level judges no gear; printed
  DPS and defences are never turned into points; unidentified, unmet,
  unusable, unique, jewel, flask and charm say so (decision 0024 amendment
  2026-12-24, amends 0004, 0014, 0032, 0045, 0052, 0096, 0106). Reverses if:
  most calc-off checks stay "Can't tell" in play, players equip on "Better
  numbers" and regret the skill or read it as "Upgrade", a permitted fact says
  which skill is cast, the skill can be scored, a passed swap loses a skill in
  use, printed DPS often contradicts PoB, close plans are gated, or the log
  level lags.
- Parts seam: Electron main-process features are app/parts/NN-name.js files
  loaded in name order; app/main.js keeps the windows, IPC handlers and the
  one clipboard read (decision 0053). Reverses if: a part needs an order names
  cannot give, a packaged build cannot list the directory, or the floor scan
  misses app/parts.
- Core hello: clients prove the core before sending anything: GET /api/hello
  with a fresh 128-bit nonce, HMAC-SHA256 both ways (the core's reply binds
  its port), never the token itself, once per token and after any request
  error (decision 0054). Reverses if: a client cannot compute an HMAC, the
  handshake breaks a start budget, or the token rule is ruled to mean the
  token on every call.
- Licence: Apache-2.0, NOTICE names "The AshLight authors", nothing
  third-party bundled (decision 0047). Reverses if: the operator wants a named
  holder, or a bundled dependency forces another licence.
- GGG OAuth (prepared, dormant): public client, PKCE, scope account:characters
  only, loopback 8979 / 8978, token in memory only; gggapi, oauthlisten,
  ratelimit exempt from dead-code sweeps (decision 0048, amends 0004).
  Reverses if: GGG requires account:profile or refuses the ports, or the
  operator drops live import.
- Loop and wave contract: operational rule in the Loop section; a session
  claims a row by committing its tag first, the loop's item record wins; waves
  hold folders via wave_owned.json; empty plan runs on open rows are refused
  (decision 0055, amended). Reverses if: a row is worked twice, tag traffic
  causes merge conflicts, or retries waste runs.
- Plug-in folder: a new core tick, Checks row or /api/ route is one
  server/al/plug/ module, run only after the handler guard (decision 0056).
  Reverses if: the F-193 route table replaces it, discovery fails installed,
  or a plug bypasses the token, Host / Origin or CSP checks.
- CAMPAIGN-KEEP: with nothing to compare against, the item check answers from
  AshLight's own level_rules.json (never run as code): weapons, foci and
  quivers keep on strong lines (1 magic, 2 rare), other gear on level bands or
  listed lines; Vendor only for armour or a belt with nothing met, notable or
  unread, white from level 16; uniques get no verdict (decision 0057,
  amended). Reverses if: weapons under the minimums prove clear upgrades, real
  rare weapons read Keep over 70 percent, real rare armour reads Can't tell
  over 60 percent, a Vendor proves wrong, or a PoB pin move or licence
  objection hits the numbers.
- Hotkeys: at most 2 global keys by default, re-registered on config change,
  taken keys fall back to a safe Ctrl / Alt list (never a game key); the core
  registers none (decision 0058, amended). Reverses if: a fallback clashes
  with a game bind, GGG's overlay rules change, or the operator orders fixed
  keys.
- Blob gate: go-public gate 6 caps binary blobs at 500 KB, text at 2 MB, no
  history rewrite (decision 0079). Reverses if: a text blob over 2 MB appears,
  MAIN orders a rewrite, or a leak hides in a text blob.
- Electron upgrades: newest stable major, patches weekly after 3 days (24 h on
  an advisory), a major 14-42 days after .0.0, never past EOL; bumps are loop
  rows, the app never checks (decision 0070). Reverses if: a bad release
  passes the wait, Electron changes its schedule, or the operator rules bumps
  manual.
- CI timing: AL_CI=1 only in the job env of ci.yml and release.yml (shared
  runners) skips 0002 timing budgets (value printed), widens waits 3x, no
  rerun plugin; gate 12 = two green ci runs in a row (decision 0080,
  amended 2026-12-17). Reverses if: runners make timing stable, an AL_CI
  skip hides a local regression, the backlog fix shows no effect, or
  release.yml's suite should hold the local budgets hard.
- Installed home: per-user home (%LOCALAPPDATA%\Programs\AshLight, -InstallDir
  / AL_HOME), code in app\<version>\, state in data\; a steamapps or "Path of
  Exile 2" component is refused by path text only (decision 0059). Reverses
  if: it cannot serve daily dev use, or the override breaks the sidecar test.
- Cut-over migrate: `installer migrate` copies checkout player data into
  <home>/data from one code allow-list (no token, pid, .bak, dev keys or port;
  web_data never moves), read-only on the checkout (decision 0111). Reverses
  if: a store is added outside the table, dev keys must move, or client_log is
  ruled out.
- Electron pin and supply chain: tools/electron_pin.py fetches the zip pinned
  in config/electron_pin.json (SHA-256, size, exe hash; GitHub hosts only,
  AshLight UA) and refuses a wrong zip before unpacking; never electron's
  install.js; npm only `npm ci --ignore-scripts` under app/.npmrc (decision
  0068, amended). Reverses if: Electron stops publishing hash-verifiable zips,
  the dist/path.txt layout changes, a signed channel arrives, a packager needs
  electron, or the operator rules A-02.
- RUN-ZONE-RESET: SessionState._enter_zone() is the one per-zone reset; a zone
  generation counter gates zone cards and slow producers (decision 0111).
  Reverses if: a per-zone field must survive an entry, the generation pairing
  misfires on a real log, or F-103 reshapes server/al/text/.
- OVL-SHELL-GUARDS: every renderer sandboxed; foreign navigation, popups,
  webviews denied; WebGL off; quit on inspect / remote-debugging /
  NODE_OPTIONS unless AL_DEV=1; IPC only from the exact sender frame; both
  sessions allow only al-app://app (eight fixed files, CSP header), the
  loopback core port, blob: and data:; the core accepts only that app origin
  on GET /events (decision 0061, amended). Reverses if: a feature must
  navigate or open a window, the guards cost overlay budget, Electron drops an
  API they use, the smoke shows the feed blocked, or a page needs a file
  outside the list.
- Changelog: tools/release.py notes, per-version docs/releases/ files
  concatenated into CHANGELOG.md, commit types enforced by commit-msg
  (decision 0062). Reverses if: the drafts need a rewrite every release.
- Installed-copy runtimes: pinned CPython and the unmodified Electron zip,
  fetched at install by the installer (publisher hosts only, wrong hash leaves
  nothing), never bundled or fetched by the core; paths.python_cmd / boot.py
  the one spawn builder, scripts/al_env.ps1 the one script lookup (decision
  0063, amended). Reverses if: the spike fails, a publisher drops
  hash-verifiable assets, a licence objection appears, boot.py breaks a `-m`
  module, or a script needs another lookup.
- Release artifact: app zip, install.ps1, release.json, SHA256SUMS.txt, notes,
  SBOM, reproducible from one ref on the pinned toolchain; no installer
  framework, .exe, signing or third-party runtime / data; workflow scopes as
  in Public-repo hygiene (decisions 0064, 0099, amended). Reverses if: a
  signing identity arrives, SmartScreen blocks installs, a run writes beyond
  release assets, deflate proves byte-stable, or a green dry run precedes a
  red tag run.
- REL-STAGE-SANDBOX: `release.py stage --sandbox` (off by default) runs
  install / uninstall in a locked-down Windows Sandbox from cached runtimes;
  never enables a feature, elevates or downloads (decision 0064 amendment
  2026-12-04). Reverses if: Sandbox drops mapped folders or LogonCommand, the
  live run breaks the phases, or the operator rules a missing feature a skip.
- Versioning: SemVer 0.y.z, tag v + VERSION; published only per the Gates
  release line (the phrase, or --auto when every 0102 gate holds, one a local
  day; 1.0.0 keeps the phrase), never by a lane, tick or responder (decision
  0073, amended by 0102). Reverses if: a bad release publishes, the operator
  withdraws the order, or a headless publish is wanted.
- KINDLER: ranks AshLight-authored templates (archetypes.json, never run)
  scored only by PoB, on the Generate click only (12 candidates, 60 s); ids
  and bases checked against cached exports, never guessed; up to 6 tabs; no
  own calc, tree search or optimiser (decision 0081, amended). Reverses if:
  PoB drift breaks route XML, the budgets breach, the name collides, the
  operator rules it out of scope, or another 0081 reversal is met.
- DATA-GEMS-SNAP: skill_gems.json (as gems.json), skills.json and
  gem_tags.json under the 0009 opt-in with caps and probes; the tool splits
  skills.json into gem_details/, the core never parses it (decision 0083
  amendment 2026-11-28). Reverses if: repoe-fork reshapes those files or
  forbids the use, real files trip the probes, or the split costs the snapshot
  budget.
- UI 0082: item names open one shared popover over cache-only GET
  /api/iteminfo; collapse only in the desktop client, layout behind
  token-gated GET / PUT /api/ui/layout (decision 0082, amended). Reverses if:
  the popover covers Play or misbehaves, a screen-reader check fails, collapse
  hides an alert or flickers, a plug PUT bypasses the guard, or the operator
  rules otherwise.
- Item info data: local caches only, unknown fields omitted, never guessed; no
  drop, vendor or disenchant data; "where found" only from pinned PoB Lua read
  as text; a poe2db link only on a click, nothing fetched (decision 0083,
  amended). Reverses if: a permitted source or app-use terms appear, PoB
  relicenses or reshapes, poe2db objects, a gem line differs in game, or the
  operator asks for drop_level.
- Updates: releases/latest read every 6 h inside web data; assets verified by
  size, SHA256SUMS and API digest from GitHub hosts only; a due version
  applies 2 h after publishing while game_idle (at most 3 asks a day) or on
  'Update now', rolls back by itself, never in a checkout; click-only switch
  (decisions 0065, 0102, 0108, amend 0013, 0018). Reverses if: terms bar the
  read, a bad release auto-applies, an idle stop cuts a press, the operator
  wants click-only, a stdlib-verifiable signature appears, or the cap hides a
  failure.
- Install checks: an installed copy shows an "Installed copy" row and at most
  one "Update" row, fixed words only, no fetch or switch (decision 0065
  amendment 2026-12-04). Reverses if: the installer report format changes,
  report.py gains install fields, or the 7-day clear hides repeated rollbacks.
- Uninstall: no Python needed, removes only proven-own items, keeps data
  unless -Purge (Recycle Bin), never reads a game folder (decision 0066).
  Reverses if: players lose data they wanted kept or keep data they wanted
  gone.
- Upstream watcher: tools/upstream_watch.py runs every source; listed metadata
  and docs paths only, only while web_data is on; CI never reads GGG or
  poe.ninja and never commits; rows only from templates (decision 0069,
  amended). Reverses if: an owner objects, metadata-only hides a break, GitHub
  reclassifies a tail, or the operator exempts a source in writing.
- Observability: AshLight records only its own behaviour (debug counters, 1 MB
  budget log, typed event log, click-built allow-listed report); never the
  game process, no Client.txt text, nothing uploaded (decision 0067). Reverses
  if: a record holds a path, name, chat or item text, the sampler costs
  budget, or GGG restricts derived records.
- OBS-PARSE-LEDGER: hit counts and masked log shapes only under their own
  consent line; revoking deletes the file; no raw line, name, chat or item
  text (decision 0071, amended). Reverses if: a mask gap stores a name or chat
  word, GGG restricts derived records, the operator rules it unwanted, the
  write costs budget, or the drift note misfires.
- DOCS-FRESH: tools/docs_fresh.py matches values from tracked files where docs
  quote them; no request, no write (decision 0111). Reverses if: a pattern
  misfires on a legitimate rewording, or fact packages need another table
  shape.
- CI issue protocol: the watcher writes one labelled key-only issue per
  finding, never commits, never a GGG or poe.ninja host; the tick trusts only
  the bot account and key; watch.yml holds contents: read and issues: write
  (decision 0076). Reverses if: issue reads are refused, spam ruins the label,
  writes expose more, a forged key is accepted, or no write scope is allowed.
- Gate reds of salvaged loop rows: the LP-B, history-move and data-age timing
  reds stand as load noise; no budget moves, no rerun plugin; dash_perf
  settles up to 5 s first (decisions 0084, 0085, 0086, amended). Reverses if:
  they fail on a quiet machine with only that diff (then a regression row and
  a bisect), a row gains a measured-path cost, or the settle masks a
  regression.
- Fixed cockpit: Play is a fixed 7-region cockpit; four tabs; dark by default
  with a Theme choice; the overlay stays 2 HUD lines plus one card (decision
  0075, amended). Reverses if: region C needs two contexts, no-scroll fails
  with real strings at scale 1, players hunt through Settings, or the HUD
  covers the corner map.
- RUN-FEED-TRUTH: a dead feed asks /api/health: a 401 after a live feed says
  restarted and stops, else retry every 3 s; the overlay marks 45 s without a
  frame "offline"; a hidden page paints nothing (decision 0111). Reverses if:
  a token-keeping restart is misread, the retry loads the core, the 45 s mark
  misfires, or a hidden page misses an update.
- CodeQL: GitHub default setup (python, javascript-typescript, actions), no
  workflow, no new scope, not required; alerts fixed or filed, never dismissed
  unrecorded (decision 0087). Reverses if: noise or minutes are rejected,
  setup needs a workflow permission, custom queries are needed, or a secret
  leaks past the leak sweep.
- UTIL-SALES-TALLY: the session summary counts sales and sums listed prices
  per currency as an estimate, counts and sums only (decision 0088). Reverses
  if: a log line names the counterparty or item, the tally miscounts, 0019
  reverses, or the operator rules it unwanted.
- TC-SPEC-FOLLOW: a pasted build's tree spec follows the character level by a
  fixed title rule, else PoB's active spec, never a guess; only <Tree
  activeSpec> changes; on another tree the saved PoB numbers are dropped, and
  only the calc's own take their place (decision 0089, amended). Reverses if:
  PoB stops honouring activeSpec or saves outputs per spec, real titles defeat
  the rule, players want the active spec kept or miss the plan's numbers, or
  0038's level source changes.
- REVIEW-GH: a weekly github-page watcher source (four metadata reads,
  web_data gate) files a REVIEW-GH-<date> row for a six-lens design review of
  the public docs (decision 0090). Reverses if: GitHub drops the community
  profile, gh leaves the host, the rows crowd out work or stay empty, or the
  operator changes cadence or lenses.
- AUGMENT-DATA: augment data only from pinned PoB ModRunes.lua read as text
  while the calc is installed; repoe-fork wins; nothing guessed; no price
  (decision 0091). Reverses if: PoB relicenses or reshapes it, repoe-fork
  publishes the join, GGG objects, a line proves wrong, or the operator rules
  otherwise.
- PROGRESSION-VIEW: one view from the PoB build or a Kindler plan only, trees
  drawn with AshLight's own shapes (no GGG art); region I swaps to Next up on
  a level-up or build change; no motion; a level-up names the passive its point
  is for, in the Kindler plan's order; a generated plan not in use shows on the
  Progression page only, never on Play; after a login that may be another
  character, Play waits for a level-up, a death or a pin (decision 0092,
  amended). Reverses if: the export drops positions or links, PoB ids change,
  the swap hides the item card, the 0002 budgets breach, design 0001 allows
  motion, Kindler plans start to count book points, or players ahead through
  books find the names misleading.
- TC-AUGMENT-WHATIF: with the calc on, a last press stage ranks 0091 augments
  for a free socket, at most MAX_PROBES calls and 5 s; dashboard notes only,
  never a price (decision 0093, amended). Reverses if: PoB changes augment
  types, quality normalising stops, the socket rule misleads, R7 breaches, or
  0091 reverses.
- TC-UNCUT-GEM: an uncut gem press names, in the dashboard notes and on the
  Play and overlay item card, the gems of the pasted build or the Kindler plan
  in use that a cut can make, never as gems the player owns; tier = the
  export's crafting_level; the skill or spirit cut of 16 gems is inferred and
  hedged; uncuttable gems are left out; a build above the player's level is a
  plan, its gem levels not socketed (decision 0094, amended). Reverses if: a
  live copy shape differs from the fixtures, repoe-fork renames the fields,
  crafting_level leaves PoB's Tier, or GGG changes cutting or its cut menus
  contradict the tiers.
- TC-GEM-UNLOCK: a level-up, or a new stage of a Kindler plan in use, gives the
  gems it opens one overlay card and a Recent twin, and a level-up at most 2
  steps; only the current character's plan counts, a level-up waits until it is
  loaded; levels only from the pinned PoB curve with the calc on, a second
  curve or bad hash gives none; never claims ownership or attributes (decision
  0095, amended). Reverses if: the cap hides steps, the level-up line changes,
  stage cards prove noisy, PoB relicenses or reshapes, a game menu contradicts
  a level, or repoe-fork publishes requirements.
- ACTIVE-BUILD-PICK: one active build source per character, pasted build or a
  Kindler plan, set only by the player's click via token-gated
  /api/build-source; a new paste wins (decision 0096). Reverses if: players
  want both side by side, a no-items build misleads the item check, a restored
  summary differs, or the operator rules otherwise.
- STARTER-PLAN: with no build, one click on Play makes and uses a Kindler plan
  for the class the log names; Play never offers a plan with a recorded maker
  to another character, and a new plan on a tab ends the others' choice of it;
  a Kindler stage is current inside its own range or where the player's place
  picks it, until the character outgrows it and a later stage fits, and the
  item check's calc waits until its end is within 5 levels; nothing is
  generated without the click (decision 0096 amendment 2026-12-24, amends
  0045, 0081). Reverses if: a place-picked stage misleads an under-levelled
  character, most starter-plan checks end in "Can't tell", or players pin the
  wrong character.
- PROGRESSION-NEXTUP-ORDER: a one-spec pasted build gets no node order;
  AshLight never orders nodes itself; its notables are listed A to Z, "in no
  order", never as steps (decision 0097, amended). Reverses if: PoB exports an
  order, players want a nearest-first hint not read as a plan, players read the
  list as a sequence, or the operator allows an own order.
- LOOP-LANE-WT-CLEAN: tools/al_lane.py clean recycles only untracked files
  byte-identical to main in idle lane worktrees and names every kept file;
  fail safe from the tick (decision 0098). Reverses if: the kit gains its own
  clean, or a kept file blocks lanes.
- SKILL-ROTATION: rotation advice is text only, from composed copies of the
  build's PoB XML (text edits, re-parsed), at most 16 loads and 8 s off the
  press path, raw PoB outputs only (decision 0100, amended). Reverses if:
  PoB's gating changes or disagrees, R7 breaches, the numbers mislead, an
  overlay line is wanted, or GGG's policy changes.
- REL-CI-RUNTIME-LEG: ci.yml test-runtime runs the ungated tests under the
  pinned embeddable CPython (read-only token, SHA pins), not required
  (decision 0101). Reverses if: the install leaves embeddable CPython, the zip
  leaves www.python.org, a dev requirement stops being pure Python, or two
  green weeks (then required).
- TC-SUPPORT-RANK: one PoB-scored single-swap support ranking per build, only
  while the calc is already up and the game not idle, never starting or
  holding the calc, a press cancels it; 24 calls, 20 s; top 3 as "PoB
  estimate, not advice" (decision 0103, amended). Reverses if: a press is
  delayed, R7 breaches or it is felt in play, PoB changes supportList, players
  read it as a best build, or the operator wants click-only.
- TC-CALC-WHY: DPS and EHP open the shared popover with PoB's own breakdown
  via read-only bridge command calc_why, never recomputed, click only
  (decision 0104, amends 0022, 0082). Reverses if: PoB reshapes its tables,
  the read needs a lockdown change, R7 breaches, the popover regresses, or
  players find it misleading.
- TC-CONFIG-HONEST: composed copies with ticked PoB conditions off name the
  condition-free DPS and the two conditions adding most; 8 loads, 8 s, off the
  press path (decision 0105). Reverses if: PoB renames condition vars, R7
  breaches, a press is delayed, the rows break the card, players read it as
  advice, or 0024 is amended to rank against it.
- TC-WORN-GAP: the Build card shows up to 3 'Biggest gap' slots from PoB swaps
  of worn items into the plan, only with the calc already up, never near a
  press or while idle (decision 0106). Reverses if: the rows mislead, break
  the slack, are wanted before a calc start, region I gets a 0092 amendment
  for it, or 0103's window is withdrawn.
- UTIL-UNIQUE-REROLL-LINK: a unique press adds a second offline trade link
  with the pressed rolls as minimums, ids only from the 0037 index, never
  guessed; URL only, and only while trade links are on (decision 0107,
  amended, amends 0017, 0037). Reverses if: GGG
  documents trade endpoints or bars ?q=, the wording misleads, or the search
  over-filters.
- W49-LOOP-COSTS: review-slot rows run sonnet unless HARD:, orders keep
  opus; WIP parks name the failing test; reasonless refusals asked once;
  every BLOCKED row dated, past dates listed each tick (decision 0112).
  Reverses if: a sonnet review run misses a defect opus caught, test ids
  stop parsing, players find the ask repeated, or the 30-day re-check
  floods the checklist.
- OPERATOR-AUTONOMY: dispatch until halted, self-fill when empty; an idle
  tick with nothing open or in flight files at most one reviewed ROADMAP
  row per self-fill pass (6 a day, 1 per category, at most 60 of 120 runs,
  none past 100); weekly dive unchanged; loop_push on; installs, game
  input and loop releases stay off (decision 0113, amended 2026-12-17 and
  2026-12-24). Reverses if: rows are over half rejected in 2 weeks, two
  usage-limit backoffs fall in 7 days, row or order work is refused at the
  cap, or the operator or MAIN re-orders.
- USE-THE-MACHINE: the gated suite at normal priority, no CPU held back; an
  agent's own runs wait for this tree's gate and run below normal; only the
  loop's own gate reruns a red, alone 3 times, and only a proven time limit
  (a wrong value stays red); per-test ceilings 6 s and 30 s; no operator
  chores, unproven features say "not confirmed in game" (decision 0117,
  amends 0050, 0060, 0080, 0084-0086, 0100, 0113).
  Reverses if: a defect reaches main through a rescued red, a suite makes
  play stutter, slow tests break the suite ceiling, or the operator answers a
  closed question.
- TREE-INTERACTIVE / TREE-PATH-TO-NODE: a full dashboard tree, culled,
  direct pan / zoom with no easing, instant allocate, never in game; a
  click on a far node fills the fewest-node BFS route (lowest-id ties, no
  scoring, unordered); the player picks the target (decision 0114, amends
  0081, 0092, 0097). Reverses if: the path reads as advice or misleads on
  a real tree, a 0002 budget breaches, the drag lags, design 0001 changes,
  or the operator rules it out.
- KINDLER-ENDGAME / NO-UNIQUES: templates gain an authored endgame stage
  (PoB-scored, never optimised) and text respec advice as a set
  difference; a "no uniques" toggle filters unique-needing picks and
  labels a template "needs a unique", never hides it (decision 0115,
  amends 0081). Reverses if: PoB drift breaks stage XML, the lists go
  stale each patch, the advice misleads, too few templates survive, or
  the filter hides a legit result.
- GEM-PARITY: sockets as own shapes coloured by gem type, links as lines,
  gems by name with no icon; popover gaps only from permitted local
  caches, unknown omitted; parity is layout and information, not art
  (decision 0116, amends 0083 and design 0001). Reverses if: a permitted
  icon source appears, or GGG states the shapes are too close to its art.
- Rules file shape: one short bullet per ruling here; the decision doc and its
  dated amendments hold the full text and win; a new ruling adds a decision
  doc plus one bullet (decision 0110). Reverses if: agents miss a rule only a
  decision doc holds, the binding tests need fuller entries, or the operator
  orders the full text back.
