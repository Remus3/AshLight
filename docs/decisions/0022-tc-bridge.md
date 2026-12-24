# 0022 - TC-BRIDGE: own stdio JSON bridge to the pinned PoB-PoE2 checkout

Date: 2026-11-17. Trigger: ROADMAP row TC-BRIDGE (decision 0004 item 3,
after TC-PIN / decision 0018). Adjudicated by the build lane itself, as the
row brief requires; no operator act was waited on.

## Decision

1. `server/al/theorycraft/bridge.lua` is AshLight's own Lua, written from
   scratch (no code from pob-mcp, pob2-mcp or any other bridge). It runs
   under the pinned `luajit.exe` with the pinned checkout's `src/` as its
   working directory and loads PoB through PoB's own, unmodified
   `src/HeadlessWrapper.lua`. Nothing in the checkout is edited.
2. Protocol: one JSON request per stdin line; one reply per request on
   stdout as `ALB1 <json>`. The prefix lets the client ignore anything PoB
   prints; the script also routes `print` to stderr, which the client
   appends to `<sidecar>\Logs\tc-bridge.log`. Commands: `ping`,
   `load_build {xml}`, `set_item {text, slot?}`, `outputs {keys?}`
   (PoB's `calcsTab.mainOutput`, numbers and booleans only), `quit`. The
   script's own minimal JSON codec avoids depending on a JSON library being
   present in PoB's runtime.
3. Client `server/al/theorycraft/bridge.py` (stdlib only): starts the
   process on the first call (ZERO-CLICK), kills it when a call runs past
   its timeout (`BridgeTimeout`; the next call starts a fresh one),
   restarts it once after a crash and replays the last build and its
   equipped items before retrying the call. `available()` / `status()`
   report the component; when it is absent every call raises
   `BridgeUnavailable` without spawning anything. The core imports nothing
   from it (a test enforces this), so it runs unchanged without the
   component. `shared()` gives callers (TC-DELTA) one lazy, lock-guarded
   instance.
4. Paths come from `server/al/paths.py` with the same layout as
   `tools/tc_pin.py` (a test pins the equality); TEMP / TMP for the child
   point at the sidecar `Temp\`.
5. Missing native module: when `require("lua-utf8")` fails under a plain
   luajit.exe, the script installs a string-library fallback so PoB can
   load; PoB's own module wins when present.

## Deviation from the row's ACCEPT

ACCEPT says "outputs on a fixture build match PoB GUI within 0.1 percent".
On this machine the component is absent: TC-PIN recorded "source-only"
(no C compiler, so no `luajit.exe`), and no PoB GUI is installed to read
reference numbers from. So:

- The 0.1 percent check is written (`tests/test_tc_bridge.py::
  test_live_outputs_match_pob_gui_within_0_1_percent`, `rel=1e-3`) and
  reads GUI reference values from `tests/fixtures/tc_bridge/
  gui_expected.json` or the gitignored `ops/runtime/tc_bridge/`; it SKIPS
  until both the component and a reference file exist. A live smoke test
  (load a minimal build, read numeric outputs) skips the same way.
- Every non-live behaviour (protocol, noise filtering, timeout kill, crash
  restart with replay, absent component, lazy start) is tested against a
  Python fake of the Lua side (`tests/fixtures/tc_bridge/fake_bridge.py`).
- The PoB internals the script calls (`loadBuildFromXML`,
  `mainObject.main.modes.BUILD`, `new("Item", text)`, `itemsTab:AddItem`,
  `slots[...]:SetSelItemId`, `calcsTab.mainOutput`) come from PoB's
  HeadlessWrapper / Items tab conventions and are UNVERIFIED against
  v0.23.1 here; the first run with the component is the check, and
  TC-DRIFT re-runs it on every PoB release.
- The row stays verifiable later with zero code change: once a compiler or
  a pinned LuaJIT binary exists and a GUI reference file is recorded, the
  skipped tests run.

## Alternatives

- Reuse an existing PoB MCP / bridge server: the row forbids it, and their
  licenses and code were not checked. Rejected.
- Patch PoB (e.g. add a JSON endpoint inside the checkout): breaks the
  "unmodified, hash-pinned" rule of decisions 0004 and 0018. Rejected.
- Load PoB per request (no long-lived process): PoB start-up takes seconds;
  TC-DELTA needs many evaluations per item. Rejected.
- Fail the row until a compiler is installed: the row's own ACCEPT also
  asks that tests skip cleanly when the component is absent, and every
  part that can be tested here is. Rejected; deviation recorded above.
- Restart forever on repeated crashes: a build that crashes PoB would spin.
  Rejected: one restart per call, then `BridgeError`.

## Why

It is the smallest piece that lets TC-DELTA ask PoB for real numbers while
keeping PoB unmodified, the core stdlib-only and independent of the
optional component, and the ToS floor untouched (inputs stay user-pasted
build XML and hotkey-read item text; nothing reaches the game).

## Reverses if

- PoB-PoE2 drops or reshapes `HeadlessWrapper.lua` or the internals above
  so the bridge breaks every release (then decision 0004's own reversal
  applies), or PoB ships an official headless API (use it instead).
- The live 0.1 percent test, once it can run, fails for a reason the
  script cannot fix without modifying PoB.
- The stdio prefix framing proves unreliable (PoB writing partial lines to
  stdout): move PoB output off stdout entirely or use a separate pipe.

## Amendment 2026-11-17 (AUDIT-BRIDGE-LOW, audit Pass 2 P2-B3)

- What the luajit.exe hash check guards: exepin writes the SHA-256 record
  (`luajit.exe.sha256`) beside the exe in the user-writable AL sidecar
  (`Build\`). Anyone who can replace the exe can rewrite the record, so the
  check stops a stale, half-built or foreign exe (a planted file, a
  different build left over in the folder) from being run; it is NOT
  tamper protection against a local process running as the same user.
  That attacker already runs code as the user, so a record elsewhere in a
  user-writable place (the repo's `ops/runtime/`) would add no real bar.
- Alternatives: keep the record in the repo runtime (same user, same bar;
  it would also need tools/tc_pin.py and setup changes the TC-LIVE lane
  owns); pin a hash in config/tc_pins.json (impossible: the exe is built
  locally, so no hash exists before the build; decision 0018). Rejected.
- Reverses if: a pinned LuaJIT release binary with a published hash
  becomes available (then pin it in config/tc_pins.json and verify against
  that, decision 0018's own reversal).

## Amendment 2026-11-19 (TC-CALC-CONFINE-PROC, F-138)

- Decision: every bridge start is confined in `Bridge._start`. The child
  gets only the allow-listed environment names `ENV_ALLOW` (SYSTEMROOT,
  WINDIR, TEMP, TMP, LUA_PATH, LUA_CPATH; matched case-insensitively, the
  component path builds its env from the same list), so LUA_INIT, the
  user's PATH and every other inherited name never reach luajit or PoB
  (PoB reads `CI` and `REGENERATE_MOD_CACHE`; both are now unset). On
  Windows the child starts with CREATE_SUSPENDED, is assigned to its own
  job object through stdlib ctypes (OpenProcess, AssignProcessToJobObject)
  and only then resumed (its thread found by a Toolhelp32 snapshot). The
  job sets kill on job close, an active process limit of 1 and a
  per-process memory limit of 1536 MB (`JOB_MEMORY_LIMIT`). `_stop` /
  `close` close the job handle after the process is reaped; a core that
  dies closes it too, so no luajit outlives the core. Job objects nest
  since Windows 8, so a core that already runs inside a job still works.
  A start whose job cannot be created or assigned kills the child and
  raises `BridgeUnavailable` (fail closed: no unconfined calc runs).
  Elsewhere than Windows no job is made (the env allow-list still holds).
- Alternatives: assign the job after a normal start (the child could
  start a process before the assignment); resume with the undocumented
  NtResumeProcess (one call, but not a documented API); keep the full
  environment and drop only LUA_INIT (a deny-list misses names added
  later); a memory limit at the 384 MB heap ceiling or the 768 MB budget
  (decision 0028 measured a 511 MB peak working set with the ceiling and
  ~900 MB without it, and committed memory runs above the working set, so
  either would kill normal calcs); run unconfined when the job fails
  (silent loss of the guard). Rejected.
- Why: PoB is third-party Lua fed with player text; the job bounds what a
  bug or a hostile build could do (no second process, bounded memory, no
  orphan after a core crash) at no runtime cost, and the allow-list keeps
  the child's behaviour independent of the user's shell environment.
- Tests: tests/test_tc_bridge.py (env names, a fake child refused a second
  process with ERROR_NOT_ENOUGH_QUOTA, kill on job close, confinement
  failure refuses the start); the live calc tests pass under the job.
- Reverses if: PoB-PoE2 needs another environment name or a helper
  process, a real build needs more than the memory limit, or job objects
  are refused in a supported install layout (then a Checks note and a
  per-user opt-out, never a silent unconfined start).

## Amendment 2026-11-20 (TC-CALC-VERIFY-USE, F-139)

- Decision: before every bridge start (the first and every restart after
  a crash or a time-out) `Bridge._start` re-checks PoB's runnable Lua
  files against the pinned `lua_sha256` of config/tc_pins.json (decision
  0018 amendment 2026-11-20). The digest is computed in bridge.py in the
  exact form of tools/tc_pin.py `tree_digest(select=is_lua)` (every `.lua`
  file under the checkout's top folder: sorted relative path, size and
  SHA-256), so the core imports nothing from tools/. A mismatch, an added
  or a removed Lua file raises `BridgeUnavailable("calc component changed,
  re-run setup")` before any process starts. A digest that matched is
  cached in memory with every Lua file's size and mtime: while those are
  unchanged the files are only stat-ed (about 1100 files, a few ms), and a
  mismatch is never cached. `status()` reports a mismatch as the missing
  part `pob-lua` (a pin file without a well-formed digest as `pins`, fail
  closed), so the Checks calc row reads "Missing or changed: pob-lua."
  with its existing fix line (run scripts\setup.ps1 -TcCalc).
  `from_component` refuses only the absent parts (luajit, pob, script,
  pins) and leaves the Lua check to the start, so the shared instance
  stays lazy and the refusal carries the fix words.
- Package loader guard (bridge.lua): before PoB loads, the native (C)
  loaders of `require` (package.loaders 3 and up) are wrapped to answer
  only for the allow-listed `lua-utf8` (PoB's one native module on the
  headless path; HeadlessWrapper already stubs lcurl) and, from the
  lockdown on, for nothing; any other native module fails with "refused by
  the AshLight calc bridge". The test-only probe tries two DLLs that sit
  in PoB's runtime (socket, lzip).
- Alternatives: check the digest in `from_component` only (a checkout
  edited while the core runs would be used by the next restart); hash
  every start without a cache (about 0.5 s cold on the dev host each
  start); persist the verified stat record in the sidecar (same-user
  writable, so no stronger than the in-memory cache, and needs a new path
  in paths.py); allow-list by file path instead of module name (PoB names
  modules, not files); clear package.cpath only (a module loaded before
  the lockdown, or a Croot loader hit, could still pull a DLL). Rejected.
- Why: the pin proved the archive at setup, but nothing proved the files
  the calc then runs; a stale extract, a partial update or a stray edit
  of PoB's Lua now stops the calc with one fix instead of feeding item
  checks numbers from unpinned code. The cache keeps the warm cost to a
  stat walk.
- Tests: tests/test_tc_bridge.py (an edited or added Lua file makes the
  component unavailable and the start refuses with the fix words, no
  spawn; the digest equals tc_pin's form; the cache re-hashes only on a
  size or mtime change; the loader guard sits before the PoB load; live:
  the probe's native requires fail inside the running bridge).
- Reverses if: PoB's headless path needs another native module, PoB
  starts generating Lua files at run time inside its checkout, or a pin
  move ships Lua outside the pinned digest's form.

## Amendment 2026-11-29 (AUDIT-CALC-UILIMITS, audit 2026-11-28 P2-1)

- Decision: the calc job object of TC-CALC-CONFINE-PROC also carries
  JOBOBJECT_BASIC_UI_RESTRICTIONS (SetInformationJobObject, information
  class 4, stdlib ctypes), set in Job.__init__ before the child exists,
  with the mask bridge.JOB_UI_RESTRICTIONS = 0xFF: USER handles of
  processes outside the job, read clipboard, write clipboard, system
  parameters, display settings, global atoms, desktop and exit windows. A
  failed set closes the job and raises OSError, which the start turns into
  BridgeUnavailable ("cannot confine bridge") before any spawn, the same
  path as the other confinement failures. Job.limits() reads the mask back
  (QueryInformationJobObject class 4) as "ui".
- Alternatives: rely on the bridge.lua lockdown alone (the audit's gap: a
  native module reachable before the lockdown, or a lockdown regression,
  would reach the clipboard or post input to the game window with nothing
  at the OS layer); a subset of the classes (clipboard only; leaves window
  handle access, which is how input is posted to another window); run the
  child on its own desktop or window station (more code, and the job flags
  already deny desktop switching); a restricted or low-integrity token
  (tracked separately as the AUDIT-46-P3 spike, P3-1). Rejected for now.
- Why: the ToS floor (clipboard only on a press, never input to the game)
  should hold at the OS layer too, not only in Lua. PoB's headless load is
  a console process that uses no clipboard, window or desktop call, so the
  full mask costs nothing; luajit and the test child run unchanged under it.
- Tests: tests/test_tc_bridge.py (the running child's job reports ui ==
  JOB_UI_RESTRICTIONS == 0xFF; the mask holds each of the eight classes;
  a set the kernel refuses makes Job() raise and the bridge start refuse
  with BridgeUnavailable, no process and no job left).
- Reverses if: PoB's headless load needs one of those UI classes, or
  Windows drops JobObjectBasicUIRestrictions.

## Note 2026-11-29 (AUDIT-46-P3, audit 2026-11-28 P3-1: low-integrity spike)

- Spike only; bridge.py is unchanged. Question: can the calc child run
  at Low integrity without admin rights and still load PoB?
- Method (scratch copy, nothing tracked touched): luajit.exe and its DLLs
  copied to a scratch folder, the copy given a Low mandatory label with
  System32 icacls /setintegritylevel low (a process inherits the lower of
  the caller's integrity and its image's label), then (1) a Lua probe
  from that copy opened a file for writing in a medium-integrity folder,
  and (2) the real Bridge class (from_component, argv pointed at the
  copy, the job object and UI limits as shipped) ran ping, load_build of
  an empty build and outputs.
- Outcome on the dev host, 2026-11-29: the write was refused ("Permission
  denied", no file made) and a child Git whoami could not create its
  named object (0xC0000022), so the child ran at Low; PoB's
  HeadlessWrapper loaded from the pinned checkout (reads stay allowed at
  Low), ping, load and outputs answered (Life 65 on the empty build) in
  about 1.5 s, the same as the shipped start; the stderr log and the stdio
  pipes, handed over as inherited handles, worked. No admin right and no
  elevation was used.
- Decision: a low-integrity calc child is feasible and is filed as its own
  row (TC-CALC-LOW-IL), not adopted here. Two routes for that row: label
  the sidecar luajit.exe Low at setup (an ACL label on AshLight's own
  file; its SHA-256 and the exepin record are unchanged), or start the
  child with a duplicated token lowered by SetTokenInformation
  (TokenIntegrityLevel, S-1-16-4096) through CreateProcessAsUserW in
  stdlib ctypes, keeping the suspended start into the job. The row keeps
  a live test whose Lua write into a medium folder is refused.
- Alternatives: adopt now (out of this package's scope: no bridge.py
  change); a restricted token with deny-only groups (more moving parts
  for the same write barrier); AppContainer (needs package or capability
  plumbing past the stdlib budget). Rejected for this package.
- Why: the bridge.lua lockdown and the job object already bound the
  child; Low integrity adds an OS write barrier for the case the Lua
  lockdown regresses, and the spike shows it costs no PoB function.
- Reverses if: the TC-CALC-LOW-IL row finds PoB writes a file it needs
  at Low (then a LocalLow temp folder), a supported install layout
  refuses the label, or the live test shows a start-time cost.

## Amendment 2026-11-29 (TC-CALC-LOW-IL, adopts the AUDIT-46-P3 spike)

- Decision: the calc child runs at Low integrity by the label route of the
  spike note. tools/tc_pin.py setup labels the sidecar luajit.exe Low with
  System32 icacls /setintegritylevel Low by absolute path
  (bridge.label_argv) once the exe is built and verified ('ready') and on
  every no-op run; a run whose exe already reads Low (its mandatory label
  read through GetNamedSecurityInfoW, LABEL_SECURITY_INFORMATION, stdlib
  ctypes) runs no icacls and logs "already labelled Low integrity
  (no-op)"; a label that fails or does not read back Low fails the run
  (exit 1, the opt-in flag is not written). bridge.py: before each start
  (first and every restart) the bridge reads the exe's label and labels it
  when it is not Low, so an install from before this change heals on its
  first start; then, while the child is still suspended inside its job
  (Job.adopt's before_resume hook, before ResumeThread), it reads the child
  token's integrity (OpenProcess with PROCESS_QUERY_LIMITED_INFORMATION,
  OpenProcessToken, GetTokenInformation TokenIntegrityLevel, the SID's last
  sub-authority) and refuses the start unless it reads at or below
  SECURITY_MANDATORY_LOW_RID 0x1000: the child is killed, the exe is
  labelled once more (forced) and BridgeUnavailable names the reason
  ("calc child did not start at low integrity: ...; the next start
  retries", or "re-run setup.ps1 -TcCalc" when the label cannot be set).
  status() names the part "luajit-integrity" while the last start of that
  exe was refused (Checks calc row, FAIL with the calc fix); from_component
  does not count it as absent, and a start that reads Low clears it. Only
  from_component turns the check on, and only on Windows; a Bridge built
  directly (tests, fakes) checks nothing. Off Windows label_low is a
  no-op ("skipped"). PoB and the bridge.lua lockdown are unchanged.
- Measured on the dev host, 2026-11-29: the icacls label takes about
  13 ms once; the per-start label read about 2 ms (with the pin read);
  a cold from_component start plus ping took 1.47 to 1.54 s at Low (three
  runs), the same as the spike's shipped start (about 1.5 s); the child
  reads 0x1000. The label is an ACL entry: luajit.exe's bytes, size and
  modification time are unchanged, so its SHA-256 and exepin's
  size / mtime cache hold (tested). A host whose session runs elevated
  (High, 0x3000) still gets a Low child, since a process takes the lower
  of its parent's integrity and its image's label.
- Alternatives: the lowered-token route (DuplicateTokenEx, SetTokenInformation
  TokenIntegrityLevel S-1-16-4096, CreateProcessAsUserW with the suspended
  start kept) - not needed, the label route worked on the first try, needs
  no new spawn path and keeps subprocess.Popen; it stays the fallback if a
  supported layout refuses the label. Refuse without re-labelling (a
  pre-change install would never heal without a setup re-run). Label only
  at setup and never check the child (a copied or rebuilt exe, or a label
  stripped by a restore, would silently run at Medium). A restricted token
  or AppContainer (rejected in the spike note).
- Why: the bridge.lua lockdown and the job bound the child in Lua and in
  the kernel's process and UI limits; Low integrity adds the OS write
  barrier (no write into any Medium-labelled folder or registry key) for
  the case the Lua lockdown regresses, at no measured start cost and with
  no admin right.
- Tests: tests/test_tc_bridge.py (a child above Low is refused, killed,
  the exe re-labelled and status() names luajit-integrity until a Low
  start clears it; an unreadable token or a failed label is refused; no
  seams check nothing; a real label on a temp exe is set once, then
  "already", and leaves the exepin record; live, skipped without the
  component: the real luajit.exe started by the bridge reads Low while
  suspended and a Lua io.open for writing into a medium folder is refused
  with "Permission denied", no file made; the warm calc bridge of
  test_live_confined_calls_fail reads Low); tests/test_tc_pin.py (setup
  labels luajit.exe through the injected System32 icacls runner, a re-run
  is a no-op, an unlabelled no-op install gets the label, source-only
  labels nothing, a failed or unconfirmed label fails setup).
- Reverses if: PoB needs a file write at Low (then a LocalLow temp
  folder), a supported install layout refuses the label (then the
  lowered-token route), or a live start shows a start-time cost.

## Amendment 2026-12-04 (CLAUDE-MD-SLIM, decision 0110): settled text moved from CLAUDE.md

The CLAUDE.md Settled entry below moved here verbatim when that section was cut to one short bullet per ruling (decision 0110). The text is unchanged; where it differs from an earlier section of this file, the later dated text wins.

### Moved entry: TC-CALC-CONFINE-PROC

TC-CALC-CONFINE-PROC: Calc child confinement: every bridge start passes
the child only the allow-listed environment names (SYSTEMROOT, WINDIR,
TEMP, TMP, LUA_PATH, LUA_CPATH). On Windows the child starts suspended and
is resumed only once it is inside its own job object (stdlib ctypes): kill
on job close, one active process, 1536 MB per-process memory limit. The
job handle closes with the bridge or the core. A start that cannot be
confined is killed and raises BridgeUnavailable (decision 0022 amendment
2026-11-19). Reverses if: PoB needs another environment name or a helper
process, a real build needs more than the memory limit, or job objects are
refused in a supported install layout.
Amended 2026-11-29 (AUDIT-CALC-UILIMITS): the job object also sets
JOBOBJECT_BASIC_UI_RESTRICTIONS, mask 0xFF (all 8 UI classes: other
processes' USER handles, clipboard read and write, system parameters,
display settings, global atoms, desktop, exit windows), before the spawn;
a failed set refuses the start (BridgeUnavailable); Job.limits() reads it
back. Reverses if: PoB's headless load needs one of those classes, or
Windows drops the info class.
Amended 2026-11-29 (TC-CALC-LOW-IL): the calc child runs at Low
integrity. Setup labels the sidecar luajit.exe Low through System32
icacls /setintegritylevel Low by absolute path (idempotent: a run whose
exe already reads Low changes nothing). The bridge labels an unlabelled
exe before each start, and while the child is still suspended inside its
job reads its token integrity (TokenIntegrityLevel, stdlib ctypes). A
child above Low is killed, the exe is labelled again and the start
refused (BridgeUnavailable; status() names luajit-integrity until a Low
start). The exepin hash and its size / mtime record are unchanged; start
cost unchanged (about 1.5 s). Reverses if: PoB needs a file write at Low
(then a LocalLow temp folder), a supported install layout refuses the
label (then the lowered-token route), or a live start shows a start-time
cost.
Amended 2026-12-04 (AUDIT-61-CALC-DLL-PIN, decision 0109): the calc
child's LUA_CPATH is only the absolute <pob>/runtime/?.dll (no
cwd-relative entry), and the pinned lua_sha256 also covers every
runtime/*.dll (tools/tc_pin.py is_lua and bridge.py is_runnable, one
rule; setup, archive_digests and tc_drift trial re-hash them), so a
changed, added or removed runtime DLL refuses the start with 'calc
component changed, re-run setup'. Reverses if: PoB needs a native module
outside runtime/, or its runtime DLL bytes prove unstable across
archives.
TC-CALC-CONFINE-LUA: after the
HeadlessWrapper load bridge.lua removes os.execute, io.popen,
os.tmpname, package.loadlib and the ffi require route, empties
package.cpath, makes os.remove / os.rename / write-mode io.open return
nil plus a reason and io.output to a file raise, and drops the debug
functions that reach the kept originals; PoB stays unmodified; a
test-only probe proves each call fails (listed in CALC_TESTS of
tests/test_marks.py) and the drift guard fails if PoB starts using a
dropped entry point. Reverses if: PoB's headless path needs a dropped
entry point, or a pin moves its start out of the HeadlessWrapper load.

Amendment 2026-12-24 (BUILD-NUMBERS-TRUTH): Path of Building answers a build
it refuses, or a Lua error of its own, with a message box, and loads no other
build in that process. bridge.lua reports this state with every reply
("stuck": true) and bridge.py ends the process, so the next call starts a
clean one. Measured on v0.26.0 before the fix: one refused build made the
reference build read 21,435 EHP instead of 31,661 until the process ended.
Alternative: closing the message box and going on; rejected, because the
half-loaded state stays. Reverses if: PoB shows a message box that is no
error during a load or a calculation.

Amendment 2026-12-24 (BUILD-NUMBERS-TRUTH, refused builds): two refusals show
an ordinary popup and no message box: a passive tree version PoB does not have (a build exported by a newer
Path of Building), after which it computed numbers for a build with no tree,
and a target version that is missing or not PoB's own, after which the build
before answered. So load_build also counts as refused unless PoB's
build.abortSave is false, which buildMode:Init sets only as its last step (the
drift guard pins it). theorycraft/refused.py remembers a refusal in memory. By
its version: no build that carries it, composed copies included, starts Path of
Building again until the core restarts or another Path of Building is set up.
For any other reason: by that build's hash, asked again after 10 minutes. Until
then every asker (the build view at most once a minute, each item check, the
plan, rotation, support and worn-gear reads) gets the refusal with no process.
The player reads the reason on the item card, the Build cards and the DPS / EHP
breakdown (docs/design/copy/refused.md), and Play's build line says that checks
use the stat weights. The Build cards repaint once per reason. Alternative: a version check of our own at paste
time; rejected, because it would repeat PoB's version list, and the pasted code
must stay usable with the calc off. Reverses if: PoB completes a load without
setting build.abortSave to false, or loads builds of other versions.
