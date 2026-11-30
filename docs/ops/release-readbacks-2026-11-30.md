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
