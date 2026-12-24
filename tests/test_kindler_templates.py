"""KINDLER-TEMPLATES (decision 0081 points 2, 15, 16 and 18): the first
authored Kindler templates in server/al/data/archetypes.json.

The table is AshLight's own work. These tests check it with the
KINDLER-DATA loader and validator: the structure, one template per
archetype toggle (melee, spell, minion, bow), stages from the first zone to
early maps, gem timing that only uses gems already picked up, the
ascendancy trials in order, the point budget at each stage's level, and,
when the sidecar caches are present, the real GGG tree export (node ids,
routes from the class and ascendancy starts), the world_areas zone ids and
the gem names of the cached base_items snapshot. A missing cache skips its
test; nothing is fetched.
"""

import json
from pathlib import Path

import pytest

from server.al import acts
from server.al.theorycraft import archetypes, datacredit, treedata

TABLE_PATH = archetypes.PATH
REQUIRED_TOGGLES = ("melee", "spell", "minion", "bow")


@pytest.fixture(scope="module")
def table():
    return archetypes.load(TABLE_PATH)


def _cache(name):
    path = datacredit.cache_dir() / name
    if not path.is_file():
        pytest.skip(f"no cached {name}")
    return path


@pytest.fixture(scope="module")
def tree():
    path = treedata.default_path()
    if not Path(path).is_file():
        pytest.skip("no cached tree export")
    return archetypes.tree_graph(json.loads(Path(path).read_bytes()))


@pytest.fixture(scope="module")
def area_ids():
    ids = acts.load_ids(_cache(acts.FILE_NAME))
    if not ids:
        pytest.skip("cached world_areas is unreadable")
    return ids


def _gem_names(stage):
    names = [s["name"] for s in stage["skills"]]
    names += [n for s in stage["skills"] for n in s["supports"]]
    return names


def _levelling(t):
    return [s for s in t["stages"] if s["kind"] != archetypes.ENDGAME]


# --- the file -----------------------------------------------------------

def test_file_is_ascii_lf_and_ends_with_newline():
    raw = TABLE_PATH.read_bytes()
    raw.decode("ascii")
    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    assert len(raw) <= archetypes.MAX_BYTES


def test_tracked_table_validates(table):
    assert table["schema"] == archetypes.SCHEMA
    assert table["templates"]
    assert archetypes.table()["templates"] == table["templates"]


def test_one_template_per_archetype_toggle(table):
    covered = {x for t in table["templates"] for x in t["toggles"]}
    for toggle in REQUIRED_TOGGLES:
        assert toggle in covered, toggle


def test_no_uniques_filter_keeps_every_archetype_and_labels_none(table):
    # KINDLER-NO-UNIQUES (decision 0115 part D): every authored template
    # claims constraints.no_uniques (none composes or plans a unique), so
    # the toggle keeps one template per archetype toggle and no template is
    # labelled "needs a unique" (the decision reverses if too few survive)
    from server.al.theorycraft import genstore, kindler
    for t in table["templates"]:
        assert t["constraints"] == {"no_uniques": True}, t["id"]
        assert archetypes.needs_unique(t) is False, t["id"]
    toggles = dict(genstore.default_toggles(), no_uniques="yes")
    kept = kindler.ordered_templates(table["templates"], "", toggles)
    assert {x for _n, t in kept for x in t["toggles"]} >= set(REQUIRED_TOGGLES)
    assert kindler.needs_unique_rows(table["templates"], "", toggles) == []
    # a slot that allows a unique without the claim reads as "needs a unique"
    one = dict(table["templates"][0], constraints={"no_uniques": False},
               slots={"Amulet": {"allows_unique": True}})
    rows = kindler.needs_unique_rows([one], "", toggles)
    assert rows == [{"template": one["id"], "label": one["label"]}]
    assert kindler.ordered_templates([one], "", toggles) == []


def test_every_template_has_a_class_ascendancy_and_defence(table):
    for t in table["templates"]:
        assert t["class"] and t["ascendancy"], t["id"]
        assert t["defence"] in archetypes.DEFENCES, t["id"]


# --- stages ---------------------------------------------------------------

def test_stages_run_from_the_first_zone_to_maps(table):
    for t in table["templates"]:
        stages = _levelling(t)
        assert len(stages) >= 5, t["id"]
        first, last = stages[0]["trigger"], stages[-1]["trigger"]
        assert first == {"kind": "zone", "zone": acts.FIRST_AREA}, t["id"]
        assert last["kind"] == "area_level" and last["min"] == 65, t["id"]
        # KINDLER-ENDGAME-STAGE: the endgame band takes over up to the cap
        end = t["stages"][-1]["trigger"]
        assert end["kind"] == "area_level" and end["max"] == archetypes.MAX_LEVEL
        assert end["min"] == last["max"] + 1, t["id"]
        acts_seen = [s["trigger"]["act"] for s in stages if s["trigger"]["kind"] == "act"]
        assert acts_seen == sorted(acts_seen) and len(set(acts_seen)) == len(acts_seen)
        assert acts_seen[:4] == [1, 2, 3, 4], t["id"]


def test_no_stage_label_names_the_interludes(table):
    """KINDLER-INTERLUDE-LABEL: PoE2 1.0 has no interludes (decision 0043
    amendment 2026-12-17); the 54 to 64 band is Acts 5 and 6."""
    for t in table["templates"]:
        for s in t["stages"]:
            assert "interlude" not in s["label"].lower(), (t["id"], s["id"])
        band = [s for s in t["stages"]
                if s["trigger"] == {"kind": "area_level", "min": 54, "max": 64}]
        assert [s["label"] for s in band] == ["Acts 5 and 6"], t["id"]


def test_stage_levels_rise(table):
    for t in table["templates"]:
        levels = [s["level"] for s in t["stages"]]
        assert levels == sorted(levels) and len(set(levels)) == len(levels), t["id"]


def test_area_level_bands_do_not_overlap(table):
    for t in table["templates"]:
        bands = [s["trigger"] for s in t["stages"] if s["trigger"]["kind"] == "area_level"]
        for a, b in zip(bands, bands[1:]):
            assert a["max"] < b["min"], t["id"]


def test_every_stage_has_skills_focus_and_provenance(table):
    for t in table["templates"]:
        for st in t["stages"]:
            where = f"{t['id']} {st['id']}"
            assert st["skills"], where
            assert st["focus"], where
            assert st["src"].startswith("AshLight-authored"), where
            assert st["checked"] == t["checked"], where
            for sk in st["skills"]:
                assert sk["sockets"] == len(sk["supports"]), where


def test_main_skill_has_links_after_the_first_zone(table):
    for t in table["templates"]:
        for st in t["stages"][1:]:
            assert st["skills"][0]["supports"], f"{t['id']} {st['id']}"


def test_no_support_repeats_within_a_stage(table):
    for t in table["templates"]:
        for st in t["stages"]:
            sups = [n for s in st["skills"] for n in s["supports"]]
            assert len(sups) == len(set(sups)), f"{t['id']} {st['id']}"


# --- gem timing ---------------------------------------------------------

def test_gem_steps_follow_the_skills_in_use(table):
    """Each stage's steps move the gems in use from the previous stage to
    this one: a pick or swap brings a gem in, a swap's `for` and a drop
    take one out, and nothing else changes."""
    for t in table["templates"]:
        held = set()
        for st in t["stages"]:
            where = f"{t['id']} {st['id']}"
            now = set(_gem_names(st))
            after = set(held)
            for g in st["gems"]:
                if g["action"] == "pick":
                    assert g["name"] not in held, where
                    after.add(g["name"])
                elif g["action"] == "swap":
                    assert g["for"] in held, where
                    after.discard(g["for"])
                    after.add(g["name"])
                else:
                    assert g["name"] in held, where
                    after.discard(g["name"])
            assert after == now, where
            held = now


def test_gem_levels_are_left_out(table):
    """Point 16: no character level is authored on a gem step (the gems
    snapshot gives it); the gem level is KINDLER-GEM-LEVELS' gem_levels."""
    for t in table["templates"]:
        for st in t["stages"]:
            assert all(g["level"] is None for g in st["gems"]), f"{t['id']} {st['id']}"


# --- KINDLER-GEM-LEVELS (decision 0083 amendment 2026-12-12) ---------------

class FakeDetails:
    """A GemDetails stand-in: {name key: (max level, {level: char req})}."""

    def __init__(self, gems):
        self.gems = gems
        self.asked = []

    def lookup(self, name_key, level=None):
        self.asked.append((name_key, level))
        hit = self.gems.get(name_key)
        if hit is None:
            return None
        top, reqs = hit
        at = min(level or 1, top)
        out = {"kind": "active", "max_level": top, "level": at}
        if at in reqs:
            out["requirements"] = {"level": reqs[at]}
        return out


def test_every_stage_authors_a_gem_level_for_each_gem_in_use(table):
    for t in table["templates"]:
        held = {}
        for st in t["stages"]:
            where = f"{t['id']} {st['id']}"
            assert set(st["gem_levels"]) == set(_gem_names(st)), where
            for name, level in st["gem_levels"].items():
                assert 1 <= level <= archetypes.GEM_LEVEL_MAX, where
                # a gem kept from the stage before never goes down a level
                assert level >= held.get(name, 0), f"{where}: {name}"
            held = dict(st["gem_levels"])
        # supports are level 1 gems (the export's supports have one level)
        sups = {n for st in t["stages"] for s in st["skills"] for n in s["supports"]}
        assert all(st["gem_levels"][n] == 1 for st in t["stages"] for n in st["gem_levels"]
                   if n in sups), t["id"]


def test_main_skill_gem_level_rises_with_the_stages(table):
    for t in table["templates"]:
        main = t["stages"][0]["skills"][0]["name"]
        levels = [st["gem_levels"][main] for st in t["stages"] if main in st["gem_levels"]]
        assert levels == sorted(levels) and levels[-1] > levels[0], t["id"]


def _mini(gem_levels, level=10):
    return {"schema": 1, "templates": [{
        "id": "mini", "label": "Mini", "class": "Witch", "ascendancy": None,
        "toggles": ["spell"], "src": "test", "checked": "2026-12-12",
        "stages": [{"id": "one", "label": "One", "trigger": {"kind": "act", "act": 1},
                    "level": level,
                    "skills": [{"name": "Spark", "sockets": 1, "supports": ["Pierce I"]}],
                    "gems": [{"name": "Spark", "action": "pick"}],
                    "gem_levels": gem_levels, "passives": [], "focus": {},
                    "src": "test", "checked": "2026-12-12"}]}]}


def test_validator_refuses_a_bad_gem_level():
    for bad, why in (({"Arc": 3}, "does not use"), ({"Spark": 0}, "not 1 to"),
                     ({"Spark": archetypes.GEM_LEVEL_MAX + 1}, "not 1 to"),
                     ({"Spark": "3"}, "not 1 to"), (["Spark"], "not an object")):
        with pytest.raises(ValueError, match=why):
            archetypes.validate(_mini(bad))
    st = archetypes.validate(_mini({"Spark": 3, "Pierce I": 1}))["templates"][0]["stages"][0]
    assert st["gem_levels"] == {"Spark": 3, "Pierce I": 1}
    assert archetypes.validate(_mini({}))["templates"][0]["stages"][0]["gem_levels"] == {}


def test_resolve_marks_a_gem_level_checked_only_when_the_details_confirm_it():
    table = archetypes.validate(_mini({"Spark": 3, "Pierce I": 2}, level=10))
    # no details cached: the authored level stays, unchecked
    st = archetypes.resolve(table)["templates"][0]["stages"][0]
    sk = st["skills"][0]
    assert (sk["gem"]["gem_level"], sk["gem"]["gem_level_checked"]) == (3, False)
    assert (st["gems"][0]["gem_level"], st["gems"][0]["gem_level_checked"]) == (3, False)
    # Spark holds level 3 (needs character level 6); Pierce I has one level
    details = FakeDetails({"spark": (40, {3: 6}), "pierce i": (1, {})})
    st = archetypes.resolve(table, details=details)["templates"][0]["stages"][0]
    sk = st["skills"][0]
    assert sk["gem"]["gem_level"] == 3 and sk["gem"]["gem_level_checked"] is True
    assert st["gems"][0]["gem_level_checked"] is True
    sup = sk["supports"][0]
    assert sup["gem_level"] == 2 and sup["gem_level_checked"] is False  # never replaced
    # one look per gem and level, even though Spark shows twice
    assert details.asked.count(("spark", 3)) == 1
    # a stated requirement past the stage's character level is not confirmed
    late = FakeDetails({"spark": (40, {3: 12}), "pierce i": (1, {})})
    st = archetypes.resolve(table, details=late)["templates"][0]["stages"][0]
    assert st["skills"][0]["gem"]["gem_level_checked"] is False
    # a gem with no authored gem level has neither key
    bare = archetypes.resolve(archetypes.validate(_mini({})), details=details)
    gem = bare["templates"][0]["stages"][0]["skills"][0]["gem"]
    assert "gem_level" not in gem and "gem_level_checked" not in gem


def test_plan_carries_the_authored_gem_level():
    from server.al.theorycraft import kindlerplan
    table = archetypes.validate(_mini({"Spark": 3, "Pierce I": 1}))
    details = FakeDetails({"spark": (40, {}), "pierce i": (1, {})})
    template = archetypes.resolve(table, details=details)["templates"][0]
    st = kindlerplan.build_plan(template)["stages"][0]
    assert st["skills"][0]["gem_level"] == 3 and st["skills"][0]["gem_level_checked"] is True
    assert st["skills"][0]["supports"][0]["gem_level"] == 1
    assert st["gems"][0]["gem_level"] == 3 and st["gems"][0]["action"] == "pick"
    assert st["gems"][0]["for"] is None and st["gems"][0]["trigger"] == {"kind": "act", "act": 1}


def test_gem_level_check_rereads_after_a_snapshot_refresh(tmp_path):
    from server.al.theorycraft import gemdetail
    d = tmp_path / gemdetail.DIR_NAME
    d.mkdir()
    doc = {"schema": gemdetail.SCHEMA, "name": "Spark", "kind": "active",
           "max_level": 2, "levels": {"1": {}, "2": {}}}
    (d / f"{gemdetail.file_key('Spark')}.json").write_text(json.dumps(doc), encoding="ascii")
    (d / gemdetail.STAMP).write_text('{"a": 1}', encoding="ascii")
    check = archetypes.GemLevelCheck(d)
    assert archetypes.gem_level_confirmed(check, "Spark", 2, 10) is True
    assert archetypes.gem_level_confirmed(check, "Spark", 3, 10) is False
    doc["levels"]["3"] = {}
    (d / f"{gemdetail.file_key('Spark')}.json").write_text(json.dumps(doc), encoding="ascii")
    assert archetypes.gem_level_confirmed(check, "Spark", 3, 10) is False  # kept answer
    (d / gemdetail.STAMP).write_text('{"a": 22}', encoding="ascii")
    assert archetypes.gem_level_confirmed(check, "Spark", 3, 10) is True
    assert archetypes.details_dir(tmp_path / "gems.json") == d


def test_every_authored_gem_level_is_confirmed_by_the_cached_gem_details(table):
    d = archetypes.details_dir(datacredit.cache_dir() / archetypes.GEMS_FILE)
    if not d.is_dir():
        pytest.skip("no cached gem_details")
    view = archetypes.resolve(table, details=archetypes.GemLevelCheck(d))
    for t in view["templates"]:
        for st in t["stages"]:
            for sk in st["skills"]:
                for g in [sk["gem"]] + sk["supports"]:
                    assert g["gem_level_checked"] is True, f"{t['id']} {st['id']}: {g['name']}"


# --- ascendancy and passives -------------------------------------------

def test_ascendancy_trials_one_to_four_in_order(table):
    for t in table["templates"]:
        trials = [s["ascendancy"]["trial"] for s in _levelling(t) if s["ascendancy"]]
        assert trials == [1, 2, 3, 4], t["id"]
        for s in t["stages"]:
            if s["ascendancy"]:
                assert s["ascendancy"]["nodes"], f"{t['id']} {s['id']}"


def test_point_budget_and_order_without_caches(table):
    report = archetypes.check(table)
    assert report["ok"], report["problems"]


def test_every_stage_adds_passives_within_budget(table):
    for t in table["templates"]:
        total = 0
        for st in _levelling(t):
            assert st["passives"], f"{t['id']} {st['id']}"
            total += len(st["passives"])
            assert total <= archetypes.point_budget(st["level"], st["bonus_points"])


def test_no_attribute_point_delays_a_notable_that_does_not_need_it(table, tree):
    """KINDLER-TRUTH: the plan names what each point is for, so inside a
    levelling stage an Attribute node with a notable still to come is the
    step right before a node it links to, never a detour."""
    raw = json.loads(Path(treedata.default_path()).read_bytes())["nodes"]
    for t in table["templates"]:
        for st in _levelling(t):
            ids = st["passives"]
            last = max((i for i, n in enumerate(ids) if raw[str(n)].get("isNotable")),
                       default=-1)
            for i, n in enumerate(ids[:max(last, 0)]):
                if raw[str(n)]["name"] == "Attribute":
                    assert ids[i + 1] in tree.adj[n], (t["id"], st["id"], n)


def test_every_levelling_attribute_point_leads_to_a_later_node(table, tree):
    """KINDLER-TRUTH: an Attribute node is a path step: a node taken after
    it links to it. One that leads nowhere would be a point with no use the
    plan can name (attribute needs are not checked)."""
    raw = json.loads(Path(treedata.default_path()).read_bytes())["nodes"]
    for t in table["templates"]:
        ids = [n for st in _levelling(t) for n in st["passives"]]
        ends = [n for i, n in enumerate(ids) if raw[str(n)]["name"] == "Attribute"
                and not set(ids[i + 1:]) & set(tree.adj[n])]
        assert ends == [], t["id"]


def test_no_bonus_points_are_claimed(table):
    """Quest passive points are left out (no permitted source names them)."""
    for t in table["templates"]:
        assert all(st["bonus_points"] == 0 for st in t["stages"]), t["id"]


# --- KINDLER-ENDGAME-STAGE (decision 0115 points 1 and 2) -------------------

def test_every_template_ends_with_one_authored_endgame_stage(table):
    for t in table["templates"]:
        kinds = [s["kind"] for s in t["stages"]]
        assert kinds.count(archetypes.ENDGAME) == 1, t["id"]
        end = t["stages"][-1]
        assert end["kind"] == archetypes.ENDGAME and end["id"] == "endgame", t["id"]
        assert end["label"] == "Endgame", t["id"]
        assert end["level"] > _levelling(t)[-1]["level"], t["id"]
        assert end["src"].startswith("AshLight-authored"), t["id"]


def test_endgame_spec_is_whole_within_budget_and_differs_from_levelling(table):
    for t in table["templates"]:
        end = t["stages"][-1]
        assert len(end["passives"]) == len(set(end["passives"])), t["id"]
        assert len(end["passives"]) <= archetypes.point_budget(
            end["level"], end["bonus_points"]), t["id"]
        levelling = {n for s in _levelling(t) for n in s["passives"]}
        mine = set(end["passives"])
        # an authored endgame tree: it takes nodes the levelling route did
        # not and refunds some it did (the respec set difference, 0115 point 3)
        assert mine - levelling and levelling - mine, t["id"]
        # most of the levelling route stays: a respec, not a new character
        assert len(mine & levelling) * 2 > len(levelling), t["id"]


def test_endgame_ascendancy_is_the_whole_levelling_ascendancy(table):
    for t in table["templates"]:
        end = t["stages"][-1]
        held = [n for s in _levelling(t) if s["ascendancy"]
                for n in s["ascendancy"]["nodes"]]
        assert end["ascendancy"] == {"trial": archetypes.MAX_TRIALS, "nodes": held}, t["id"]


def test_endgame_skills_continue_the_maps_skills(table):
    for t in table["templates"]:
        end, maps = t["stages"][-1], _levelling(t)[-1]
        assert end["skills"] == maps["skills"] and end["gems"] == [], t["id"]
        assert end["focus"] == maps["focus"], t["id"]


def test_endgame_route_checks_against_the_cached_tree(table, tree):
    report = archetypes.check(table, tree=tree)
    assert not [p for p in report["problems"] if "endgame" in p], report["problems"]
    view = archetypes.resolve(table, tree=tree)
    assert not [n for n in view["notes"] if "endgame" in n and "dropped" in n]
    for t in view["templates"]:
        assert t["stages"][-1]["passives"] == next(
            x for x in table["templates"] if x["id"] == t["id"])["stages"][-1]["passives"]


# --- the real caches --------------------------------------------------

def test_check_passes_against_the_cached_tree_and_world_areas(table, tree, area_ids):
    report = archetypes.check(table, tree=tree, gems=None, area_ids=area_ids)
    assert report["ok"], report["problems"]
    assert not [n for n in report["notes"] if "dropped" in n]


def test_resolve_keeps_every_node_on_the_cached_tree(table, tree):
    view = archetypes.resolve(table, tree=tree, gems=None)
    assert not [n for n in view["notes"] if "dropped" in n]
    for t in view["templates"]:
        for st in t["stages"]:
            assert all(g["checked"] is False for g in st["gems"])


def test_class_and_ascendancy_match_the_tree(table, tree):
    for t in table["templates"]:
        assert tree.class_start(t["class"]) is not None, t["id"]
        assert tree.asc_start(t["ascendancy"]) is not None, t["id"]
        assert (tree.asc_class(t["ascendancy"]) or "").lower() == t["class"].lower()


def test_gem_names_are_released_gems_in_base_items(table):
    doc = json.loads(_cache("base_items.json").read_bytes())
    gems = {v.get("name") for v in doc.values()
            if isinstance(v, dict) and v.get("release_state") == "released"
            and "Gem" in str(v.get("item_class"))}
    for t in table["templates"]:
        for st in t["stages"]:
            names = _gem_names(st) + [g["name"] for g in st["gems"]]
            names += [g["for"] for g in st["gems"] if g["for"]]
            for name in names:
                assert name in gems, f"{t['id']} {st['id']}: {name}"


# --- KINDLER-WEAPON-BASE: one authored weapon base per attack template ------

def test_attack_templates_name_one_weapon_base(table):
    for t in table["templates"]:
        attack = set(t["toggles"]) & set(archetypes.ATTACK_TOGGLES)
        if attack or "minion" in t["toggles"]:  # a sceptre: its Spirit holds the minions
            assert t["weapon"], t["id"]
        else:
            assert t["weapon"] is None, t["id"]


def test_weapon_bases_are_released_bases_that_fit_in_base_items(table):
    doc = json.loads(_cache("base_items.json").read_bytes())
    released = {}
    for v in doc.values():
        if isinstance(v, dict) and v.get("release_state") == "released":
            released.setdefault(v.get("name"), v)
    for t in table["templates"]:
        if t["weapon"] is None:
            continue
        entry = released.get(t["weapon"])
        assert entry is not None, f"{t['id']}: {t['weapon']}"
        for x in set(t["toggles"]) & set(archetypes.TOGGLE_CLASSES):
            assert entry["item_class"] in archetypes.TOGGLE_CLASSES[x], t["id"]
        assert entry["requirements"]["level"] <= t["stages"][0]["level"], t["id"]
    bases = archetypes.load_bases(_cache("base_items.json"))
    report = archetypes.check(table, bases=bases)
    assert report["ok"], report["problems"]
    view = archetypes.resolve(table, bases=bases)
    assert not [n for n in view["notes"] if "weapon" in n]
    for t in view["templates"]:
        assert t["weapon"] is None or t["weapon"]["checked"] is True, t["id"]


# --- KINDLER-GEM-VARIANT: PoB skill ids of the pinned Gems.lua ---------------

@pytest.fixture(scope="module")
def variants():
    from server.al import paths
    from server.al.theorycraft import pobtext
    pins = json.loads(paths.tc_pins_file().read_text(encoding="ascii"))
    assert pins["pob2_files"][pobtext.GEMS]["commit"] == pins["pob2"]["commit"]
    root = pobtext.checkout_root(pins)
    if root is None or not (root / "src" / "Data" / "Gems.lua").is_file():
        pytest.skip("no pinned PoB checkout (optional calc component)")
    got = pobtext.load_gem_variants(root, pins)
    assert got, "PoB Gems.lua misses its pob2_files sha256 or the checkout marker"
    return got


def test_pinned_gems_text_still_parses(variants):
    assert len(variants) > 500
    # the case that needs per-variant ids: one name, three weapon variants
    rows = variants["mace strike"]
    assert len(rows) >= 2 and len({r["skill_id"] for r in rows}) == len(rows)


def test_every_attack_skill_gem_has_one_pob_variant_for_its_weapon(table, variants):
    """Each skill gem of an attack template names exactly one PoB variant
    for the authored weapon: either the name is unique in PoB, or the
    weapon class picks one checked id (never PoB's first-of-many)."""
    bases = archetypes.load_bases(_cache("base_items.json"))
    view = archetypes.resolve(table, bases=bases, variants=variants)
    for t in view["templates"]:
        if not set(t["toggles"]) & set(archetypes.ATTACK_TOGGLES):
            continue
        assert t["weapon"]["checked"], t["id"]
        for st in t["stages"]:
            for sk in st["skills"]:
                name = sk["gem"]["name"]
                rows = variants.get(name.lower())
                assert rows, f"{t['id']} {st['id']}: {name} is not in PoB's gems"
                if len(rows) > 1:
                    assert sk["gem"].get("skill_id"), f"{t['id']} {st['id']}: {name}"
                else:
                    assert "skill_id" not in sk["gem"]
