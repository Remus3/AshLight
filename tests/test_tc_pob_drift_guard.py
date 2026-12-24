"""MATH-POB-DRIFT-GUARD: fail loudly when the pinned Path of Building PoE2
checkout no longer has the API shape bridge.lua relies on (decision 0028),
so a TC-DRIFT pin move (decision 0025) cannot silently break the calc.

Static part: reads the installed, unmodified checkout's Lua sources (no
luajit needed) for every name bridge.lua uses: the HeadlessWrapper launch
object and callbacks, the BUILD mode, the items / calcs tabs and the item
class. Live part: the bridge starts, finds the launch object, loads the
reference build and PoB's output table still carries the keys calcwire
maps. Each failure names what moved, where, and what to update.

Skips when the checkout (static) or the component / reference (live) is
absent; tests/test_tc_bridge.py keeps the fake-bridge protocol tests.
"""

import json
import re

import pytest

import tc_live_util
from tc_live_util import LIVE_CALC, LIVE_REF, reference

from server.al import paths
from server.al.theorycraft import bridge, calcwire, pobtext

try:
    COMP = bridge.component_paths()
    SRC = COMP["pob_src"]
except (OSError, ValueError, KeyError):  # pins unreadable: nothing to guard
    COMP, SRC = None, None
HAVE_SRC = SRC is not None and (SRC / "HeadlessWrapper.lua").is_file()
BRIDGE_LUA = bridge.SCRIPT.read_text(encoding="ascii")

STATIC = pytest.mark.skipif(not HAVE_SRC, reason="pinned PoB checkout absent "
                            "(setup.ps1 -TcCalc)")

FIX_HINT = ("Update server/al/theorycraft/bridge.lua (and this guard) before "
            "moving the PoB pin in config/tc_pins.json (TC-DRIFT, decision 0025).")

# (file under src/, regex that must match, what it is, the bridge.lua token
# that relies on it)
# A rel of "A.lua|B.lua" passes when any one of those files matches.
# TC-BRIDGE-NEXT: the launch object rows accept either launch shape: the
# pinned `local mainObject` read through runCallback's upvalue, or a global
# `__mainObject__` (the expected 1.0-era shape), set in HeadlessWrapper.lua
# or Launch.lua. POB-V0-25-0: v0.25.0 moved SetMainObject() (which sets the
# global `__mainObject__`) into _SimpleGraphic.def.lua, which its
# HeadlessWrapper.lua loads first.
LAUNCH_FILES = "HeadlessWrapper.lua|Launch.lua|_SimpleGraphic.def.lua"
MAIN_OBJ = r"(?:mainObject|__mainObject__)"
SHAPE = [
    (LAUNCH_FILES, r"^\s*(local\s+)?" + MAIN_OBJ + r"\b", "the launch object "
     "variable `mainObject` (local or global) or the global `__mainObject__`",
     "mainObject"),
    (LAUNCH_FILES, r"function\s+SetMainObject\s*\(|^\s*__mainObject__\s*=",
     "SetMainObject() or a `__mainObject__ =` assignment", "__mainObject__"),
    ("HeadlessWrapper.lua", r"function\s+runCallback\s*\(", "runCallback()",
     "runCallback"),
    ("HeadlessWrapper.lua", r"runCallback[\s\S]*" + MAIN_OBJ + r"\[name\]",
     "runCallback() calling mainObject[name] or __mainObject__[name] (bridge.lua "
     "reads mainObject from its upvalue, else the global)", "getupvalue"),
    ("HeadlessWrapper.lua", r"function\s+loadBuildFromXML\s*\(", "loadBuildFromXML()",
     "loadBuildFromXML"),
    ("HeadlessWrapper.lua", r"dofile\(\s*\"Launch\.lua\"\s*\)", "dofile(\"Launch.lua\")",
     "dofile"),
    ("HeadlessWrapper.lua", r"promptMsg", "mainObject.promptMsg", "promptMsg"),
    # a load PoB refuses (decision 0022, amendment of 2026-12-24)
    ("Launch.lua", r"function\s+launch:ShowPrompt\([^)]*\)\s*self\.promptMsg\s*="
     r"[\s\S]+?function\s+launch:ShowErrMsg\([\s\S]{0,400}?self:ShowPrompt\(",
     "launch:ShowErrMsg() setting promptMsg", "promptMsg"),
    ("Modules/Build.lua",
     r"self:OpenConversionPopup\(\)\s*return\s*end\s*self\.abortSave\s*=\s*true"
     r"[\s\S]+?if\s+self\.treeTab:Load\([^\n]*\n\s*self:CloseBuild\(\)\s*return"
     r"[\s\S]+?self\.calcsTab:BuildOutput\(\)[\s\S]+?self\.abortSave\s*=\s*false"
     r"\s*self:SyncLoadouts\(\)\s*end",
     "build.abortSave false only as the last step of buildMode:Init", "abortSave"),
    ("Modules/Build.lua", r"t_insert\(self\.xmlSectionList,\s*node\)",
     "build.xmlSectionList", "xmlSectionList"),
    ("Classes/TreeTab.lua", r"node\.attrib\.treeVersion\s+and\s+not\s+"
     r"treeVersions\[node\.attrib\.treeVersion\]\s+then[\s\S]{0,400}?return\s+true",
     "TreeTab:Load refusing an unknown tree version", "treeVersions["),
    ("GameVersions.lua", r"^liveTargetVersion\s*=\s*\"", "liveTargetVersion",
     "liveTargetVersion"),
    ("GameVersions.lua", r"^latestTreeVersion\s*=", "latestTreeVersion", "latestTreeVersion"),
    ("Modules/Main.lua", r"self\.modes\[\"BUILD\"\]", "main.modes[\"BUILD\"]",
     'modes["BUILD"]'),
    ("Modules/Main.lua", r"function\s+main:SetMode\s*\(", "main:SetMode()", "SetMode"),
    ("Modules/Build.lua", r"self\.itemsTab\s*=\s*new\(\"ItemsTab\"", "build.itemsTab",
     "itemsTab"),
    ("Modules/Build.lua", r"self\.calcsTab\s*=\s*new\(\"CalcsTab\"", "build.calcsTab",
     "calcsTab"),
    ("Modules/Build.lua", r"self\.buildFlag\s*=\s*true", "build.buildFlag", "buildFlag"),
    # POB-V0-25-0: v0.25.0 refuses constructor arguments to new() (an
    # "Extra argument" error) and builds an item by new("Item"):Item(raw);
    # v0.23.1 took new("Item", raw). bridge.lua's new_item() picks the shape
    # from common.classes.Item; both rows below must hold for one of them.
    ("Modules/Common.lua", r"function\s+new\s*\(\s*className\s*,\s*(?:\.\.\.|extraArg)",
     "new(className, ...) or new(className, extraArg)", 'new("Item"'),
    ("Classes/Item.lua",
     r"newClass\(\"Item\",\s*function\s*\(\s*self\s*,\s*raw\b|"
     r"function\s+ItemClass:Item\s*\(\s*raw\b",
     "the Item constructor taking the raw item text (old or new style)", "ItemClass"),
    ("Modules/Common.lua", r"^common\.classes\s*=", "the common.classes registry",
     "common.classes"),
    ("Classes/ItemsTab.lua", r"self\.slots\s*=", "itemsTab.slots", ".slots["),
    ("Classes/ItemsTab.lua", r"function\s+ItemsTabClass:AddItem\s*\(\s*item\s*,\s*noAutoEquip",
     "ItemsTab:AddItem(item, noAutoEquip, ...)", "AddItem(item, true)"),
    ("Classes/ItemsTab.lua", r"function\s+ItemsTabClass:PopulateSlots\s*\(",
     "ItemsTab:PopulateSlots()", "PopulateSlots"),
    ("Classes/ItemsTab.lua", r"newClass\(\"ItemsTab\",\s*\"UndoHandler\"",
     "ItemsTab inheriting UndoHandler", "AddUndoState"),
    ("Classes/UndoHandler.lua", r"function\s+UndoHandlerClass:AddUndoState\s*\(",
     "UndoHandler:AddUndoState()", "AddUndoState"),
    ("Classes/CalcsTab.lua", r"function\s+CalcsTabClass:BuildOutput\s*\(",
     "CalcsTab:BuildOutput()", "BuildOutput"),
    ("Classes/CalcsTab.lua", r"self\.mainOutput\s*=", "calcsTab.mainOutput", "mainOutput"),
    # TC-CALC-WHY (decision 0104): calc_why reads the breakdown table PoB
    # fills on its calcs-tab pass, its attack passes and its own line labels
    ("Classes/CalcsTab.lua", r"self\.calcsEnv\s*=\s*self\.calcs\.buildOutput\([^)]*\"CALCS\"\)",
     "calcsTab.calcsEnv (the CALCS pass)", "calcsEnv"),
    # POB-V0-25-0: v0.25.0 gates the fill on env.buildBreakdown, which
    # CalcSetup.lua sets for the MAIN and CALCS passes (and clears for the
    # per-skill sub-passes); v0.23.1 gated it on env.mode == "CALCS"
    ("Modules/CalcPerform.lua",
     r"(?:env\.mode\s*==\s*\"CALCS\"|env\.buildBreakdown)[\s\S]{0,300}"
     r"env\.player\.breakdown\s*=\s*breakdown",
     "env.player.breakdown filled on the CALCS pass", "env.player.breakdown"),
    ("Modules/CalcSetup.lua|Modules/CalcPerform.lua",
     r"env\.buildBreakdown\s*=[^\n]*\"CALCS\"|"
     r"env\.mode\s*==\s*\"CALCS\"[\s\S]{0,300}env\.player\.breakdown\s*=",
     "the breakdown gate open on the CALCS pass", "calcsEnv"),
    ("Modules/CalcOffence.lua", r"breakdown\.MainHand\s*=",
     "the attack pass breakdown under MainHand / OffHand", '"MainHand"'),
    ("Modules/CalcBreakdown.lua", r"\^8\(base\)", "PoB's \"(base)\" line label", '"(base)"'),
    ("Modules/CalcBreakdown.lua", r"\^8\(increased/reduced\)",
     "PoB's \"(increased/reduced)\" line label", '"(increased/reduced)"'),
    ("Modules/CalcBreakdown.lua", r"\^8\(more/less\)", "PoB's \"(more/less)\" line label",
     '"(more/less)"'),
    ("Classes/Item.lua", r"function\s+ItemClass:NormaliseQuality\s*\(",
     "Item:NormaliseQuality()", "NormaliseQuality"),
    ("Classes/Item.lua", r"function\s+ItemClass:BuildModList\s*\(",
     "Item:BuildModList()", "item:BuildModList"),
    ("Classes/Item.lua", r"function\s+ItemClass:GetPrimarySlot\s*\(",
     "Item:GetPrimarySlot()", "GetPrimarySlot"),
    ("Classes/ItemSlotControl.lua", r"function\s+ItemSlotClass:SetSelItemId\s*\(",
     "ItemSlot:SetSelItemId()", "SetSelItemId"),
    # TC-CALC-CONFINE-LUA: the lockdown runs after the HeadlessWrapper load,
    # so PoB's whole start (OnInit plus a first OnFrame) must happen inside
    # that load; lazy lcurl requires stay skipped by PoB's own require
    # wrapper (the lockdown empties package.cpath); PoB deletes a build file
    # only for its "~~temp~~" build, which the bridge never loads.
    ("HeadlessWrapper.lua", r"runCallback\(\"OnInit\"\)\s*\n\s*runCallback\(\"OnFrame\"\)",
     "PoB's start (OnInit plus one OnFrame) inside the HeadlessWrapper load", "lockdown"),
    ("HeadlessWrapper.lua", r"function\s+require\s*\([\s\S]{0,200}name\s*==\s*\"lcurl\.safe\"",
     "HeadlessWrapper's require skipping lcurl.safe", 'package.cpath = ""'),
    ("Modules/Build.lua", r"buildName\s*==\s*\"~~temp~~\"[\s\S]{0,200}os\.remove\(",
     "os.remove of the build file only for a \"~~temp~~\" build", "os.remove = function"),
]

# TC-CALC-CONFINE-LUA: what the lockdown in bridge.lua takes away must stay
# unused by PoB's code (top-level src/*.lua, Classes/, Modules/) and its Lua
# runtime libraries (runtime/lua/). Export/ is PoB's developer data tool and
# never loads headless. (regex, what is dropped, the bridge.lua token, scan
# the runtime libraries too)
DROPPED_RE = r"getlocal|setlocal|getupvalue|setupvalue|upvalueid|upvaluejoin|getregistry"
LOCKDOWN = [
    (r"\bos\.execute\b", "os.execute", "os.execute = nil", True),
    (r"\bio\.popen\b", "io.popen", "io.popen = nil", True),
    (r"\bos\.tmpname\b", "os.tmpname", "os.tmpname = nil", True),
    (r"\bpackage\.loadlib\b", "package.loadlib", "package.loadlib = nil", True),
    (r"\bio\.output\b", "io.output", "io.output = function", True),
    (r"\bdebug\.(?:" + DROPPED_RE + r"|setmetatable|setfenv|debug)\b",
     "the debug functions the lockdown drops", '"getupvalue"', True),
    # runtime/lua/sha2.lua picks ffi up optionally at start (before the
    # lockdown) and keeps its own reference; PoB's own code must not need it
    (r"\brequire\s*\(?\s*[\"']ffi[\"']", "require of ffi", 'package.loaded["ffi"] = nil',
     False),
]


def _pob_code_files(with_runtime):
    files = sorted(SRC.glob("*.lua"))
    for sub in ("Classes", "Modules"):
        files += sorted((SRC / sub).rglob("*.lua"))
    if with_runtime:
        files += sorted((SRC.parent / "runtime" / "lua").rglob("*.lua"))
    return files


def test_guard_covers_what_bridge_lua_uses():
    """Every guarded name is still used by bridge.lua (no stale rows), and
    the PoB names bridge.lua calls are all guarded."""
    for _, _, what, token in SHAPE:
        assert token in BRIDGE_LUA, f"guard row for {what}: bridge.lua no longer uses {token!r}"
    for _, what, token, _ in LOCKDOWN:
        assert token in BRIDGE_LUA, f"lockdown row for {what}: bridge.lua no longer has {token!r}"
    for name in DROPPED_RE.split("|"):
        assert f'"{name}"' in BRIDGE_LUA, f"bridge.lua no longer drops debug.{name}"
    guarded = {row[3] for row in SHAPE}
    for name in re.findall(r"(?:itemsTab|calcsTab|item|slot):([A-Za-z]+)\(", BRIDGE_LUA):
        assert any(name in g for g in guarded), (
            f"bridge.lua calls PoB method {name}() but the drift guard does not check it")


@STATIC
@pytest.mark.parametrize("rel,pattern,what,token", SHAPE,
                         ids=[f"{r[0]}:{r[3]}" for r in SHAPE])
def test_pinned_pob_api_shape(rel, pattern, what, token):
    texts = {n: (SRC / n).read_text(encoding="utf-8", errors="replace")
             for n in rel.split("|") if (SRC / n).is_file()}
    assert texts, (
        f"PoB API drift: {rel} is gone from the pinned checkout; bridge.lua "
        f"relies on {what}. {FIX_HINT}")
    assert row_matches(texts, rel, pattern), (
        f"PoB API drift: {rel} no longer has {what} (pattern {pattern!r}); "
        f"bridge.lua relies on it via {token!r}. {FIX_HINT}")


@STATIC
@pytest.mark.parametrize("pattern,what,token,with_runtime", LOCKDOWN,
                         ids=[r[1] for r in LOCKDOWN])
def test_pinned_pob_needs_nothing_the_lockdown_drops(pattern, what, token, with_runtime):
    files = _pob_code_files(with_runtime)
    assert files, "PoB code files missing from the pinned checkout"
    rx = re.compile(pattern)
    hits = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            code = line.split("--", 1)[0]  # a Lua comment never runs
            if rx.search(code):
                hits.append(f"{path.relative_to(SRC.parent).as_posix()}:{n}")
    assert not hits, (
        f"PoB now uses {what} ({hits[:5]}), which the bridge.lua lockdown takes "
        f"away after the start ({token!r}); check whether the headless calc path "
        f"needs it and keep or refuse it there. {FIX_HINT}")


def row_matches(texts, rel, pattern):
    """True when any file named in rel ("A.lua|B.lua") is in texts and
    matches pattern."""
    return any(re.search(pattern, texts[n], re.M)
               for n in rel.split("|") if n in texts)


# Synthetic launch sources (shape only, written for this test, not PoB code).
_UPVALUE_WRAPPER = """local mainObject
function SetMainObject(object)
  mainObject = object
end
function runCallback(name, ...)
  if mainObject[name] then
    return mainObject[name](mainObject, ...)
  end
end
dofile("Launch.lua")
"""
_GLOBAL_WRAPPER = """function runCallback(name, ...)
  if __mainObject__ and __mainObject__[name] then
    return __mainObject__[name](__mainObject__, ...)
  end
end
dofile("Launch.lua")
"""
_GLOBAL_LAUNCH = """local launch = {}
__mainObject__ = launch
"""
_NEITHER_WRAPPER = """local launcher
function runCallback(name, ...)
  return launcher[name](launcher, ...)
end
"""
LAUNCH_ROWS = [r for r in SHAPE if r[3] in ("mainObject", "__mainObject__",
                                             "runCallback", "getupvalue")]


@pytest.mark.parametrize("shape,texts", [
    ("upvalue", {"HeadlessWrapper.lua": _UPVALUE_WRAPPER, "Launch.lua": ""}),
    ("global", {"HeadlessWrapper.lua": _GLOBAL_WRAPPER, "Launch.lua": _GLOBAL_LAUNCH}),
])
def test_main_object_either_shape(shape, texts):
    """TC-BRIDGE-NEXT: the launch rows accept the local mainObject upvalue
    shape and the global __mainObject__ shape, refuse a source with
    neither, and pob_main() in bridge.lua reads both."""
    assert len(LAUNCH_ROWS) == 4
    for rel, pattern, what, _ in LAUNCH_ROWS:
        assert row_matches(texts, rel, pattern), f"{shape} shape fails the row for {what}"
    neither = {"HeadlessWrapper.lua": _NEITHER_WRAPPER, "Launch.lua": ""}
    assert not all(row_matches(neither, r[0], r[1]) for r in LAUNCH_ROWS)
    body = re.search(r"local function pob_main\(\)([\s\S]*?)\nend\n", BRIDGE_LUA)
    assert body, "bridge.lua lost pob_main()"
    body = body.group(1)
    glob = body.index('type(__mainObject__) == "table" then return __mainObject__')
    upv = body.index("getupvalue(runCallback")
    assert glob < upv, "the global __mainObject__ is read before the upvalue scan"
    assert 'name == "mainObject"' in body, "the upvalue path stays"


@STATIC
def test_pinned_checkout_is_the_pin():
    pins = bridge._load_pins()
    assert SRC.parent.name == pins["pob2"]["top_dir"], (
        f"PoB checkout {SRC.parent.name} is not the pin {pins['pob2']['top_dir']}")


@LIVE_CALC
@LIVE_REF
@pytest.mark.slow
def test_live_launch_object_and_output_keys(warm_bridge):
    ref, xml = reference()
    b = warm_bridge  # TEST-FULLSTACK-CALC-WARM: the session's warm bridge
    try:
        b.load_build(xml)
    except bridge.BridgeError as exc:
        pytest.fail(f"PoB API drift: the bridge could not drive the pinned "
                    f"checkout ({exc}); the launch object or BUILD mode moved. "
                    f"{FIX_HINT}")
    out = b.outputs()
    missing = [k for k in ("FullDPS", "TotalEHP", "Life", "EnergyShield") if k not in out]
    assert not missing, (
        f"PoB output key drift: {missing} missing from mainOutput; calcwire.DPS_KEYS "
        f"/ EHP_KEYS map PoB names to dps / ehp (decision 0024 R2). {FIX_HINT}")
    gone = sorted(set(ref["outputs"]) - set(out))
    assert not gone, f"PoB output key drift: reference keys {gone} gone. {FIX_HINT}"
    mapped = calcwire.map_outputs(out)
    assert mapped["dps"] == pytest.approx(out["FullDPS"]) and mapped["ehp"] == pytest.approx(
        out["TotalEHP"]), "calcwire no longer maps FullDPS / TotalEHP to dps / ehp"
    # LOOP-DRIFT-REF (decision 0028 amendment 2026-11-18): the numbers are
    # compared only against a reference recorded for the tag under test; a
    # reference of another tag needs the session's dated acceptance there
    # (test_tc_bridge.py test_live_outputs_match_pob_gui_within_0_1_percent
    # prints the per-key deltas)
    tag = tc_live_util.tested_tag()
    if ref["pob"] != tag:
        assert tc_live_util.accepted_for(ref, tag) is not None, (
            f"no GUI reference recorded for {tag} (newest is {ref['pob']}) and no "
            f"dated acceptance of its deltas: "
            + "; ".join(tc_live_util.delta_lines(tc_live_util.reference_deltas(
                {k: ref["outputs"][k] for k in ("FullDPS", "TotalEHP")}, out))))
        return
    assert mapped["dps"] == pytest.approx(ref["outputs"]["FullDPS"], rel=1e-3)
    assert mapped["ehp"] == pytest.approx(ref["outputs"]["TotalEHP"], rel=1e-3)


@LIVE_CALC
@LIVE_REF
@pytest.mark.slow
def test_live_calc_why_reads_pobs_breakdown(warm_bridge):
    """TC-CALC-WHY (decision 0104): the pinned PoB still fills its breakdown
    table on the calcs-tab pass, with lines carrying its own labels: the
    reference build's EHP has labelled Life lines."""
    _, xml = reference()
    b = warm_bridge
    b.load_build(xml)
    got = b.request("calc_why", stat="ehp")
    assert got.get("found") is True, (
        f"PoB breakdown drift: calcsTab.calcsEnv.player.breakdown is gone. {FIX_HINT}")
    out = calcwire.why_reply(got)
    rows = [r for g in calcwire.WHY_GROUPS for r in out["groups"][g]]
    assert rows, (f"PoB breakdown drift: no (base) / (increased/reduced) / (more/less) "
                  f"line for EHP on the reference build. {FIX_HINT}")
    assert any(r["part"] == "Life" for r in out["groups"]["base"])
    assert calcwire.why_reply(b.request("calc_why", stat="dps"))["found"] is True
    with pytest.raises(bridge.BridgeError):
        b.request("calc_why", stat="life")


# MATH-TRADESTAT-POB (decision 0037 amendment): the trade stat id fallback
# reads src/Data/TradeSiteStats.lua as data. Its presence, line shape and
# sha256 pin (config/tc_pins.json "pob2_files") are guarded here so a pin
# move cannot silently drop or change the fallback.
TRADE_HINT = ("Re-read src/Data/TradeSiteStats.lua in the new checkout, check the "
              "id / text / type line shape still matches server/al/tradestats.py "
              "parse_pob_trade_stats, and update pob2_files in config/tc_pins.json.")


@STATIC
def test_pinned_trade_site_stats_shape_and_hash():
    from server.al import tradestats
    import hashlib
    pins = bridge._load_pins()
    path = SRC.parent / tradestats.POB_REL
    assert path.is_file(), f"PoB data drift: {tradestats.POB_REL} is gone. {TRADE_HINT}"
    raw = path.read_bytes()
    want = pins["pob2_files"][tradestats.POB_REL]["sha256"]
    assert hashlib.sha256(raw).hexdigest() == want, (
        f"PoB data drift: {tradestats.POB_REL} sha256 differs from the pin. {TRADE_HINT}")
    assert len(raw) <= tradestats.POB_MAX_BYTES
    text = raw.decode("utf-8")
    assert "trade2/data/stats" in text[:2000] and "Grinding Gear Games" in text[:2000]
    idx = tradestats.parse_pob_trade_stats(text)
    assert len(idx) > 1000, f"PoB data drift: only {len(idx)} explicit rows parsed. {TRADE_HINT}"
    assert tradestats.load_pob_index(path, pins) == idx


# ITEM-INFO-POB-TEXT (decision 0083 point 3): the item info popover's
# where-found rows read WorldAreas.lua and the Uniques slot files' Source
# lines as data. Every such file is pinned in pob2_files, the pins match,
# and the parse still finds the rows, so a pin move cannot silently drop
# or change them.
WHERE_HINT = ("Re-read src/Data/WorldAreas.lua and src/Data/Uniques/*.lua in the new "
              "checkout, check the Source line and worldAreas block shapes still match "
              "server/al/theorycraft/pobtext.py, and update pob2_files in "
              "config/tc_pins.json.")


@STATIC
def test_pinned_where_found_files_shape_and_hash():
    import hashlib
    from server.al.theorycraft import pobtext
    pins = bridge._load_pins()
    pinned = dict(pobtext.pinned_files(pins))
    assert pobtext.WORLD_AREAS in pinned, f"WorldAreas.lua has no pin. {WHERE_HINT}"
    with_source = sorted(
        f"{pobtext.UNIQUES_DIR}{p.name}" for p in (SRC / "Data" / "Uniques").glob("*.lua")
        if any(line.startswith("Source:") for line in
               p.read_text(encoding="utf-8", errors="replace").splitlines()))
    missing = [rel for rel in with_source if rel not in pinned]
    assert not missing, f"PoB data drift: Source lines in unpinned {missing}. {WHERE_HINT}"
    for rel, want in pinned.items():
        path = SRC.parent.joinpath(*rel.split("/"))
        assert path.is_file(), f"PoB data drift: {rel} is gone. {WHERE_HINT}"
        raw = path.read_bytes()
        assert len(raw) <= pobtext.MAX_BYTES
        assert hashlib.sha256(raw).hexdigest() == want, (
            f"PoB data drift: {rel} sha256 differs from the pin. {WHERE_HINT}")
    idx = pobtext.load(SRC.parent, pins)
    assert sorted(idx["files"]) == sorted(pinned)
    uniques = idx["uniques"]
    assert len(uniques) >= 40, f"PoB data drift: only {len(uniques)} uniques. {WHERE_HINT}"
    assert any(e.get("no_longer_obtainable") for e in uniques.values())
    zones = {r["zone"] for e in uniques.values() for r in e["drops"] if "zone" in r}
    known = [z for z in zones if pobtext.key(z) in idx["areas"]]
    assert len(idx["areas"]) > 200 and len(known) >= 3, (
        f"PoB data drift: WorldAreas names {len(known)} Source zones. {WHERE_HINT}")


# DATA-AUGMENT-POB-TEXT (decision 0091): augment effects, values and slot
# rules read src/Data/ModRunes.lua as data. Its pob2_files entry is checked
# against the pin's commit always, and against the checkout when present.
AUGMENT_HINT = ("Re-read src/Data/ModRunes.lua in the new checkout, check its augment "
                "and slot block shapes still match server/al/theorycraft/pobtext.py "
                "parse_augments, and update pob2_files in config/tc_pins.json.")


def augment_pin_problem(pins):
    """None when pins carry a well-formed ModRunes.lua pob2_files entry on
    the pinned commit, else what is wrong."""
    import re
    from server.al.theorycraft import pobtext
    row = ((pins or {}).get("pob2_files") or {}).get(pobtext.AUGMENTS)
    if not isinstance(row, dict):
        return f"{pobtext.AUGMENTS} has no pob2_files entry"
    if not re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256"))):
        return f"{pobtext.AUGMENTS} sha256 is not a sha256"
    size = row.get("size")
    if not isinstance(size, int) or not 0 < size <= pobtext.AUGMENTS_MAX_BYTES:
        return f"{pobtext.AUGMENTS} size {size!r} is outside the cap"
    if row.get("commit") != ((pins.get("pob2") or {}).get("commit")):
        return f"{pobtext.AUGMENTS} entry is not on the pinned commit"
    return None


def test_tracked_pins_carry_the_augment_entry():
    problem = augment_pin_problem(bridge._load_pins())
    assert problem is None, f"PoB data drift: {problem}. {AUGMENT_HINT}"


def test_augment_pin_problem_names_each_failure():
    import copy
    from server.al.theorycraft import pobtext
    good = bridge._load_pins()
    assert augment_pin_problem(good) is None
    cases = [
        (lambda p: p["pob2_files"].pop(pobtext.AUGMENTS), "no pob2_files entry"),
        (lambda p: p["pob2_files"][pobtext.AUGMENTS].update(sha256="x"), "not a sha256"),
        (lambda p: p["pob2_files"][pobtext.AUGMENTS].update(size=2 * 1024 * 1024),
         "outside the cap"),
        (lambda p: p["pob2_files"][pobtext.AUGMENTS].update(commit="0" * 40),
         "not on the pinned commit"),
    ]
    for change, words in cases:
        pins = copy.deepcopy(good)
        change(pins)
        assert words in augment_pin_problem(pins)
    assert "no pob2_files entry" in augment_pin_problem({})


@STATIC
def test_pinned_mod_runes_shape_and_hash():
    import hashlib
    from server.al.theorycraft import pobtext
    pins = bridge._load_pins()
    path = SRC.parent.joinpath(*pobtext.AUGMENTS.split("/"))
    assert path.is_file(), f"PoB data drift: {pobtext.AUGMENTS} is gone. {AUGMENT_HINT}"
    raw = path.read_bytes()
    row = pins["pob2_files"][pobtext.AUGMENTS]
    assert len(raw) == row["size"] and len(raw) <= pobtext.AUGMENTS_MAX_BYTES
    assert hashlib.sha256(raw).hexdigest() == row["sha256"], (
        f"PoB data drift: {pobtext.AUGMENTS} sha256 differs from the pin. {AUGMENT_HINT}")
    idx = pobtext.load_augments(SRC.parent, pins)
    want = AUGMENTS_BY_COMMIT.get(pins["pob2"]["commit"])
    assert want is not None, (
        f"PoB data drift: no augment count recorded for this commit; read "
        f"{pobtext.AUGMENTS} and add it to AUGMENTS_BY_COMMIT. {AUGMENT_HINT}")
    assert len(idx) == want, f"PoB data drift: {len(idx)} augments parsed. {AUGMENT_HINT}"
    problem = slot_keys_problem(idx, AUGMENT_SLOT_KEYS_BY_COMMIT.get(pins["pob2"]["commit"]))
    assert problem is None, f"PoB data drift: {problem}. {AUGMENT_HINT}"


# TC-SHIELD-TYPES-1-0: the count alone stayed green when v0.26.0 split the
# "shield" slot key into four, so the key set is pinned too; a pin move records
# its own set and checks augment.CLASS_KEYS against it. POB-V0-27-0: v0.27.0's
# ModRunes.lua was read from its raw text (every two-tab block header, not the
# parser): the same 27 slot keys, only statOrder numbers differ from v0.26.0
_SLOT_KEYS_V0_26_0 = frozenset((
    "armour", "body armour", "boots", "bow", "buckler", "caster",
    "crest shield", "crossbow", "dagger", "focus", "gloves", "helmet",
    "one hand mace", "one hand sword", "quarterstaff", "sceptre", "spear",
    "staff", "sword", "talisman", "targe", "tower shield", "trap",
    "two hand mace", "two hand sword", "wand", "weapon"))
AUGMENT_SLOT_KEYS_BY_COMMIT = {
    "3d6df1a6600976d50131baa5698e606f31e51db5": _SLOT_KEYS_V0_26_0,
    "fe64d19f40608af7595d4a737441c7651aa33e2f": _SLOT_KEYS_V0_26_0,
}


def slot_keys_problem(idx, want):
    """None when the parsed augments use exactly the `want` slot keys, else
    what was lost or added."""
    if want is None:
        return "no augment slot key set recorded for this commit"
    have = {k for entry in idx.values() for k in entry["slots"]}
    if have == want:
        return None
    return f"augment slot keys lost {sorted(want - have)}, added {sorted(have - want)}"


def test_slot_keys_problem_names_lost_and_added_keys():
    idx = {"a": {"slots": {"weapon": {}, "targe": {}}}, "b": {"slots": {"armour": {}}}}
    want = frozenset(("weapon", "targe", "armour"))
    assert slot_keys_problem(idx, want) is None
    assert "lost ['shield'], added []" in slot_keys_problem(idx, want | {"shield"})
    assert "lost [], added ['targe']" in slot_keys_problem(idx, want - {"targe"})
    assert "no augment slot key set" in slot_keys_problem(idx, None)


def test_new_shield_and_trap_keys_are_pinned_and_mapped():
    from server.al.theorycraft import augment
    keys = AUGMENT_SLOT_KEYS_BY_COMMIT[bridge._load_pins()["pob2"]["commit"]]
    for name in ("tower shields", "targes", "crest shields", "bucklers", "traps"):
        assert augment.CLASS_KEYS[name][1] in keys, name


# augments in ModRunes.lua per pinned PoB commit (v0.23.1, v0.25.0, v0.26.0,
# v0.27.0); a pin move adds its own count after reading the file
AUGMENTS_BY_COMMIT = {
    "7d6f530cbdab20389ff8bc6ba97a37ac27f74e41": 287,
    "9a094f80853e72e5ca4a71530363dd5ea478dcb0": 305,
    "3d6df1a6600976d50131baa5698e606f31e51db5": 318,
    "fe64d19f40608af7595d4a737441c7651aa33e2f": 318,
}


# TC-ROT-GATES (decision 0100 item 4): the rotation read ticks only the
# enemy exposure options PoB flag-gates, read from src/Modules/ConfigOptions.lua
# as data. Its pob2_files entry is checked against the pin's commit always,
# and the gated set against the checkout when present.
GATES_HINT = ("Re-read src/Modules/ConfigOptions.lua in the new checkout, check the "
              "conditionEnemy<Element>Exposure option lines still carry ifFlag = "
              "\"Condition:CanApply<Element>Exposure\" in the shape "
              "server/al/theorycraft/pobconfig.py parse_exposure_gates reads, and "
              "update pob2_files in config/tc_pins.json (decision 0100 reverses if "
              "PoB's CanApply gating changes).")


def gates_pin_problem(pins):
    """None when pins carry a well-formed ConfigOptions.lua pob2_files entry
    on the pinned commit, else what is wrong."""
    from server.al.theorycraft import pobconfig
    row = ((pins or {}).get("pob2_files") or {}).get(pobconfig.REL)
    if not isinstance(row, dict):
        return f"{pobconfig.REL} has no pob2_files entry"
    if not re.fullmatch(r"[0-9a-f]{64}", str(row.get("sha256"))):
        return f"{pobconfig.REL} sha256 is not a sha256"
    size = row.get("size")
    if not isinstance(size, int) or not 0 < size <= pobconfig.MAX_BYTES:
        return f"{pobconfig.REL} size {size!r} is outside the cap"
    if row.get("commit") != ((pins.get("pob2") or {}).get("commit")):
        return f"{pobconfig.REL} entry is not on the pinned commit"
    return None


def test_tracked_pins_carry_the_config_options_entry():
    problem = gates_pin_problem(bridge._load_pins())
    assert problem is None, f"PoB data drift: {problem}. {GATES_HINT}"


def test_gates_pin_problem_names_each_failure():
    import copy
    from server.al.theorycraft import pobconfig
    good = bridge._load_pins()
    assert gates_pin_problem(good) is None
    cases = [
        (lambda p: p["pob2_files"].pop(pobconfig.REL), "no pob2_files entry"),
        (lambda p: p["pob2_files"][pobconfig.REL].update(sha256="x"), "not a sha256"),
        (lambda p: p["pob2_files"][pobconfig.REL].update(size=2 * 1024 * 1024),
         "outside the cap"),
        (lambda p: p["pob2_files"][pobconfig.REL].update(commit="0" * 40),
         "not on the pinned commit"),
    ]
    for change, words in cases:
        pins = copy.deepcopy(good)
        change(pins)
        assert words in gates_pin_problem(pins)
    assert "no pob2_files entry" in gates_pin_problem({})


@STATIC
def test_pinned_config_options_gates_shape_and_hash():
    import hashlib
    from server.al.theorycraft import pobconfig
    pins = bridge._load_pins()
    path = SRC.parent.joinpath(*pobconfig.REL.split("/"))
    assert path.is_file(), f"PoB data drift: {pobconfig.REL} is gone. {GATES_HINT}"
    raw = path.read_bytes()
    row = pins["pob2_files"][pobconfig.REL]
    assert len(raw) == row["size"] and len(raw) <= pobconfig.MAX_BYTES
    assert hashlib.sha256(raw).hexdigest() == row["sha256"], (
        f"PoB data drift: {pobconfig.REL} sha256 differs from the pin. {GATES_HINT}")
    gates = pobconfig.load_exposure_gates(SRC.parent, pins)
    assert [g["element"] for g in gates.values()] == ["Fire", "Cold", "Lightning"], (
        f"PoB data drift: gated exposure options {sorted(gates)}. {GATES_HINT}")
    # every exposure option PoB writes is gated: none is left out silently
    text = raw.decode("utf-8")
    written = re.findall(r'^\t\{ var = "(conditionEnemy[A-Za-z]+Exposure)"', text, re.M)
    assert sorted(written) == sorted(gates), (
        f"PoB data drift: exposure options {written} vs gated {sorted(gates)}. {GATES_HINT}")


# GEM-LEVEL-POB (decision 0095 amendment 2026-12-23): gem character levels come
# from three active skill files; their entries are checked against the pin's
# commit always, the hashes and the one curve against the checkout when present.
LEVELS_HINT = ("Re-read src/Data/Skills/act_dex.lua, act_int.lua and act_str.lua in the new "
               "checkout, check pobtext.parse_level_curve still finds one non-zero "
               "levelRequirement curve, and update pob2_files in config/tc_pins.json.")


def test_the_three_skill_level_files_are_pinned_to_the_commit():
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    for rel in pobtext.SKILL_LEVELS:
        row = pins["pob2_files"].get(rel)
        assert row and row["commit"] == pins["pob2"]["commit"], f"{rel}: {LEVELS_HINT}"
        assert re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) and row["size"] > 0, rel


@STATIC
def test_the_pinned_skill_files_hold_one_level_curve():
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    root = pobtext.checkout_root(pins)
    for rel in pobtext.SKILL_LEVELS:
        assert pobtext._read_pinned(root, rel, pins["pob2_files"][rel]["sha256"]) is not None, \
            f"{rel}: {LEVELS_HINT}"
    curve = pobtext.load_level_curve(root, pins)
    assert curve, LEVELS_HINT
    assert min(curve) == 2 and set(range(2, pobtext.CURVE_MIN + 1)) <= set(curve), curve
