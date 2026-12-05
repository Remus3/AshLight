# 0109 - Calc native modules pinned, no cwd cpath (AUDIT-61-CALC-DLL-PIN)

Date: 2026-12-04. Amends 0022 (TC-BRIDGE, its TC-CALC-VERIFY-USE amendment
2026-11-20 and TC-CALC-CONFINE) and 0018 (the TC-CALC-VERIFY-PIN digest).
Source: audit 2026-12-03 item P3-11 (docs/reviews/audit/2026-12-03.md).

## Decision

- The calc child's LUA_CPATH is only the absolute
  `<pob checkout>/runtime/?.dll` entry. The cwd-relative `?.dll` entry
  (the child's cwd is the checkout's `src/`) is gone, so a DLL placed in
  `src/` is never loaded.
- The pinned `lua_sha256` of config/tc_pins.json now covers PoB's runnable
  files: every `.lua` file and every `.dll` under `runtime/` (the one
  LUA_CPATH folder). tools/tc_pin.py `is_lua` and bridge.py `is_runnable`
  are the same rule; `archive_digests`, `tree_digest(select=is_lua)`,
  setup's re-hash on every re-run and tools/tc_drift.py `candidate` all
  use it, so a trial re-hashes the DLLs of a candidate archive with no
  extra code.
- Before every bridge start the digest is re-checked as before (cached by
  size and mtime); a changed, added or removed runtime DLL refuses the
  start with "calc component changed, re-run setup" and status() names
  `pob-lua`, exactly as a changed Lua file does.
- The pin value moves from faadbe5a... to dbafae87...: computed from the
  pinned archive (archive_digests) and from the extracted sidecar checkout
  (tree_digest), equal, with the archive's content_sha256 equal to the pin.
  The PoB commit and every other pin value are unchanged.
- The key keeps its name `lua_sha256` (renaming it touches setup, drift,
  the bridge and their tests for no gain).

## Alternatives

- Per-file entries for the DLLs in `pob2_files`. Rejected: pob2_files is
  for files AshLight reads as data, outside the setup digest, and the
  start check would need a second mechanism; one digest keeps one cache
  and one refusal.
- Pin only `runtime/lua-utf8.dll`, the one native module bridge.lua lets
  load before the lockdown. Rejected: the loader guard is the second line;
  pinning every DLL in the cpath folder costs about 27 more files per
  re-hash and closes the gap whatever the guard allows.
- Keep the cwd entry and add `src/*.dll` to the digest. Rejected: PoB's
  `src/` holds no DLL; the entry only widens what can load.

## Why

TC-CALC-VERIFY-USE refused a changed `.lua` file but let a changed or
planted DLL run in the calc child. The child is Low integrity in a job
object and the write needs the same user in the private sidecar, so the
impact was low, but the per-start check now covers all code the child
can load through Lua.

## Reverses if

PoB needs a native module outside `runtime/` (then that folder joins the
cpath and the digest, never a relative entry), PoB's runtime DLLs change
in a way that makes the setup re-hash too slow at start, or a pin move
shows the runtime folder is re-generated per platform so its bytes are
not stable in the archive.
