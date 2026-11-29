"""TC-ROT-GATES (decision 0100 item 4): the enemy exposure options that
Path of Building itself flag-gates (`ifFlag =
"Condition:CanApply<Element>Exposure"`), read as TEXT from the pinned
PoB-PoE2 checkout's src/Modules/ConfigOptions.lua, only while the checkout
marker names the pinned archive and the file matches its pob2_files sha256.
Never run as Lua.

Every checkout here is synthetic, written into tmp_path for this test
(shape only, not PoB's text); the real pinned checkout is guarded by
tests/test_tc_pob_drift_guard.py. No network, no process.
"""

import hashlib
import json

from server.al.theorycraft import pobconfig, pobtext

ARCHIVE = "a" * 64
TOP = "PoB-Top-1"

OPTIONS = """-- synthetic config options
local function helper()
end
return {
\t{ section = "Enemy", col = 3 },
\t{ var = "conditionEnemyShocked", type = "check", label = "Is it shocked?", apply = function(val, modList, enemyModList)
\t\tenemyModList:NewMod("Condition:Shocked", "FLAG", true, "Config")
\tend },
\t{ var = "conditionEnemyFireExposure", type = "check", label = "Fire?", ifFlag = "Condition:CanApplyFireExposure", tooltip = "x", apply = function(val, modList, enemyModList)
\t\tenemyModList:NewMod("FireExposure", "BASE", 20, "Config")
\tend },
\t{ var = "conditionEnemyColdExposure", type = "check", label = "Cold?", ifFlag = "Condition:CanApplyColdExposure", apply = function(val, modList, enemyModList)
\tend },
\t{ var = "conditionEnemyChaosExposure", type = "check", label = "Chaos?", apply = function(val, modList, enemyModList)
\tend },
\t{ var = "conditionEnemyLightningExposure", type = "check", label = "Lightning?", ifFlag = "Condition:CanApplyLightningExposure", apply = function(val, modList, enemyModList)
\tend },
\t{ var = "conditionOtherGated", type = "check", label = "Gated", ifFlag = "Condition:Something", apply = function(val, modList, enemyModList)
\tend },
}
"""


def test_parse_keeps_only_flag_gated_exposure_options_in_file_order():
    gates = pobconfig.parse_exposure_gates(OPTIONS)
    assert list(gates) == ["conditionEnemyFireExposure", "conditionEnemyColdExposure",
                           "conditionEnemyLightningExposure"]
    assert gates["conditionEnemyFireExposure"] == {
        "element": "Fire", "flag": "Condition:CanApplyFireExposure"}
    # ungated exposure, shock and other gated conditions are never listed
    assert "conditionEnemyChaosExposure" not in gates
    assert "conditionEnemyShocked" not in gates
    assert "conditionOtherGated" not in gates


def test_parse_refuses_what_it_cannot_read_exactly():
    # a flag naming another element than the option's var: left out
    crossed = ('\t{ var = "conditionEnemyFireExposure", type = "check", '
               'ifFlag = "Condition:CanApplyColdExposure", label = "x" },\n')
    assert pobconfig.parse_exposure_gates(crossed) == {}
    # not a check option: left out
    count = ('\t{ var = "conditionEnemyFireExposure", type = "count", '
             'ifFlag = "Condition:CanApplyFireExposure" },\n')
    assert pobconfig.parse_exposure_gates(count) == {}
    # a table-form flag is not a plain string: left out
    table = ('\t{ var = "conditionEnemyFireExposure", type = "check", '
             'ifFlag = { "Condition:CanApplyFireExposure" } },\n')
    assert pobconfig.parse_exposure_gates(table) == {}
    # nested deeper than one tab (inside a function or list): not an option line
    nested = ('\t\t{ var = "conditionEnemyFireExposure", type = "check", '
              'ifFlag = "Condition:CanApplyFireExposure" },\n')
    assert pobconfig.parse_exposure_gates(nested) == {}
    # one var given twice, even once ungated: dropped, never guessed
    twice = OPTIONS + ('\t{ var = "conditionEnemyColdExposure", type = "check", '
                       'label = "again" },\n')
    gates = pobconfig.parse_exposure_gates(twice)
    assert "conditionEnemyColdExposure" not in gates
    assert set(gates) == {"conditionEnemyFireExposure", "conditionEnemyLightningExposure"}
    # CRLF reads the same
    assert pobconfig.parse_exposure_gates(OPTIONS.replace("\n", "\r\n")) == \
        pobconfig.parse_exposure_gates(OPTIONS)
    # not text, or too many lines
    assert pobconfig.parse_exposure_gates(None) == {}
    assert pobconfig.parse_exposure_gates(b"x") == {}
    assert pobconfig.parse_exposure_gates("\n" * (pobtext.MAX_LINES + 1)) == {}


def test_parse_never_runs_lua():
    src = (pobconfig.__file__)
    text = open(src, encoding="ascii").read()
    for word in ("subprocess", "luajit", "bridge", "exec(", "eval("):
        assert word not in text


def _checkout(tmp_path, text=OPTIONS, archive=ARCHIVE, pin_sha=None, size=None):
    root = tmp_path / TOP
    p = root.joinpath(*pobconfig.REL.split("/"))
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = text.encode("utf-8")
    p.write_bytes(raw)
    (root / pobtext.MARKER).write_text(json.dumps({"archive_sha256": archive}),
                                       encoding="ascii")
    pins = {"pob2": {"top_dir": TOP, "archive_sha256": ARCHIVE, "commit": "c" * 40},
            "pob2_files": {pobconfig.REL: {
                "sha256": pin_sha or hashlib.sha256(raw).hexdigest(),
                "size": size if size is not None else len(raw), "commit": "c" * 40}}}
    pins_path = tmp_path / "tc_pins.json"
    pins_path.write_text(json.dumps(pins), encoding="ascii")
    return root, pins, pins_path


def test_load_reads_only_the_pinned_file(tmp_path):
    root, pins, _ = _checkout(tmp_path)
    assert list(pobconfig.load_exposure_gates(root, pins)) == [
        "conditionEnemyFireExposure", "conditionEnemyColdExposure",
        "conditionEnemyLightningExposure"]


def test_load_refuses_a_wrong_hash_marker_or_entry(tmp_path):
    root, pins, _ = _checkout(tmp_path / "a", pin_sha="b" * 64)
    assert pobconfig.load_exposure_gates(root, pins) == {}
    root, pins, _ = _checkout(tmp_path / "b", archive="d" * 64)
    assert pobconfig.load_exposure_gates(root, pins) == {}
    root, pins, _ = _checkout(tmp_path / "c")
    pins["pob2_files"].pop(pobconfig.REL)
    assert pobconfig.load_exposure_gates(root, pins) == {}
    pins["pob2_files"][pobconfig.REL] = {"sha256": "not hex"}
    assert pobconfig.load_exposure_gates(root, pins) == {}
    assert pobconfig.load_exposure_gates(root, None) == {}
    assert pobconfig.load_exposure_gates(tmp_path / "missing", pins) == {}


def test_load_refuses_a_file_over_the_cap(tmp_path):
    big = OPTIONS + "-- " + "x" * pobconfig.MAX_BYTES + "\n"
    root, pins, _ = _checkout(tmp_path, text=big)
    assert pobconfig.load_exposure_gates(root, pins) == {}


def test_reader_reads_once_per_pin(tmp_path):
    root, pins, pins_path = _checkout(tmp_path)
    reader = pobconfig.ExposureGates(pins_path=pins_path, root=root)
    first = reader.get()
    assert set(first) == {"conditionEnemyFireExposure", "conditionEnemyColdExposure",
                          "conditionEnemyLightningExposure"}
    assert reader.get() is first
    assert reader.elements() == ["Fire", "Cold", "Lightning"]
    # a missing pins file reads as nothing, never raises
    assert pobconfig.ExposureGates(pins_path=tmp_path / "none.json", root=root).get() == {}


def test_core_builds_the_reader_at_start():
    from pathlib import Path
    core = Path(pobconfig.__file__).parents[1].joinpath("core.py").read_text(encoding="ascii")
    assert "self.exposure_gates = pobconfig.ExposureGates()" in core
