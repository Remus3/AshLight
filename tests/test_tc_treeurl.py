"""TC-TREE-URL: the loaded build as a version 7 passive tree link.

The example link is GGG's own documented PoE2 example (API Reference,
"Passive Skill Tree URLs", research 0035 F10). The tree export here is a
synthetic stand-in written to tmp_path in the export's shape (class list in
index order, each class's ascendancy list, skillOverrides): no GGG data is
bundled (decision 0009). Its class order and the attribute override hash
mirror the cached export as read on the dev host on 2026-11-24 (Monk at
index 10, generic_attribute_dexterity = 14927), which is what the example
link names. The live sidecar file is never read (tests/conftest.py guard).
"""

import base64
import json
import re

import pytest

from server.al.theorycraft import bridge, model, store, treedata, treeurl

EXAMPLE = ("https://pathofexile2.com/game/passive-skill-tree/"
           "AAAABwoAAAXO9AAArTcAAjpP1-wAAjpPNGMAAjpPvEYAAA==")
START = 44683       # the class start node of the example's class
ATTR = (44343, 55276, 13411)
DEX = 14927

CLASSES = [("Marauder", []), ("Witch", ["Infernalist", "Blood Mage", "Lich", "Abyssal Lich"]),
           ("Ranger", ["Deadeye", None, "Pathfinder"]), ("Duelist", []), ("Shadow", []),
           ("Templar", []), ("Warrior", ["Titan", "Warbringer", "Smith of Kitava"]),
           ("Sorceress", ["Stormweaver", "Chronomancer"]), ("Huntress", ["Amazon"]),
           ("Mercenary", ["Tactician"]),
           ("Monk", ["Martial Artist", "Invoker", "Acolyte of Chayula"]), ("Druid", ["Oracle"])]


def export_doc():
    classes = []
    for name, ascs in CLASSES:
        rows = [{"id": f"{name}{i + 1}", "name": a} for i, a in enumerate(ascs)]
        classes.append({"name": name, "ascendancies": rows})
    nodes = {"root": {"out": [str(START)]},
             str(START): {"skill": START, "name": "SIX", "classStartIndex": [4, 10]},
             "52980": {"skill": 52980, "name": "Evasion and Energy Shield"},
             "48198": {"skill": 48198, "name": "Step Like Mist"},
             "9994": {"skill": 9994, "name": "Invoker start", "ascendancyId": "Monk2",
                      "isAscendancyStart": True},
             "9995": {"skill": 9995, "name": "Invoker node", "ascendancyId": "Monk2"}}
    for a in ATTR:
        nodes[str(a)] = {"skill": a, "name": "Attribute"}
    overrides = {"26297": {"id": "generic_attribute_strength", "skill": 26297, "name": "Strength"},
                 str(DEX): {"id": "generic_attribute_dexterity", "skill": DEX, "name": "Dexterity"},
                 "57022": {"id": "generic_attribute_intelligence_", "skill": 57022,
                           "name": "Intelligence"},
                 "46793": {"id": "pathfinder_alternate_generic_attribute_damage",
                           "skill": 46793, "name": "Damage"}}
    return {"classes": classes, "nodes": nodes, "skillOverrides": overrides}


@pytest.fixture
def tree():
    return treedata.parse(export_doc())


def xml(cls="Monk", asc="None", nodes=None, extra=""):
    ids = nodes if nodes is not None else (START, 52980) + ATTR + (48198,)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding2>
<Build level="20" targetVersion="0_5" className="{cls}" ascendClassName="{asc}"/>
<Tree activeSpec="1">
<Spec title="Example" treeVersion="0_5" nodes="{','.join(str(n) for n in ids)}">
{extra}
<Overrides><AttributeOverride strNodes="" dexNodes="{','.join(str(a) for a in ATTR)}" intNodes=""/></Overrides>
</Spec>
</Tree>
</PathOfBuilding2>
"""


def test_documented_example_decodes():
    d = treeurl.decode(EXAMPLE)
    assert d["version"] == 7 and d["class_id"] == 10 and d["ascendancy"] == 0
    assert len(d["nodes"]) == 5
    assert [n["hash"] for n in d["nodes"]] == [52980, *ATTR, 48198]
    assert [n["override"] for n in d["nodes"]] == [None, DEX, DEX, DEX, None]
    assert all(n["weapon_set"] is None for n in d["nodes"])


def test_round_trip_is_byte_exact():
    assert treeurl.encode(treeurl.decode(EXAMPLE)) == EXAMPLE
    tail = EXAMPLE.rsplit("/", 1)[1]
    assert treeurl.encode(treeurl.decode(tail)) == EXAMPLE


def test_weapon_set_and_both_flags_round_trip():
    doc = {"class_id": 6, "ascendancy": 3,
           "nodes": [{"hash": 1, "weapon_set": 2, "override": None},
                     {"hash": 0xFFFF, "weapon_set": 1, "override": 0x1234},
                     {"hash": 7, "flags": 0x80, "weapon_set": None, "override": None}]}
    url = treeurl.encode(doc)
    back = treeurl.decode(url)
    assert [n["flags"] for n in back["nodes"]] == [1, 3, 0x80]
    assert back["nodes"][1]["override"] == 0x1234 and back["nodes"][0]["weapon_set"] == 2
    assert treeurl.encode(back) == url


@pytest.mark.parametrize("bad", [
    None, "", "!!!", "AAAABg==",                       # too short
    "AAAABgoAAAA=",                                     # version 6
    EXAMPLE[:-4],                                       # ends inside a node
    treeurl.encode({"class_id": 0, "ascendancy": 0, "nodes": []}) + "AA",  # bytes left
])
def test_bad_links_refused(bad):
    with pytest.raises(treeurl.TreeUrlError):
        treeurl.decode(bad)


def test_encode_refuses_out_of_range():
    for doc in ({"class_id": 256, "ascendancy": 0}, {"class_id": True, "ascendancy": 0},
                {"class_id": 0, "ascendancy": 0, "nodes": [{"hash": 65536}]},
                {"class_id": 0, "ascendancy": 0, "nodes": [{"hash": 1, "weapon_set": 300}]},
                {"class_id": 0, "ascendancy": 0, "nodes": [{"hash": 1, "override": -1}]}):
        with pytest.raises(treeurl.TreeUrlError):
            treeurl.encode(doc)


def test_class_and_ascendancy_bytes_from_the_export(tree):
    assert tree.classes[10] == "Monk"
    assert treeurl.class_bytes(tree, "Monk", None) == (10, 0)
    assert treeurl.class_bytes(tree, "Monk", "Invoker") == (10, 2)
    # a placeholder entry keeps its position
    assert treeurl.class_bytes(tree, "Ranger", "Pathfinder") == (2, 3)
    assert treeurl.class_bytes(tree, "Witch", "Abyssal Lich") == (1, 4)
    # never guessed: unknown class, unknown or foreign ascendancy
    assert treeurl.class_bytes(tree, "Nobody", None) is None
    assert treeurl.class_bytes(tree, "Monk", "Titan") is None
    assert treeurl.class_bytes(tree, None, None) is None
    assert treeurl.class_bytes(None, "Monk", None) is None


# ---- TC-TREE-URL-ASC-CHECK: the two header bytes against Path of Building
#
# Checked against PoB, NOT against a link made in game. PoB's DecodeURL
# (src/Classes/PassiveSpec.lua) refuses every version above 6, so it never
# reads a version 7 link itself; what is compared is how it reads the same
# class and ascendancy bytes in a version 6 header. pob_decode is a port of
# those lines and POB_CLASSES the class table of its tree 1_0; the live test
# below holds both to the pinned checkout.

POB_CLASSES = {
    1: ("Witch", ["Infernalist", "Blood Mage", "Lich", "Abyssal Lich"]),
    2: ("Ranger", ["Deadeye", "Pathfinder"]),
    3: ("Duelist", ["Master at Arms", "Knight"]),
    4: ("Shadow", ["Assassin", "Infiltrator"]),
    6: ("Warrior", ["Titan", "Warbringer", "Smith of Kitava"]),
    7: ("Sorceress", ["Stormweaver", "Chronomancer", "Disciple of Varashta"]),
    8: ("Huntress", ["Amazon", "Spirit Walker", "Ritualist"]),
    9: ("Mercenary", ["Tactician", "Witchhunter", "Gemling Legionnaire"]),
    10: ("Monk", ["Martial Artist", "Invoker", "Acolyte of Chayula"]),
    11: ("Druid", ["Oracle", "Shaman"])}
# The export's unnamed entries (charjson: Ranger2, Duelist3, Shadow3, Druid3)
# are absent from PoB's lists; only Ranger's sits before a named one.
PLACEHOLDER_AT = {"Ranger": 1, "Duelist": 2, "Shadow": 2, "Druid": 2}
# Where the two readings differ: PoB's position for the ascendancy, PoB's
# reading of our byte. Pathfinder: PoB's list has no Ranger2 entry. Abyssal
# Lich: byte 4 does not fit PoB's two bits, so PoB cannot read back the byte
# its own EncodeURL writes for it.
POB_DIFFERS = {"Pathfinder": (2, "None"), "Abyssal Lich": (4, "None")}
POB_CASES = [(cls, name, asc) for cls, (name, ascs) in POB_CLASSES.items()
             for asc in [None, *ascs]]
POB_LINES = (
    "if ver > 6 then",
    "local classId = b:byte(5)",
    "local ascendancyIds = (ver >= 4) and b:byte(6) or 0",
    "local ascendClassId = band(ascendancyIds, 3)",
    "self.curClass.classes[ascendClassId] or self.curClass.classes[0]")


def pob_decode(raw):
    """(class name, ascendancy name) as DecodeURL and SelectAscendClass read
    a link's bytes, or None for a version or class PoB refuses."""
    if int.from_bytes(raw[:4], "big") > 6 or raw[4] not in POB_CLASSES:
        return None
    name, ascs = POB_CLASSES[raw[4]]
    pos = raw[5] & 3
    return name, ascs[pos - 1] if 1 <= pos <= len(ascs) else "None"


@pytest.fixture(scope="module")
def full_tree():
    """The export's class list with every named ascendancy at its position."""
    doc = export_doc()
    for i, c in enumerate(doc["classes"]):
        names = list(POB_CLASSES.get(i, ("", []))[1])
        if c["name"] in PLACEHOLDER_AT:
            names.insert(PLACEHOLDER_AT[c["name"]], None)
        c["ascendancies"] = [{"id": f"{c['name']}{n + 1}", "name": a}
                             for n, a in enumerate(names)]
    return treedata.parse(doc)


@pytest.mark.parametrize("cls,name,asc", POB_CASES)
def test_header_bytes_against_pob(full_tree, cls, name, asc):
    link = treeurl.from_build(model.parse(xml(cls=name, asc=asc or "None")), full_tree)
    raw = base64.urlsafe_b64decode(link.rsplit("/", 1)[1])
    assert raw[4] == cls
    assert pob_decode(raw) is None  # version 7: PoB refuses the link itself
    read = pob_decode(b"\x00\x00\x00\x06" + raw[4:6])
    if asc in POB_DIFFERS:
        pob_pos, pob_reads = POB_DIFFERS[asc]
        assert POB_CLASSES[cls][1].index(asc) + 1 == pob_pos
        assert read == (name, pob_reads)
        assert raw[5] == {"Pathfinder": 3, "Abyssal Lich": 4}[asc]  # the export's position
    else:
        assert read == (name, asc or "None")


def test_live_pob_reads_the_header_as_ported():
    src = bridge.component_paths()["pob_src"]
    spec, lua = src / "Classes" / "PassiveSpec.lua", src / "TreeData" / "1_0" / "tree.lua"
    if not (spec.is_file() and lua.is_file()):
        pytest.skip("pinned PoB checkout absent (setup.ps1 -TcCalc)")
    text = spec.read_text(encoding="utf-8", errors="replace")
    for line in POB_LINES:
        assert line in text, f"PoB drift, compare the ascendancy byte again: {line}"
    block = re.search(r"^\s*classes=\{.*?^\s*connectionArt=", lua.read_text(
        encoding="utf-8", errors="replace"), re.S | re.M)[0]
    found, ascs = {}, []
    for m in re.finditer(r'\b(internalId|integerId)="?(\w+)"?,\s*name="([^"]+)"', block):
        if m[1] == "internalId":
            ascs.append(m[3])
        else:  # a class's own keys follow its ascendancies
            found[int(m[2])] = (m[3], ascs)
            ascs = []
    assert found == POB_CLASSES


def test_export_attribute_hashes(tree):
    assert tree.attr_hashes == {"str": 26297, "dex": DEX, "int": 57022}
    doc = export_doc()
    doc["skillOverrides"]["1"] = {"id": "generic_attribute_dexterity2", "skill": 1,
                                  "name": "Dexterity"}
    assert "dex" not in treedata.parse(doc).attr_hashes  # two candidates: none


def test_build_gives_the_documented_example(tree):
    b = model.parse(xml())
    assert b.active_spec.attr_overrides == {a: "dex" for a in ATTR}
    assert treeurl.from_build(b, tree) == EXAMPLE


def test_build_with_ascendancy_and_weapon_sets(tree):
    extra = '<WeaponSet2 nodes="48198"/><WeaponSet1 nodes="52980"/>'
    b = model.parse(xml(asc="Invoker", extra=extra,
                        nodes=(START, 9994, 52980) + ATTR + (48198, 9995, 61000)))
    d = treeurl.decode(treeurl.from_build(b, tree))
    assert (d["class_id"], d["ascendancy"]) == (10, 2)
    # class and ascendancy starts and ids the export lacks are left out
    assert [n["hash"] for n in d["nodes"]] == [52980, *ATTR, 48198, 9995]
    by = {n["hash"]: n for n in d["nodes"]}
    assert by[52980]["weapon_set"] == 1 and by[48198]["weapon_set"] == 2
    assert by[9995]["weapon_set"] is None and by[44343]["override"] == DEX


def test_third_weapon_set_leaves_the_set_byte_out(tree):
    """TC-WEAPON-SET-3: unknown whether the game's link accepts set 3."""
    nodes = (START, 52980) + ATTR + (48198,)
    b = model.parse(xml(nodes=nodes, extra='<WeaponSet3 nodes="48198"/>'))
    assert b.active_spec.weapon_sets == {48198: 3}
    link = treeurl.from_build(b, tree)
    assert link and link == treeurl.from_build(model.parse(xml(nodes=nodes)), tree)


def test_no_link_when_not_checkable(tree):
    assert treeurl.from_build(model.parse(xml(asc="Titan")), tree) is None
    assert treeurl.from_build(model.parse(xml(cls="Nobody")), tree) is None
    assert treeurl.from_build(model.parse(xml()), None) is None
    assert treeurl.from_build(None, tree) is None
    # ids that mostly miss the tree (another id space): no link
    assert treeurl.from_build(model.parse(xml(nodes=(1, 2, 3, 52980))), tree) is None


def test_existing_views_unchanged(tree):
    b = model.parse(xml())
    keys = set(b.active_spec.to_dict())
    assert "weapon_sets" not in keys and "attr_overrides" not in keys
    assert "asc_start" not in tree.node(9994).to_dict()


def test_store_snapshot_carries_the_link(tmp_path):
    tp = tmp_path / "gamedata" / treedata.FILE_NAME
    s = store.BuildStore(tmp_path / "last-code.txt", tree=treedata.TreeCache(tp))
    s.load_code(model.parse(xml()).to_code())
    assert s.snapshot()["tree_url"] is None  # no cached export: no link
    tp.parent.mkdir(parents=True)
    tp.write_text(json.dumps(export_doc()), encoding="ascii")
    assert s.snapshot()["tree_url"] == EXAMPLE
    assert store.BuildStore(tmp_path / "none.txt").snapshot()["tree_url"] is None


def test_module_makes_no_request():
    src = (treeurl.__file__ and open(treeurl.__file__, encoding="ascii").read())
    for word in ("urllib", "http.client", "socket", "webfetch", "open("):
        assert word not in src.split('"""', 2)[2], word
