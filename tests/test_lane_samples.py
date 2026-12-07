"""Direct tests for tools/lane_samples.py: begin, set_cap, enforce_cap, finish.

Pure tmp_path; recycle_fn and clock are injected, so no Recycle Bin, sidecar or
clock is touched.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lane_samples as ls  # noqa: E402

T0 = 1_800_000_000  # a fixed clock value (epoch 0 is invalid on Windows)


def _ledger_rows(d):
    p = Path(d) / "ledger.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="ascii").splitlines() if x]


def _repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    return r


def _sidecar(tmp_path):
    s = tmp_path / "side"
    s.mkdir()
    return s


def test_begin_one_in_twenty_first_sampled(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    got = [ls.begin(root, sidecar=side) for _ in range(41)]
    sampled = [i for i, g in enumerate(got) if g]
    assert sampled == [0, 20, 40]
    assert len(set(got[i] for i in sampled)) == 3
    state = json.loads((side / ls.SUB / "state.json").read_text())
    assert state == {"lanes": 41}


def test_begin_retry_always_sampled_and_does_not_count(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    assert ls.begin(root, sidecar=side)  # count 0 -> sampled, now 1
    assert ls.begin(root, retry=True, sidecar=side)
    assert ls.begin(root, retry=True, sidecar=side)
    state = json.loads((side / ls.SUB / "state.json").read_text())
    assert state == {"lanes": 1}
    assert ls.begin(root, sidecar=side) is None  # count 1 is not a sample


def test_begin_retry_without_state_file(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    assert ls.begin(root, retry=True, sidecar=side)
    assert not (side / ls.SUB / "state.json").exists()


def test_begin_none_when_sample_dir_in_tree(tmp_path):
    root = _repo(tmp_path)
    inside = root / "sidecar"
    inside.mkdir()
    assert ls.begin(root, sidecar=inside) is None
    assert ls.begin(root, retry=True, sidecar=inside) is None
    assert not (inside / ls.SUB).exists()


def test_begin_bad_state_counts_from_zero(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    d = side / ls.SUB
    d.mkdir()
    (d / "state.json").write_text('{"lanes": -4}')
    assert ls.begin(root, sidecar=side)
    assert json.loads((d / "state.json").read_text()) == {"lanes": 1}


def _fill_ledger(d, n, size=100):
    d.mkdir(parents=True, exist_ok=True)
    for i in range(n):
        ls._ledger(d, event="sample", bytes=size + i)


def test_set_cap_none_below_first_n(tmp_path):
    d = tmp_path / "d"
    _fill_ledger(d, ls.FIRST_N - 1)
    assert ls.set_cap(d, clock=lambda: T0) is None
    assert not (d / "cap.json").exists()


def test_set_cap_twice_the_sum_and_written_once(tmp_path):
    d = tmp_path / "d"
    _fill_ledger(d, ls.FIRST_N)
    total = sum(100 + i for i in range(ls.FIRST_N))
    assert ls.set_cap(d, clock=lambda: T0) == ls.CAP_FACTOR * total
    doc = json.loads((d / "cap.json").read_text())
    assert doc["cap_bytes"] == 2 * total
    assert doc["total_bytes"] == total
    assert doc["measured_n"] == ls.FIRST_N
    assert doc["max_bytes"] == 100 + ls.FIRST_N - 1
    first = (d / "cap.json").read_text()
    _fill_ledger(d, 5, size=9999)  # more samples change nothing
    assert ls.set_cap(d, clock=lambda: T0 + 5) == 2 * total
    assert (d / "cap.json").read_text() == first


def test_set_cap_ignores_non_int_bytes(tmp_path):
    d = tmp_path / "d"
    _fill_ledger(d, ls.FIRST_N - 1)
    ls._ledger(d, event="sample", bytes="x")
    ls._ledger(d, event="no-transcript")
    assert ls.set_cap(d, clock=lambda: T0) is None


def _samples(d, sizes):
    sd = d / "samples"
    sd.mkdir(parents=True, exist_ok=True)
    for i, n in enumerate(sizes):
        (sd / f"2026010{i}-000000-x-s{i}.jsonl").write_bytes(b"a" * n)
    return ls._samples(d)


def test_enforce_cap_oldest_first_newest_kept(tmp_path):
    d = tmp_path / "d"
    files = _samples(d, [10, 10, 10, 10])
    seen = []

    def rec(p):
        seen.append(p.name)
        p.unlink()
        return True

    gone = ls.enforce_cap(d, 25, rec)
    assert gone == [files[0].name, files[1].name]
    assert seen == gone
    assert [p.name for p in ls._samples(d)] == [files[2].name, files[3].name]


def test_enforce_cap_never_removes_newest(tmp_path):
    d = tmp_path / "d"
    files = _samples(d, [10, 50])
    gone = ls.enforce_cap(d, 0, lambda p: (p.unlink(), True)[1])
    assert gone == [files[0].name]
    assert files[1].exists()


def test_enforce_cap_under_cap_noop(tmp_path):
    d = tmp_path / "d"
    _samples(d, [10, 10])
    assert ls.enforce_cap(d, 20, lambda p: (_ for _ in ()).throw(AssertionError)) == []


def test_enforce_cap_stops_at_first_refusal(tmp_path):
    d = tmp_path / "d"
    files = _samples(d, [10, 10, 10, 10])
    calls = []

    def refuse(p):
        calls.append(p.name)
        return False

    assert ls.enforce_cap(d, 0, refuse) == []
    assert calls == [files[0].name]
    assert all(p.exists() for p in files)
    rows = _ledger_rows(d)
    assert rows == [{"event": "recycle-failed", "sample": files[0].name}]


def _transcript(tmp_path, sid, data=b'{"a":1}\n'):
    cfg = tmp_path / "cfg"
    proj = cfg / "projects" / "slug"
    proj.mkdir(parents=True, exist_ok=True)
    (proj / f"{sid}.jsonl").write_bytes(data)
    return [cfg]


def test_finish_no_session_id_is_none(tmp_path):
    side = _sidecar(tmp_path)
    assert ls.finish(_repo(tmp_path), None, "x", roots=[], sidecar=side) is None
    assert not (side / ls.SUB).exists()


def test_finish_no_transcript_writes_ledger_line(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    (side / ls.SUB).mkdir()
    out = ls.finish(root, "sid-1", "my item!", roots=[tmp_path / "none"],
                    sidecar=side, clock=lambda: T0, recycle_fn=lambda p: False)
    assert out is None
    rows = _ledger_rows(side / ls.SUB)
    assert len(rows) == 1
    assert rows[0]["event"] == "no-transcript"
    assert rows[0]["session_id"] == "sid-1"
    assert rows[0]["item"] == "my-item"


def test_finish_copies_transcript_and_records(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    roots = _transcript(tmp_path, "sid-2", b"hello\n")
    out = ls.finish(root, "sid-2", "row", roots=roots, sidecar=side,
                    clock=lambda: T0, recycle_fn=lambda p: True)
    assert out is not None and out.read_bytes() == b"hello\n"
    assert out.parent == side / ls.SUB / "samples"
    assert out.name.endswith("-row-sid-2.jsonl")
    rows = _ledger_rows(side / ls.SUB)
    assert rows[0]["event"] == "sample" and rows[0]["bytes"] == 6
    assert not list(out.parent.glob("*.tmp"))


def test_finish_in_tree_is_none(tmp_path):
    root = _repo(tmp_path)
    inside = root / "side"
    inside.mkdir()
    roots = _transcript(tmp_path, "sid-3")
    assert ls.finish(root, "sid-3", "x", roots=roots, sidecar=inside) is None
    assert not (inside / ls.SUB).exists()


def test_finish_enforces_cap_and_ledgers_recycled(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    d = side / ls.SUB
    _fill_ledger(d, ls.FIRST_N, size=1)  # cap = 2 * sum of 1..20 = 420 bytes
    (d / "cap.json").write_text(json.dumps({"cap_bytes": 10}))
    old = _samples(d, [8])
    roots = _transcript(tmp_path, "sid-4", b"b" * 8)
    recycled = []

    def rec(p):
        recycled.append(p.name)
        p.unlink()
        return True

    out = ls.finish(root, "sid-4", "new", roots=roots, sidecar=side,
                    clock=lambda: T0, recycle_fn=rec)
    assert out is not None and out.exists()
    assert recycled == [old[0].name]
    assert {"event": "recycled", "sample": old[0].name}.items() <= _ledger_rows(d)[-1].items()


def test_finish_never_raises(tmp_path):
    root, side = _repo(tmp_path), _sidecar(tmp_path)
    roots = _transcript(tmp_path, "sid-5")

    def boom(p):
        raise RuntimeError("bad")

    d = side / ls.SUB
    _fill_ledger(d, ls.FIRST_N, size=1)
    (d / "cap.json").write_text(json.dumps({"cap_bytes": 0}))
    _samples(d, [5])
    assert ls.finish(root, "sid-5", "x", roots=roots, sidecar=side,
                     clock=lambda: T0, recycle_fn=boom) is None
    assert _ledger_rows(d)[-1]["event"] == "error"
    # a non-clock failure with no sample dir is also swallowed
    assert ls.finish(root, "sid-5", "x", roots=roots, sidecar=side,
                     clock=lambda: "bad") is None
