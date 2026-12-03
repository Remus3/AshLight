"""TC-ROT-XML (decision 0100 item 1): composed rotation copies of the
build XML change only mainSocketGroup, one group's enabled flag and the
active config set's Input lines; everything else is kept byte for byte and
checked by a fresh parse.

Synthetic PoB2 build XML only (element and attribute names as PoB saves
them; every skill, item and value is invented). The pinned PoB checkout is
read as text only, never run (static checks skip when the optional calc
component is absent).
"""

import re

import pytest

from server.al.theorycraft import bridge, model, rotxml


def build_xml(config=None, sets=True, main=1):
    groups = [
        ('label="Main"', ["Strike A", "Support B"]),
        ('label="Setup" slot="Gloves"', ["Exposure Skill"]),
        ("", ["Aura C"]),
    ]
    skills = []
    for attrs, gems in groups:
        attrs = (" " + attrs) if attrs else ""
        body = "".join('\t\t\t\t<Gem nameSpec="%s" skillId="X%d" level="20" quality="0" '
                       'enabled="true"/>\n' % (g, i) for i, g in enumerate(gems))
        skills.append('\t\t\t<Skill enabled="true"%s mainActiveSkill="1">\n%s\t\t\t</Skill>\n'
                      % (attrs, body))
    if sets:
        skill_block = ('\t<Skills activeSkillSet="2">\n'
                       '\t\t<SkillSet id="1" title="Old">\n'
                       '\t\t\t<Skill enabled="true" label="Old"/>\n'
                       '\t\t</SkillSet>\n'
                       '\t\t<SkillSet id="2" title="Now">\n'
                       + "".join(skills)
                       + '\t\t</SkillSet>\n\t</Skills>\n')
    else:
        skill_block = ('\t<Skills>\n'
                       + "".join(s.replace("\t\t\t", "\t\t", 1) for s in skills)
                       + '\t</Skills>\n')
    if config is None:
        config = ('\t<Config activeConfigSet="1">\n'
                  '\t\t<ConfigSet id="1" title="Default">\n'
                  '\t\t\t<Input name="enemyIsBoss" string="Pinnacle"/>\n'
                  '\t\t\t<Input name="usePowerCharges" boolean="true"/>\n'
                  '\t\t\t<Placeholder name="enemyLevel" number="80"/>\n'
                  '\t\t</ConfigSet>\n'
                  '\t\t<ConfigSet id="2" title="Other">\n'
                  '\t\t\t<Input name="enemyFireResist" number="10"/>\n'
                  '\t\t</ConfigSet>\n'
                  '\t</Config>\n')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<PathOfBuilding2>\n'
            '\t<Build level="70" className="Witch" ascendClassName="None" '
            'mainSocketGroup="%d" viewMode="CALCS">\n'
            '\t\t<PlayerStat stat="TotalDPS" value="1234.5"/>\n'
            '\t</Build>\n'
            '\t<Tree activeSpec="1">\n'
            '\t\t<Spec title="Main" treeVersion="0_3" nodes="1,2,3"/>\n'
            '\t</Tree>\n'
            '\t<Items activeItemSet="1">\n'
            '\t\t<Item id="1">Rarity: RARE\nSkill &lt;Skill enabled="true"&gt; Band\nRuby Ring\n'
            '</Item>\n'
            '\t\t<ItemSet id="1"><Slot name="Ring 1" itemId="1"/></ItemSet>\n'
            '\t</Items>\n'
            '%s%s'
            '\t<Notes>My notes &amp; more</Notes>\n'
            '</PathOfBuilding2>\n' % (main, skill_block, config))


def changed(a, b):
    """The one differing middle of two strings (common head and tail cut)."""
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    j = 0
    while j < min(len(a), len(b)) - i and a[-1 - j] == b[-1 - j]:
        j += 1
    return a[i:len(a) - j], b[i:len(b) - j]


def config_holder(xml):
    root = model._root(xml)
    cfg = root.find("Config")
    holder = model._active_set(cfg, "ConfigSet", "activeConfigSet")
    return {i.get("name"): dict(i.attrib) for i in holder.findall("Input")}


# -- main group


def test_main_group_changes_only_the_build_attribute():
    xml = build_xml()
    out = rotxml.compose(xml, main=3)
    assert out is not None
    old, new = changed(xml, out)
    assert (old, new) == ("1", "3")
    assert model.parse(out).main_skill_index == 3


def test_main_group_added_when_missing():
    xml = build_xml().replace(' mainSocketGroup="1"', "")
    out = rotxml.compose(xml, main=2)
    assert model.parse(out).main_skill_index == 2
    assert out.replace(' mainSocketGroup="2"', "", 1) == xml


@pytest.mark.parametrize("bad", [0, 4, -1, True, "2", 1.0])
def test_main_group_out_of_range_is_none(bad):
    assert rotxml.compose(build_xml(), main=bad) is None


# -- one group disabled


def test_disable_flips_one_group_of_the_active_set_only():
    xml = build_xml()
    out = rotxml.compose(xml, disable=2)
    old, new = changed(xml, out)
    assert (old, new) == ("tru", "fals")
    groups = model.parse(out).skills
    assert [g.enabled for g in groups] == [True, False, True]
    # the inactive set's group and the item text keep their words
    assert '<Skill enabled="true" label="Old"/>' in out
    assert 'Skill &lt;Skill enabled="true"&gt; Band' in out


def test_disable_in_flat_skills_layout():
    xml = build_xml(sets=False)
    out = rotxml.compose(xml, disable=3)
    assert [g.enabled for g in model.parse(out).skills] == [True, True, False]
    assert len(out) == len(xml) + 1


def test_disable_adds_the_attribute_when_missing():
    xml = build_xml().replace('<Skill enabled="true" label="Setup"', '<Skill label="Setup"')
    out = rotxml.compose(xml, disable=2)
    assert [g.enabled for g in model.parse(out).skills] == [True, False, True]
    assert '<Skill enabled="false" label="Setup"' in out


def test_disable_with_main_moves_both():
    out = rotxml.compose(build_xml(), main=3, disable=2)
    b = model.parse(out)
    assert b.main_skill_index == 3
    assert [g.enabled for g in b.skills] == [True, False, True]


def test_disabling_the_main_group_is_refused():
    assert rotxml.compose(build_xml(main=2), disable=2) is None
    assert rotxml.compose(build_xml(), main=3, disable=3) is None
    assert rotxml.compose(build_xml(), disable=4) is None
    assert rotxml.compose(build_xml(), disable=0) is None


# -- config inputs


def test_inputs_replace_and_add_in_the_active_config_set():
    xml = build_xml()
    out = rotxml.compose(xml, inputs={"enemyIsBoss": "Boss", "enemyColdResist": 25,
                                      "conditionEnemyColdExposure": True})
    got = config_holder(out)
    assert got["enemyIsBoss"] == {"name": "enemyIsBoss", "string": "Boss"}
    assert got["enemyColdResist"] == {"name": "enemyColdResist", "number": "25"}
    assert got["conditionEnemyColdExposure"] == {"name": "conditionEnemyColdExposure",
                                                 "boolean": "true"}
    assert got["usePowerCharges"] == {"name": "usePowerCharges", "boolean": "true"}
    # the other config set and the placeholder are untouched
    assert '\t\t\t<Input name="enemyFireResist" number="10"/>\n' in out
    assert '<Placeholder name="enemyLevel" number="80"/>' in out
    # new lines go at the end of the active set, indented like their siblings
    assert ('\t\t\t<Placeholder name="enemyLevel" number="80"/>\n'
            '\t\t\t<Input name="conditionEnemyColdExposure" boolean="true"/>\n'
            '\t\t\t<Input name="enemyColdResist" number="25"/>\n'
            '\t\t</ConfigSet>\n\t\t<ConfigSet id="2"') in out


def test_inputs_follow_the_active_config_set_attribute():
    xml = build_xml().replace('activeConfigSet="1"', 'activeConfigSet="2"')
    out = rotxml.compose(xml, inputs={"enemyFireResist": -30})
    assert config_holder(out)["enemyFireResist"]["number"] == "-30"
    assert '<Input name="enemyIsBoss" string="Pinnacle"/>' in out


def test_inputs_in_a_flat_config():
    config = ('\t<Config>\n'
              '\t\t<Input name="enemyIsBoss" string="None"/>\n'
              '\t</Config>\n')
    out = rotxml.compose(build_xml(config=config), inputs={"enemyIsBoss": "Pinnacle",
                                                           "enemyChaosResist": 0})
    assert config_holder(out) == {
        "enemyIsBoss": {"name": "enemyIsBoss", "string": "Pinnacle"},
        "enemyChaosResist": {"name": "enemyChaosResist", "number": "0"}}


@pytest.mark.parametrize("config", ["\t<Config/>\n", "\t<Config activeConfigSet=\"1\">\n"
                                    "\t\t<ConfigSet id=\"1\"/>\n\t</Config>\n", ""])
def test_inputs_into_an_empty_or_missing_config(config):
    out = rotxml.compose(build_xml(config=config),
                         inputs={"conditionEnemyFireExposure": False})
    assert config_holder(out) == {"conditionEnemyFireExposure": {
        "name": "conditionEnemyFireExposure", "boolean": "false"}}


@pytest.mark.parametrize("inputs", [
    {"enemyLevel": 80},  # not a rotation input
    {"usePowerCharges": True},
    {"enemyIsBoss": "Uber"},
    {"enemyIsBoss": None},
    {"enemyFireResist": "10"},
    {"enemyFireResist": True},
    {"enemyFireResist": 10.5},
    {"enemyFireResist": 201},
    {"enemyFireResist": -201},
    {"conditionEnemyChaosExposure": True},  # PoB has no chaos exposure
    {"conditionEnemyFireExposure": 1},
])
def test_bad_inputs_are_none(inputs):
    assert rotxml.compose(build_xml(), inputs=inputs) is None


def test_doubled_or_open_input_lines_are_refused():
    doubled = build_xml().replace(
        '\t\t\t<Input name="usePowerCharges"',
        '\t\t\t<Input name="enemyIsBoss" string="None"/>\n\t\t\t<Input name="usePowerCharges"')
    assert rotxml.compose(doubled, inputs={"enemyIsBoss": "Boss"}) is None
    opened = build_xml().replace('<Input name="enemyIsBoss" string="Pinnacle"/>',
                                 '<Input name="enemyIsBoss" string="Pinnacle">x</Input>')
    assert rotxml.compose(opened, inputs={"enemyIsBoss": "Boss"}) is None


# -- the whole copy


def test_full_copy_keeps_every_other_byte():
    xml = build_xml()
    out = rotxml.compose(xml, main=2, disable=3,
                         inputs={"enemyIsBoss": "Boss", "enemyLightningResist": 40})
    want = (xml.replace('mainSocketGroup="1"', 'mainSocketGroup="2"')
               .replace('<Skill enabled="true" mainActiveSkill="1">',
                        '<Skill enabled="false" mainActiveSkill="1">')
               .replace('string="Pinnacle"', 'string="Boss"')
               .replace('\t\t\t<Placeholder name="enemyLevel" number="80"/>\n',
                        '\t\t\t<Placeholder name="enemyLevel" number="80"/>\n'
                        '\t\t\t<Input name="enemyLightningResist" number="40"/>\n'))
    assert out == want
    assert out.isascii()
    b, a = model.parse(xml), model.parse(out)
    assert a.specs == b.specs and a.items == b.items and a.gear == b.gear
    assert a.notes == b.notes and a.stats == b.stats and a.level == b.level


def test_no_change_asked_returns_the_build():
    xml = build_xml()
    assert rotxml.compose(xml) == xml


def test_repeat_runs_are_identical():
    args = dict(main=3, disable=1, inputs={"enemyIsBoss": "None", "enemyFireResist": 5})
    assert rotxml.compose(build_xml(), **args) == rotxml.compose(build_xml(), **args)


@pytest.mark.parametrize("xml", [None, b"<PathOfBuilding2/>", "", "<PathOfBuilding2>",
                                 "<Other><Build/></Other>",
                                 '<!DOCTYPE x><PathOfBuilding2><Build/></PathOfBuilding2>'])
def test_not_a_build_is_none(xml):
    assert rotxml.compose(xml, main=1) is None


def test_a_layout_the_text_edit_cannot_mirror_is_none():
    # a second <Build> start tag inside the notes text cannot be told apart
    # by the text edit; the re-parse check catches the attempt
    xml = build_xml().replace("My notes &amp; more", "<Build/>")
    assert rotxml.compose(xml, main=2) is None
    # a CDATA block holding a Skill tag inside the active set makes the
    # group count disagree
    xml = build_xml().replace('\t\t</SkillSet>\n\t</Skills>',
                              '<![CDATA[<Skill enabled="true"/>]]>\t\t</SkillSet>\n\t</Skills>')
    assert len(model.parse(xml).skills) == 3
    assert rotxml.compose(xml, disable=2) is None
    # the same block outside the skills is left alone and the copy is right
    xml = build_xml().replace("My notes &amp; more", '<![CDATA[<Skill enabled="true"/>]]>')
    out = rotxml.compose(xml, disable=2)
    assert [g.enabled for g in model.parse(out).skills] == [True, False, True]
    # a comment with a Config tag in it
    xml = build_xml().replace("\t<Notes>", "\t<!-- <Config/> -->\n\t<Notes>")
    assert rotxml.compose(xml, inputs={"enemyIsBoss": "Boss"}) is None


def test_input_names_are_the_decision_list():
    assert rotxml.INPUT_NAMES == (
        "enemyIsBoss", "enemyFireResist", "enemyColdResist", "enemyLightningResist",
        "enemyChaosResist", "conditionEnemyFireExposure", "conditionEnemyColdExposure",
        "conditionEnemyLightningExposure")


# -- TC-CONFIG-HONEST (decision 0105): PoB condition check boxes


def _with_conditions(lines):
    return build_xml().replace(
        '\t\t\t<Placeholder name="enemyLevel" number="80"/>\n',
        '\t\t\t<Placeholder name="enemyLevel" number="80"/>\n'
        + "".join("\t\t\t%s\n" % line for line in lines))


def test_set_conditions_lists_the_ticked_boxes_of_the_active_set():
    xml = _with_conditions([
        '<Input name="conditionEnemyShocked" boolean="true"/>',
        '<Input name="conditionFullLife" boolean="true"/>',
        '<Input name="conditionLowLife" boolean="false"/>',
        '<Input name="conditionEnemyShocked" boolean="true"/>',
        '<Input name="conditionShockEffect" number="30"/>',
        '<Input name="buffOnslaught" boolean="true"/>',
        '<Input name="conditionEnemyChaosExposure" boolean="true"/>',
        '<Input name="conditionEnemyFireExposure" boolean="true"/>',
    ])
    assert rotxml.set_conditions(xml) == (
        "conditionEnemyShocked", "conditionFullLife", "conditionEnemyFireExposure")
    # the other config set's ticks do not count
    other = xml.replace('activeConfigSet="1"', 'activeConfigSet="2"')
    assert rotxml.set_conditions(other) == ()


@pytest.mark.parametrize("xml,want", [
    (None, None), ("", None), ("<Other/>", None),
])
def test_set_conditions_of_no_build(xml, want):
    assert rotxml.set_conditions(xml) is want


def test_set_conditions_with_no_config():
    xml = build_xml(config="")
    assert rotxml.set_conditions(xml) == ()


def test_conditions_cleared_and_one_set_change_only_those_lines():
    xml = _with_conditions(['<Input name="conditionEnemyShocked" boolean="true"/>',
                            '<Input name="conditionFullLife" boolean="true"/>'])
    out = rotxml.compose(xml, inputs={"conditionEnemyShocked": False,
                                      "conditionFullLife": True})
    assert out == xml.replace('"conditionEnemyShocked" boolean="true"',
                              '"conditionEnemyShocked" boolean="false"')
    assert rotxml.set_conditions(out) == ("conditionFullLife",)
    cleared = rotxml.compose(xml, inputs={"conditionEnemyShocked": False,
                                          "conditionFullLife": False})
    assert rotxml.set_conditions(cleared) == ()
    assert model.parse(cleared).skills == model.parse(xml).skills


@pytest.mark.parametrize("inputs", [
    {"conditionEnemyShocked": 1},
    {"conditionEnemyShocked": "true"},
    {"condition": True},
    {"conditionlowercase": True},
    {"conditionEnemyChaosExposure": False},
    {"buffOnslaught": False},
    {"multiplierRage": 0},
])
def test_bad_condition_inputs_are_none(inputs):
    assert rotxml.compose(build_xml(), inputs=inputs) is None


def test_is_condition():
    assert rotxml.is_condition("conditionEnemyShocked")
    assert rotxml.is_condition("conditionEnemyColdExposure")
    assert not rotxml.is_condition("conditionEnemyChaosExposure")
    assert not rotxml.is_condition("enemyIsBoss")
    assert not rotxml.is_condition(None)
    assert not rotxml.is_condition("condition" + "A" * 62)


def test_module_runs_nothing_and_fetches_nothing():
    import inspect
    text = inspect.getsource(rotxml)
    for word in ("subprocess", "urllib", "socket", "open(", "os.", "eval(", "exec("):
        assert word not in text


# -- the pinned PoB checkout knows these inputs (text only)

try:
    _SRC = bridge.component_paths()["pob_src"]
except (OSError, ValueError, KeyError):
    _SRC = None


@pytest.mark.skipif(_SRC is None or not (_SRC / "Modules" / "ConfigOptions.lua").is_file(),
                    reason="pinned PoB checkout absent (setup.ps1 -TcCalc)")
def test_pinned_pob_declares_every_input():
    text = (_SRC / "Modules" / "ConfigOptions.lua").read_text(encoding="utf-8",
                                                              errors="replace")
    for name in rotxml.INPUT_NAMES:
        assert re.search(r'var\s*=\s*"%s"' % name, text), name
    for value in rotxml.BOSS_VALUES:
        assert re.search(r'val\s*=\s*"%s"' % value, text), value
