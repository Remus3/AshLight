"""TC-ROT-READ (decision 0100 items 1 to 4): the rotation read loads
composed copies through load_build / outputs / main_skill, keeps raw PoB
keys only, stops at 16 loads or 8 s, is cancelled by a press and never
caches a partial read as final.

Synthetic PoB2 build XML and a fake calc only (every skill and number is
invented); no bridge, no luajit, no network.
"""

import threading
import xml.etree.ElementTree as ET

import pytest

from server.al.theorycraft import calcwire, rotread, rotxml

GROUPS = [
    ("Strike", "MeleeStrikePlayer", True),
    ("Exposure Skill", "ExposurePlayer", True),
    ("Support Only", "SupportThingPlayer", True),
    ("Old Skill", "OldPlayer", False),
    ("Bolt", "BoltPlayer", True),
]

# packs TotalDPS per group, the setup skill's Duration and extra keys
PACKS_DPS = {1: 1000.0, 2: 0.0, 5: 800.0}


def build_xml(groups=GROUPS, main=1):
    skills = []
    for name, sid, enabled in groups:
        skills.append('\t\t\t<Skill enabled="%s" mainActiveSkill="1">\n'
                      '\t\t\t\t<Gem nameSpec="%s" skillId="%s" level="20" quality="0" '
                      'enabled="true"/>\n\t\t\t</Skill>\n'
                      % ("true" if enabled else "false", name, sid))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<PathOfBuilding2>\n'
            '\t<Build level="70" className="Witch" ascendClassName="None" '
            'mainSocketGroup="%d" viewMode="CALCS">\n\t</Build>\n'
            '\t<Skills activeSkillSet="1">\n\t\t<SkillSet id="1" title="Now">\n'
            '%s\t\t</SkillSet>\n\t</Skills>\n'
            '\t<Config activeConfigSet="1">\n\t\t<ConfigSet id="1" title="Default">\n'
            '\t\t\t<Input name="enemyIsBoss" string="Pinnacle"/>\n'
            '\t\t</ConfigSet>\n\t</Config>\n'
            '</PathOfBuilding2>\n' % (main, "".join(skills)))


class FakeCalc:
    """load_read over the copy's own XML: main group, disabled groups and
    Input lines decide the invented outputs."""

    def __init__(self, groups=GROUPS, fail_at=None, on_load=None):
        self.groups = groups
        self.copies = []
        self.keys = []
        self.fail_at = fail_at
        self.on_load = on_load

    def load_read(self, xml, keys):
        self.copies.append(xml)
        self.keys.append(list(keys))
        if self.fail_at is not None and len(self.copies) >= self.fail_at:
            raise calcwire.OutputError("boom")
        if self.on_load is not None:
            self.on_load(len(self.copies))
        root = ET.fromstring(xml)
        main = int(root.find("Build").get("mainSocketGroup"))
        sk = root.find("Skills").find("SkillSet").findall("Skill")
        enabled = {i for i, s in enumerate(sk, 1) if s.get("enabled") == "true"}
        inputs = {}
        for i in root.find("Config").find("ConfigSet").findall("Input"):
            inputs[i.get("name")] = i.get("string") or i.get("number") or i.get("boolean")
        boss = inputs.get("enemyIsBoss")
        dps = PACKS_DPS.get(main, 100.0 * main)
        if boss != "None":
            dps *= 1.5 if boss == "Boss" else 2.0
        if main == 1 and 2 in enabled and inputs.get("conditionEnemyFireExposure") == "true":
            dps *= 1.2
        out = {"TotalDPS": dps, "ManaCost": 10.0, "Life": 5000.0, "FullDPS": dps * 3,
               "SomeFlag": True}
        if main == 2:
            out["Duration"] = 4.0
        if main == 5:
            out["ProjectileCount"] = 3.0
        name = self.groups[main - 1][0]
        return out, {"found": True, "disabled": False, "name": name}


def test_read_loads_copies_and_keeps_raw_keys_only():
    calc = FakeCalc()
    doc = rotread.read(calc.load_read, build_xml(), {"boss": "Boss"}, gated=("Fire",))
    assert doc["state"] == rotread.FINAL
    # groups 1, 2, 5 can be main (3 is support only, 4 disabled)
    assert [r["group"] for r in doc["skills"]] == [1, 2, 5]
    assert [r["name"] for r in doc["skills"]] == ["Strike", "Exposure Skill", "Bolt"]
    # 3 packs + 2 boss (damage groups only, TC-ROT-LIVE) + 1 setup ablation
    assert doc["loads"] == 6 == len(calc.copies)
    for row in doc["skills"]:
        for part in (row["packs"], row["boss"] or {}):
            assert set(part) <= set(rotread.RAW_KEYS)
            assert "FullDPS" not in part and "Life" not in part
    assert all(k == list(rotread.RAW_KEYS) for k in calc.keys)
    strike = doc["skills"][0]
    assert strike["packs"]["TotalDPS"] == pytest.approx(1200.0)
    assert strike["boss"]["TotalDPS"] == pytest.approx(1800.0)
    assert doc["setup"] == [{"group": 2, "name": "Exposure Skill", "top": 1,
                             "with": pytest.approx(1200.0), "without": pytest.approx(1000.0)}]
    assert doc["exposure"] == ["Fire"]


def test_boss_load_only_for_damage_groups():
    """TC-ROT-LIVE (decision 0100 amendment 2026-11-29): the boss order is by
    PoB TotalDPS, so a group whose packs TotalDPS is 0 or missing gets no
    boss load (its boss stays None); the reference build's 10 groups then
    fit the 16-load cap."""
    calc = FakeCalc()
    doc = rotread.read(calc.load_read, build_xml(), {"boss": "Boss"}, gated=("Fire",))
    by = {r["group"]: r for r in doc["skills"]}
    assert by[2]["packs"]["TotalDPS"] == 0.0 and by[2]["boss"] is None
    assert by[1]["boss"]["TotalDPS"] > 0 and by[5]["boss"]["TotalDPS"] > 0
    boss_copies = [c for c in calc.copies if 'string="Boss"' in c]
    assert len(boss_copies) == 2


def test_copies_change_only_the_composed_parts():
    calc = FakeCalc()
    xml = build_xml()
    rotread.read(calc.load_read, xml, {"boss": None, "resists": {"Cold": 25}},
                 gated=("Fire", "Shock"))
    assert len(calc.copies) == 4  # 3 packs + 1 setup, no boss line
    for copy in calc.copies:
        # each copy is exactly what rotxml composes from the build
        root = ET.fromstring(copy)
        main = int(root.find("Build").get("mainSocketGroup"))
        sk = root.find("Skills").find("SkillSet").findall("Skill")
        off = [i for i, s in enumerate(sk, 1) if s.get("enabled") == "false" and i != 4]
        want = rotxml.compose(xml, main=main, disable=off[0] if off else None,
                              inputs={"enemyIsBoss": "None", "enemyColdResist": 25,
                                      "conditionEnemyFireExposure": True})
        assert copy == want
    assert "Shock" not in "".join(calc.copies)


def test_no_derived_figure_is_stored():
    doc = rotread.read(FakeCalc().load_read, build_xml(), {"boss": "Boss"}, gated=("Fire",))
    for row in doc["setup"]:
        assert set(row) == {"group", "name", "top", "with", "without"}
    for row in doc["skills"]:
        assert set(row) == {"group", "name", "packs", "boss"}


def test_load_cap_gives_partial():
    many = [("S%d" % i, "S%dPlayer" % i, True) for i in range(1, 12)]
    calc = FakeCalc(groups=many)
    doc = rotread.read(calc.load_read, build_xml(many), {"boss": "Boss"})
    assert doc["state"] == rotread.PARTIAL and doc["why"] == rotread.WHY_LOADS
    assert doc["loads"] == rotread.MAX_LOADS == 16 == len(calc.copies)


def test_time_cap_gives_partial():
    now = [0.0]
    calc = FakeCalc(on_load=lambda n: now.__setitem__(0, now[0] + 3.0))
    doc = rotread.read(calc.load_read, build_xml(), {"boss": "Boss"},
                       clock=lambda: now[0])
    assert rotread.TIME_S == 8.0
    assert doc["state"] == rotread.PARTIAL and doc["why"] == rotread.WHY_TIME
    assert doc["loads"] == 3


def test_failed_load_is_failed():
    doc = rotread.read(FakeCalc(fail_at=2).load_read, build_xml(), {"boss": None})
    assert doc["state"] == rotread.FAILED and doc["why"] == "calc"


def test_bad_situation_and_build():
    assert rotread.read(FakeCalc().load_read, build_xml(), {"boss": "Huge"})["state"] == "failed"
    assert rotread.read(FakeCalc().load_read, build_xml(),
                        {"resists": {"Fire": 999}})["state"] == "failed"
    assert rotread.read(FakeCalc().load_read, "<nope/>", {})["state"] == "failed"
    assert rotread.situation_key({"boss": "Pinnacle", "resists": {"Fire": 30}}) == \
        ("Pinnacle", (("Fire", 30),))


def test_disabled_main_skill_is_left_out():
    class Off(FakeCalc):
        def load_read(self, xml, keys):
            out, state = super().load_read(xml, keys)
            if 'mainSocketGroup="5"' in xml:
                state = {"found": True, "disabled": True, "reason": "x"}
            return out, state

    doc = rotread.read(Off().load_read, build_xml(), {"boss": None})
    assert [r["group"] for r in doc["skills"]] == [1, 2]


# --- the worker --------------------------------------------------------------


def test_reader_off_without_calc():
    r = rotread.Reader(lambda: None)
    assert r.want(build_xml(), {})["state"] == rotread.OFF


def test_reader_caches_final_per_key():
    calc = FakeCalc()
    r = rotread.Reader(lambda: calc, gates=lambda: ["Fire"], pin=lambda: "abc")
    got = r.want(build_xml(), {"boss": "Boss"}, wait=True)
    assert got["state"] == rotread.FINAL and got["result"]["loads"] == 6
    again = r.want(build_xml(), {"boss": "Boss"}, wait=True)
    assert again["result"] is got["result"] and len(calc.copies) == 6
    assert got["key"][1:] == (("Boss", ()), "abc")
    # a situation change is a new read
    r.want(build_xml(), {"boss": None}, wait=True)
    assert len(calc.copies) == 6 + 4


def test_reader_runs_on_a_daemon_worker():
    calc = FakeCalc()
    r = rotread.Reader(lambda: calc)
    first = r.want(build_xml(), {"boss": None})
    assert first["state"] in (rotread.PENDING, rotread.FINAL)
    assert r._thread.daemon and r._thread.name == "al-rotation-read"
    r.join(5)
    assert r.result(first["key"])["state"] == rotread.FINAL


def test_press_cancels_before_the_next_call_and_partial_is_not_cached():
    gate, go = threading.Event(), threading.Event()
    reader = []

    def on_load(n):
        if n == 1:
            gate.set()
            go.wait(5)

    calc = FakeCalc(on_load=on_load)
    r = rotread.Reader(lambda: calc)
    reader.append(r)
    key = r.want(build_xml(), {"boss": "Boss"})["key"]
    assert gate.wait(5)
    assert r.cancel() is True
    go.set()
    r.join(5)
    assert len(calc.copies) == 1  # stopped before its next call
    got = r.result(key)
    assert got["state"] == rotread.PARTIAL and got["result"]["why"] == rotread.WHY_CANCEL
    assert key not in r._cache
    # the next want after the press reads again and caches the final read
    calc.on_load = None
    done = r.want(build_xml(), {"boss": "Boss"}, wait=True)
    assert done["state"] == rotread.FINAL and key in r._cache


def test_failed_and_capped_reads_are_not_retried_or_cached():
    calc = FakeCalc(fail_at=1)
    r = rotread.Reader(lambda: calc)
    got = r.want(build_xml(), {}, wait=True)
    assert got["state"] == rotread.FAILED and not r._cache
    again = r.want(build_xml(), {}, wait=True)
    assert again["state"] == rotread.FAILED and len(calc.copies) == 1


def test_new_key_cancels_the_run_in_flight():
    gate, go = threading.Event(), threading.Event()

    def on_load(n):
        if n == 1:
            gate.set()
            go.wait(5)

    calc = FakeCalc(on_load=on_load)
    r = rotread.Reader(lambda: calc)
    old = r.want(build_xml(), {"boss": "Boss"})["key"]
    assert gate.wait(5)
    r.want(build_xml(), {"boss": None})  # situation change while running
    go.set()
    r.join(5)
    assert r.result(old)["result"]["why"] == rotread.WHY_CANCEL
    assert old not in r._cache


def test_calcwire_load_read_marks_the_build_dirty():
    class Bridge:
        def __init__(self):
            self.loaded = []

        def load_build(self, xml):
            self.loaded.append(xml)

        def outputs(self, keys=None):
            return {"TotalDPS": 1.0, "TotalEHP": 2.0}

        def main_skill(self):
            return {"found": True, "name": "Strike"}

    b = Bridge()
    calc = calcwire.make_calc(lambda: b)

    class B:
        raw_xml = "<a/>"

    calc(B(), {})
    out, state = calc.load_read("<copy/>", ["TotalDPS"])
    assert out == {"TotalDPS": 1.0, "TotalEHP": 2.0} and state["name"] == "Strike"
    calc(B(), {})
    assert b.loaded == ["<a/>", "<copy/>", "<a/>"]  # the build is reloaded


def test_provider_tracks_load_read():
    calc = calcwire.Provider(lambda: True, available=lambda: True,
                             get_bridge=lambda: None)()
    assert callable(calc.load_read)
