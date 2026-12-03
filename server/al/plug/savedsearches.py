"""UTIL-SAVED-SEARCHES (decision 0036 amendment 2026-12-02): the saved
search strings and trade links store and its token-gated routes, through
the plug seam (decision 0056).

attach(core) makes one savedsearches.SavedSearches per core
(core.saved_searches, ops/runtime/saved_searches.json), its jsonfile.Saver
in core.savers["searches"] (plug/stores.py shows the one Checks row while it
is unsaved) and a tick that retries an unsaved save with the Saver's
back-off.

GET /api/saved-searches answers {"schema", "max", "entries"}.
POST /api/saved-searches takes {"op": "add", "kind": "search" | "link",
"label", "text"} or {"op": "remove", "id"} and answers the new view plus
"saved" (false while the change waits for its retry; it is kept in
memory). A refused change is a 400 with the player's sentence. Both run
behind the handler's Host / Origin / Sec-Fetch-Site / token guard; the body
is capped at the handler's MAX_BODY (4096). Nothing is copied, opened or
sent from here: the dashboard copies a string or opens a link only on the
player's click (decisions 0014, 0041).
"""

import logging
import time

from .. import jsonfile, savedsearches

ORDER = 100
SAVER = "searches"

log = logging.getLogger("al.savedsearches")


def attach(core):
    """One store per core, its Saver and its retry tick."""
    store = savedsearches.SavedSearches(savedsearches.default_path(core.runtime))
    core.saved_searches = store
    saver = jsonfile.Saver(store.save, clock=lambda: getattr(
        core, "store_clock", time.monotonic)())
    savers = getattr(core, "savers", None)
    if savers is None:
        savers = core.savers = {}
    savers[SAVER] = saver
    core.add_tick("tick_saved_searches", lambda: tick(core))


def tick(core):
    """Retry an unsaved change (back-off in the Saver). True when nothing
    is left unsaved."""
    saver = core.savers.get(SAVER)
    return True if saver is None else saver.flush()


def _store(req):
    core = req.server.core
    if getattr(core, "saved_searches", None) is None:  # attach did not run
        attach(core)
    return core, core.saved_searches


def get_searches(req, query, extra):
    _core, store = _store(req)
    return req._json(200, store.view(), extra)


def post_searches(req, query, extra):
    body = req._read_json()
    if body is None:
        return None
    core, store = _store(req)
    saved = True
    try:
        op = body.get("op") if isinstance(body, dict) else None
        if op == "add" and set(body) == {"op", "kind", "label", "text"}:
            store.add(body["kind"], body["label"], body["text"])
        elif op == "remove" and set(body) == {"op", "id"}:
            store.remove(body["id"])
        else:
            raise savedsearches.SearchError(savedsearches.BAD_BODY)
    except savedsearches.SearchError as exc:
        return req._json(400, {"error": str(exc)}, extra)
    except OSError as exc:
        log.warning("saved searches not saved yet: %s", type(exc).__name__)
        core.savers[SAVER].mark()
        saved = False
    return req._json(200, dict(store.view(), saved=saved), extra)


ROUTES = {
    ("GET", "/api/saved-searches"): get_searches,
    ("POST", "/api/saved-searches"): post_searches,
}
