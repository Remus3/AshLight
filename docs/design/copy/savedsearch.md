# Copy sheet: savedsearch

The saved searches block of Settings > Appearance and tools
(UTIL-SAVED-SEARCHES, decision 0036 amendment 2026-12-02): the dashboard
words of `web/savedsearch.js`, the block's markup in `web/index.html`, the
backup option and sentences of `web/settingsio.js`, and the core's refusal
sentences in `server/al/savedsearches.py`. The rules that bind every
string stay in design 0001 ([0001-design-system.md](../0001-design-system.md)).
app/test/savedsearch.test.js checks that every dashboard string below is
here word for word; tests/test_saved_searches.py pins the core sentences.

## Block

- Title: Saved searches
- Help: Keep up to 20 of your own search strings and trade links. AshLight's own search strings stay on the Search strings card.
- Fields: Kind (Search string, Trade link), Name, Text or link; button Save (Full (20) when 20 are saved).
- Row controls: Copy (search strings), Open (trade links, opens in the player's browser), Remove.
- Empty list: Nothing saved yet.

## Row and pager labels

- Copy <name> (the Copy button's name), Remove <name>, Open <name> in your browser.
- Prev, Next, Page <n> of <m>; button names Previous page of saved searches, Next page of saved searches.
- Field label: Text or link.
- Remove takes one click with no confirm: an entry is a short line the
  player typed or pasted and can save again in one step (design 0001 7.1
  weighed; Kindler's tab close keeps its confirm because a tab holds a
  generated result).

## Answers (beside the controls, not a live region)

- Nothing saved yet.
- Saved.
- Removed.
- Saved for now. AshLight keeps trying to write it to disk.
- Not saved. Try again.
- Can't reach AshLight - is it running?
- Copied - paste it into the search box in game.
- Can't copy here. The text is selected: press Ctrl+C.
- Give it a name first.
- Paste the search string or link first.

## Core refusals (POST /api/saved-searches, status 400)

- That change was not understood. Try again.
- Give it a name of up to 40 characters.
- A search string is 1 to 250 characters on one line.
- Only https links to the trade site, poe.ninja, poe2db, the wiki, maxroll or GitHub can be saved. Check the link.
  (The sites named are the hosts of config/link_hosts.json; the sentence
  changes with that list.)
- You have 20 saved. Remove one first.
- That one is saved already.
- That one is not saved any more.

## Settings backup

- Option: Include my saved searches
- Export tail: Your saved searches are in it too.
- Export tail when some did not fit: <n> saved searches didn't fit in the backup and stayed only on this computer.
- Import: Added <n> saved searches. Left out <n> saved searches: AshLight keeps at most 20. Your saved searches were already here.
