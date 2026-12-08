"""CONFIG-READ-BOUND: config/local.json is read under a cap and must be a
JSON object, both by paths.load_local_config and Core._read_config_strict."""

import json

import pytest

from server.al import jsonfile, paths
from server.al.core import ConfigUnreadable, Core


def _big(path):
    # a valid JSON object just over 2 MB
    path.write_text('{"pad": "' + "x" * (2 * 1024 * 1024) + '"}\n',
                    encoding="ascii")


def _bad_files(tmp_path):
    big = tmp_path / "big" / "local.json"
    big.parent.mkdir()
    _big(big)
    lst = tmp_path / "lst" / "local.json"
    lst.parent.mkdir()
    lst.write_text('[1, 2, 3]\n', encoding="ascii")
    num = tmp_path / "num" / "local.json"
    num.parent.mkdir()
    num.write_text('42\n', encoding="ascii")
    return [big, lst, num]


def test_cap_is_one_megabyte():
    assert paths.LOCAL_CONFIG_MAX_BYTES == 1024 * 1024


def test_load_local_config_refuses_big_or_non_object(tmp_path, monkeypatch):
    for f in _bad_files(tmp_path):
        monkeypatch.setattr(paths, "local_config_file", lambda f=f: f)
        assert paths.load_local_config() == {}


def test_load_local_config_reads_a_normal_file(tmp_path, monkeypatch):
    f = tmp_path / "local.json"
    f.write_text('{"contact": "c", "league": "L"}\n', encoding="ascii")
    monkeypatch.setattr(paths, "local_config_file", lambda: f)
    assert paths.load_local_config() == {"contact": "c", "league": "L"}
    monkeypatch.setattr(paths, "local_config_file",
                        lambda: tmp_path / "missing.json")
    assert paths.load_local_config() == {}


def test_strict_read_raises_for_big_or_non_object(tmp_path):
    for f in _bad_files(tmp_path):
        core = Core(runtime=f.parent, tail=False, config_path=f)
        with pytest.raises(ConfigUnreadable):
            core._read_config_strict()
        # a write never wipes the file either
        before = f.read_bytes()
        with pytest.raises(ConfigUnreadable):
            core._write_config({"league": "X"})
        assert f.read_bytes() == before


def test_strict_read_restores_big_file_from_bak(tmp_path):
    f = tmp_path / "local.json"
    jsonfile.write_json(f, {"contact": "c"}, indent=2, backup=True)
    core = Core(runtime=tmp_path, tail=False, config_path=f)
    _big(f)
    assert core._read_config_strict() == {"contact": "c"}
    assert json.loads(f.read_text(encoding="ascii")) == {"contact": "c"}


def test_tick_config_never_reads_a_big_file(tmp_path, monkeypatch):
    f = tmp_path / "local.json"
    _big(f)
    core = Core(runtime=tmp_path, tail=False, config_path=f)
    reads = []
    monkeypatch.setattr(core, "_read_config_bytes",
                        lambda: reads.append(1) or f.read_bytes())
    core._config_cache = None
    assert core._config() == {}
    assert reads == []
    f.write_text('{"web_data": true}\n', encoding="ascii")
    assert core.web_data_enabled() is True


def test_strict_read_normal_and_missing(tmp_path):
    f = tmp_path / "local.json"
    core = Core(runtime=tmp_path, tail=False, config_path=f)
    assert core._read_config_strict() == {}
    f.write_text('{"contact": "c"}\n', encoding="ascii")
    assert core._read_config_strict() == {"contact": "c"}
