"""Saved searches words (UTIL-SAVED-SEARCHES, decision 0036 amendment
2026-12-02).

The core's refusal sentences of POST /api/saved-searches
(server/al/savedsearches.py checks the entries; this module only words
them). Templates: docs/design/copy/savedsearch.md, edited in both places
together; tests/test_saved_searches.py pins every sentence on the sheet.
Constants only; stdlib only.
"""

MAX_ENTRIES = 20  # savedsearches.MAX_ENTRIES (a test keeps them equal)
MAX_LABEL = 40  # savedsearches.MAX_LABEL
MAX_SEARCH = 250  # savedsearches.MAX_SEARCH

BAD_BODY = "That change was not understood. Try again."
BAD_LABEL = f"Give it a name of up to {MAX_LABEL} characters."
BAD_SEARCH = f"A search string is 1 to {MAX_SEARCH} characters on one line."
BAD_LINK = ("Only https links to the trade site, poe.ninja, poe2db, the wiki, maxroll "
            "or GitHub can be saved. Check the link.")
FULL = f"You have {MAX_ENTRIES} saved. Remove one first."
SAME = "That one is saved already."
GONE = "That one is not saved any more."
