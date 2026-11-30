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
