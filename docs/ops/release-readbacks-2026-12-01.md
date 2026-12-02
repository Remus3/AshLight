# Release read-backs 2026-12-01 (session 58)

Dated read-backs for release operations. No path, token or account id is
recorded here.

## REL-OWN-COPY-REACK (decision 0102; second look 2026-12-02 00:27Z)

Outcome: not done yet. The installed copy still runs 0.2.0-rc.2, so the
wording-3 re-ack has nothing to acknowledge. The copy was not started or
stopped, no update was forced, no token was sent and no POST was made.

Read back 2026-12-02 00:27Z, home under the AL sidecar Install folder:

1. Marker install.json: version 0.2.0-rc.2, previous 0.2.0-rc.0, channel
   rc, updated_at 2026-11-30T00:45:09Z, pending_confirm false,
   start_attempts 0.
2. Core: a core answers on 127.0.0.1:8960 (GET /api/health without a
   token: HTTP 401 "token required"). The listener is the installed
   copy's own runtime Python running its app 0.2.0-rc.2 payload on port
   8960, with its supervisor beside it, both started 2026-11-30 about
   22:43Z. No installed-copy Electron client runs, and data/client.alive
   is absent.
3. logs/reports/last-update.json: from 0.2.0-rc.2 to 0.3.0, status
   staged, every step ok (web_data on, gate idle, download, verify,
   digests checked, selftest passed), superseded 0.2.0, published_at
   2026-11-30T09:53:22Z, apply_after 2026-12-01T09:53:22Z, at
   2026-12-01T07:54:34Z. staged/ holds only 0.3.0.json with the same
   times (staged_at 2026-12-01T07:54:34Z).
4. Cached releases answer: checked_at 2026-12-01T07:54:30Z, next_at
   2026-12-02T07:54:30Z.
5. data/local.json: web_data true, web_data_ack 2.

Why it has not moved: 0.3.0 is staged and due since
2026-12-01T09:53:22Z, but the running 0.2.0-rc.2 code applies a staged
version only at the next client start (no idle apply before decision
0102's rules arrive). Only the core and supervisor run; the client was
not started since the 2026-11-30 restart.

Next: the operator starts the installed client (Start Menu shortcut).
That start applies 0.3.0. Then do the hello proof on 8960 (decision
0054) and POST /api/web-data {"enabled": true, "ack": 3}; read back GET
/api/web-data: web_data true, acked true, ack_needed false,
wording_version 3.

REL-AUTO-E2E facts (the row stays open): v0.3.0 staged
2026-12-01T07:54:34Z; applied and confirmed: none yet. v0.2.0 was
superseded by the 0.3.0 staging and never applied.
