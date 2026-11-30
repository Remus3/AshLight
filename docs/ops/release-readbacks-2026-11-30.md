# Release read-backs 2026-11-30 (session 53)

Dated read-backs for release operations. No path, token or account id is
recorded here.

## REL-OWN-COPY-WEBDATA (decision 0102, operator order 2026-11-29)

Order: the operator's own installed copy has web data set on by a
session; player copies keep the default OFF (decision 0013).

1. Target: the installed copy's core on port 8960 (installed version
   0.2.0-rc.2, mode installed). The checkout's config/local.json was not
   read or written.
2. Hello proof (decision 0054): GET /api/hello with a fresh nonce and the
   client proof; the answer named port 8960 and its server proof matched.
   Only then was the token sent.
3. Before: GET /api/web-data read web_data false, acked false,
   ack_needed false, wording_version 2.
4. POST /api/web-data with {"enabled": true, "ack": 2} (the wording
   version from the GET answer): HTTP 200.
5. Read back 2026-11-30, GET /api/web-data: web_data true, acked true,
   ack_needed false, wording_version 2.

Re-ack: the wording version moves to 3 when REL-UPDATE-CHECK-6H (the 6 h
check of decision 0102) reaches the installed copy. From then the copy
reads acked false and ack_needed true and makes no update request until a
session acknowledges the new wording once (POST {"ack": 3}) and reads it
back the same way.

## REL-RUNBOOK-PULL-WORDS (research 0066 Q1, Q2)

Read with gh 2026-11-30; the repository is the config/public_repo.json
value.

- Immutable releases: `gh api repos/<repo>/immutable-releases` answered
  enabled true, enforced_by_owner false. Both published releases carry
  "immutable": true: v0.2.0 (published 2026-11-30) and v0.2.0-rc.2
  (pre-release, published 2026-11-28). releases/latest names v0.2.0.
- Asset digest: the newest release, v0.2.0, has 6 assets and all 6 carry
  digest "sha256:<64 hex>" (app zip, notes, SBOM, install.ps1,
  release.json, SHA256SUMS.txt); v0.2.0-rc.2 also 6 of 6.
- Not tried: flipping an immutable release to pre-release (it would pull
  the live v0.2.0). Runbook section 11 step 4 covers a refusal.

Runbook section 11 now words the 6 h read, the 2 h hold (decision 0102)
and the confirming read before an idle apply (REL-WITHDRAW-RECHECK).

Note for the installed copy: with web data on (section above) and v0.2.0
as releases/latest, the copy at 0.2.0-rc.2 will stage v0.2.0 on its next
read and apply it while the game is idle once the hold has passed.

## REL-OWN-COPY-REACK (decision 0102; first look 2026-11-30 14:19Z)

Outcome: not done yet. The installed copy is still on 0.2.0-rc.2, so the
wording-3 re-ack has nothing to acknowledge. No update was forced, the
copy was not started, and no POST was sent.

Read back 2026-11-30 14:19Z, home under the AL sidecar Install folder:

1. Marker install.json: version 0.2.0-rc.2, previous 0.2.0-rc.0, channel
   rc, updated_at 2026-11-30T00:45:09Z, pending_confirm false. The
   home's own `installer status` (its runtime Python with boot.py) says
   the same, mode installed.
2. logs/reports/last-update.json: from 0.2.0-rc.2 to 0.2.0, status
   staged, every step ok (gate idle, digests checked, selftest passed),
   published_at 2026-11-30T02:57:06Z, apply_after
   2026-12-01T02:57:06Z, at 2026-11-30T07:54:34Z. staged/0.2.0.json has
   the same times.
3. Cached releases answer (cache/updates/update_check.json): checked_at
   2026-11-30T07:54:29Z, latest v0.2.0, next_at 2026-12-01T07:54:29Z.
   The copy has not seen v0.3.0 yet. gh says it was published
   2026-11-30T09:53:22Z and is not a pre-release.
4. The core on 8960 does not answer, and nothing listens on 8960. The
   machine restarted at 2026-11-30T14:04:33Z. The copy's last budget row
   is 14:03:45Z, and none of its processes are running. Logon autostart
   is off by default (decision 0011), so nothing started it again.
   data/local.json still has web_data true and web_data_ack 2.

Why there is no 0.3.0 yet: the running code is 0.2.0-rc.2, which still
has the old rules. It reads releases once per 24 h and holds a staged
version for 24 h after published_at (update.py HOLD). It applies only at
the next client start, not through the idle apply. The 6 h read, the 2 h
hold and the idle apply of decision 0102 arrive with a later version.

What comes next while the client runs:
- 0.2.0 is due from 2026-12-01T02:57Z and applies at the next client
  start after that.
- The next releases read is about 2026-12-01T07:54Z. That read stages
  0.3.0 with its own 24 h hold (from about 2026-12-01T09:53Z). From the
  version that brings the decision 0102 rules on, later versions apply
  while the game is idle.
- A manual apply now is refused by the rule: 0.2.0 is staged but not
  due, and 0.3.0 is not staged.

REL-AUTO-E2E facts (the row stays open): v0.3.0 published
2026-11-30T09:53:22Z; staged, applied and confirmed: none yet. v0.2.0
published 2026-11-30T02:57:06Z, staged 2026-11-30T07:54:34Z, applied
and confirmed: none yet.

Re-ack still to do: once the marker reads 0.3.0 or later, do the hello
proof on 8960 (decision 0054) and POST /api/web-data
{"enabled": true, "ack": 3}. Read back GET /api/web-data: web_data
true, acked true, ack_needed false, wording_version 3. The client has to
be running (it is started from the Start Menu shortcut) before the copy
can move at all.
