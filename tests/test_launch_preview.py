"""GATE-PREVIEW-CHECK (2026-12-11): the launch gate (tools/watch_sources/
launch.py) must not take a live_version that is only the tag of a pending
preview. On 2026-12-11 the ggg-tree record read version 1.0.0, title
"1.0.0 preview", preview true and live_version 1.0.0 (GGG tagged the
preview commit), and GATE-POE2-10 flipped before launch.

Hermetic: the shared helpers of tests/launch_watch_util.py (scratch root,
fake clock, a transport that refuses every request)."""

import launch_watch_util as twl
import upstream_watch as uw


def test_tagged_preview_record_flips_nothing(tmp_path):
    root, d = twl._root(tmp_path), twl._sources(tmp_path)
    # The exact record the ggg-tree source wrote on 2026-12-11.
    twl._record(root, "ggg-tree", version="1.0.0", title="1.0.0 preview",
                preview=True, live_version="1.0.0",
                sha="73854d1d3484e99dac5a4f82f3b6e0ab9ee45c18")
    twl._tick(root, d, twl._at(2026, 12, 11, 9))
    assert uw.pending(root) == []


def test_live_release_older_than_a_pending_preview_still_counts(tmp_path):
    root, d = twl._root(tmp_path), twl._sources(tmp_path)
    twl._record(root, "ggg-tree", version="1.0.1", title="1.0.1 preview",
                preview=True, live_version="1.0.0")
    twl._tick(root, d, twl._at(2026, 12, 12))
    assert twl._kinds(root) == [("launch", "gatepoe210", "poe2-10:ggg-tree:1.0.0")]


def test_non_preview_record_of_the_same_version_counts(tmp_path):
    root, d = twl._root(tmp_path), twl._sources(tmp_path)
    twl._record(root, "ggg-tree", version="1.0.0", title="1.0.0",
                preview=False, live_version="1.0.0")
    twl._tick(root, d, twl._at(2026, 12, 12))
    assert twl._kinds(root) == [("launch", "gatepoe210", "poe2-10:ggg-tree:1.0.0")]
