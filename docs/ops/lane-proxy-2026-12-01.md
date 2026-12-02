# LANE-PROXY: every headless lane dispatch fails at the proxy (2026-12-01)

Read 2026-12-01 about 18:30 local, read-only; no headless run was started.

## Finding

The cause is outside this tree. The loopback headless proxy cannot get a
request through to the upstream API for either of its two accounts: its own
5-minute probe reads `HTTP 429: Rate limited. Please try again later.` for
both, and it marks both `status: error`. A pinned lane run (route entry 1,
proxy with a `/tc-acct/<pin>` base URL) is then refused by the proxy with
`Pinned account is unavailable (rate-limited, errored, or already tried)`,
which the CLI reports as `Server is temporarily limiting requests (not your
usage limit)` after its own retries (about 190 s).

It is not a usage limit: the pinned account's quota record reads 7-day 0.15,
`unifiedStatus: allowed`. The kit's proxy_probe answers `not-exhausted`, so
the armed fallback (route entry 2, a config-dir account) correctly does not
move: by FLEET item 10 and the ROUTE-FALLBACK-NOMOVE ruling only a confirmed
7-day refusal moves spawns. The quota record is also stale (its 7-day reset
time passed about 14 h before the read), so no upstream request has
succeeded for that account since before then.

## Evidence

- Route file: valid v1 (`mode split` + armed `single` fallback); the kit
  reads it as accounts [proxy, config], armed. Not a schema problem.
- CLAUDE_HEADLESS_BASE_URL (HKCU): a loopback http URL with a /tc-acct/ pin.
- Proxy status endpoint: HTTP 200, up since 2026-11-30 08:06 local; probe
  enabled every 300 s, both account probes `error` with the HTTP 429 above;
  `rateLimitedUntil` and `pausedUntil` null; no account disabled.
- headless_usage.jsonl: last success 2026-11-30 11:06 local; first failure
  2026-11-30 20:00; since then 15 runs, 15 failures, all `cause: proxy`,
  `limit: unknown`, `limit_probe: not-exhausted` (one `state-bad`), entry 1,
  no fallback, 0 tokens, 187-201 s each.
- Lane driver log: 3 dispatches per tick (lanes build, data, review) every
  6 h (2026-11-30 20:00, 22:05; 2026-12-01 04:10, 10:15, 16:20); every other
  tick is `state=backoff`. backoff.json: delay 21600 s, until 22:20:54.

## AshLight's own loop: no defect

tools/al_loop.py is_limit matches the proxy text, so each failed batch sets
the 6 h backoff and gives the row its attempt back (LOOP-LIMIT-NOCOUNT,
commit ce37e0f9). That is 3 runs per 6 h, no retry storm and no attempt
burn. Nothing to change here.

## Operator action

Restore the proxy's upstream access (re-sign-in or restart the proxy and
check that its probe turns `ok`), or, until then, move the lanes to the
config-dir account with the kit's `fleet_headless.py route set` (the kit is
the only route writer). The loop resumes by itself at the next tick after
the backoff ends.

## After re-login (2026-12-01 about 20:35 local)

Re-read after the operator signed in again on both accounts, read-only; no
headless run was started.

- Proxy status endpoint: HTTP 200, still the same process (up since
  2026-11-30 08:06 local, not restarted). Its 5-minute probe at 20:31 local
  reads `error`, `HTTP 429: Rate limited. Please try again later.` for BOTH
  accounts; `rateLimitedUntil` / `pausedUntil` null, none disabled, usage
  counters 0 requests on both. 7-day use 0.16 and 0.15: not a usage limit.
- Kit proxy_probe (route entry 1, pinned proxy URL): `not-exhausted`, so the
  armed fallback correctly does not move.
- Reading: the re-login has not reached the proxy. It holds its own OAuth
  tokens and was not restarted, so the upstream 429 persists.
- Backoff: left as is (until 22:20:54 local). al_loop.py has no clear or
  reset command; backoff_clear runs only after a successful spawn, and no
  doc names a manual removal of backoff.json. With the probe still failing,
  clearing it would only burn three more failed runs.

Operator action (unchanged, narrowed): restart the proxy (or re-sign-in
inside the proxy itself) and check that its probe turns `ok`; the loop
resumes at the first tick after 22:20:54.
