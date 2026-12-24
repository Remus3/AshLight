"""UTIL-SEARCHSTR (decision 0030): search strings from the loaded build."""

import json
import types

from server.al.plug import endgamemods as plug
from server.al.theorycraft import endgamemods, searchstr, snapprobe, snapshot
from server.al.theorycraft.model import Build, Item


def _build(stats, gear=None):
    return Build(raw_xml="", stats=stats, gear=gear or {})


LIFE = _build({"Life": 4000, "EnergyShield": 100, "FireResist": 75, "ColdResist": 50,
               "LightningResist": 75, "ChaosResist": -20},
              {"Weapon 1": Item(1, "", "RARE", "Grim Bite", "Expert Hunting Bow"),
               "Body Armour": Item(2, "", "UNIQUE", "Example Coat", "Ringmail Coat"),
               "Belt": Item(3, "", "MAGIC", None, "Stout Belt of the Bear"),
               "Flask 1": Item(4, "", "NORMAL", None, "Ultimate Life Flask")})


def by_id(build):
    return {s["id"]: s for s in searchstr.strings(build)}


def test_no_build_no_strings():
    assert searchstr.strings(None) == []


def test_clean_removes_search_syntax():
    assert searchstr.clean('Fire "Res"|!x (a.*b)') == "fire res x a b"
    assert searchstr.clean("  Kaom's   Heart ") == "kaom's heart"
    assert searchstr.clean(None) == ""


def test_join_or_not_and_dedupe():
    assert searchstr.join(["Fire res", "fire res", "cold res"]) == ('"fire res|cold res"', 2)
    assert searchstr.join(["extra fire"], negate=True) == ('"!extra fire"', 1)
    assert searchstr.join([]) == (None, 0)
    assert searchstr.join(["|", '"']) == (None, 0)


def test_length_cap_drops_whole_terms():
    terms = [f"term number {i:02d}" for i in range(40)]
    text, kept = searchstr.join(terms)
    assert len(text) <= searchstr.MAX_LEN and kept < 40
    assert text.endswith('"') and text.count("|") == kept - 1
    assert all(t in terms for t in text.strip('"').split("|"))
    text, kept = searchstr.join(["abcdefghij"], cap=5)
    assert (text, kept) == (None, 0)


def test_life_build_strings():
    s = by_id(LIFE)
    assert s["resists"]["text"] == '"cold res|chaos res"'
    assert s["defence"]["text"] == '"maximum life"'
    assert s["movement"]["text"] == '"movement speed"'
    # magic belt (affixed name) and flask are left out
    assert s["bases"]["text"] == '"expert hunting bow|ringmail coat"'
    assert s["waystone"]["text"].startswith('"!extra cold|')
    assert "extra fire" not in s["waystone"]["text"]
    assert "poison" in s["waystone"]["text"]
    for v in s.values():
        assert len(v["text"]) <= searchstr.MAX_LEN and v["dropped"] == 0
        assert v["label"] and v["why"].endswith(".")


def test_capped_build_has_no_resist_string_and_es_defence():
    es = _build({"Life": 900, "EnergyShield": 6000, "FireResist": 75, "ColdResist": 76,
                 "LightningResist": 80, "ChaosResist": 10})
    s = by_id(es)
    assert "resists" not in s and "bases" not in s
    assert s["defence"]["text"] == '"maximum energy shield"'


def test_build_snapshot_carries_the_strings(tmp_path):
    from server.al.theorycraft import codec
    from server.al.theorycraft.store import BuildStore
    from tc_eval_fixtures import EVAL_BUILD_XML
    store = BuildStore(tmp_path / "build.xml")
    assert store.snapshot()["search_strings"] == []
    store.load_code(codec.encode(EVAL_BUILD_XML))
    ids = [s["id"] for s in store.snapshot()["search_strings"]]
    assert "movement" in ids and "waystone" in ids


def test_unknown_stats_ask_for_everything():
    s = by_id(_build({}))
    assert s["resists"]["text"] == ('"fire res|cold res|lightning res|all elemental res|'
                                    'chaos res"')
    assert s["defence"]["text"] == '"maximum life|maximum energy shield"'
    assert len(s["waystone"]["text"]) <= searchstr.MAX_LEN


def test_worst_case_waystone_string_keeps_every_term_within_the_limit():
    # AREA-UTIL b6: the limit is 250 since PoE2 0.5.0 (research 0025). With
    # no build numbers every waystone rule is risky; all terms must still fit.
    s = by_id(_build({}))
    assert searchstr.MAX_LEN == 250
    w = s["waystone"]
    assert len(w["text"]) <= 250 and w["dropped"] == 0
    assert w["text"].startswith('"!') and w["text"].count('"') == 2
    for t in w["text"][2:-1].split("|"):
        assert t == searchstr.clean(t) and t


# UTIL-SEARCHSTR-TABLET: precursor tablet and relic strings. The documents
# below are authored stand-ins in the repoe-fork shape, not copied data.


def _mod(text, domain, tag, kind="prefix", weight=1):
    return {"text": text, "domain": domain, "generation_type": kind,
            "spawn_weights": [{"tag": tag, "weight": weight},
                              {"tag": "default", "weight": 0}]}


def _base(item_class, domain, tag, state="released"):
    return {"item_class": item_class, "domain": domain, "tags": [tag, "default"],
            "release_state": state, "name": "Example " + item_class}


BASES = {"t": _base("TowerAugmentation", "atlasdom", "tablet_tag"),
         "r": _base("Relic", "trialdom", "relic_tag"),
         "old": _base("Relic", "trialdom", "old_tag", state="unreleased"),
         "x": _base("Ring", "item", "ring")}

MODS = {
    "a": _mod("(5-10)% increased [ItemRarity|Rarity of Items] found", "atlasdom",
              "tablet_tag"),
    "b": _mod("(3-6)% increased Pack Size\n+1 to nothing", "atlasdom", "tablet_tag", "suffix"),
    "c": _mod("(8-12) to [Honour|maximum Honour]", "trialdom", "relic_tag"),
    "d": _mod("(5-9)% increased [SacredWater|Sacred Water] found", "trialdom", "relic_tag"),
    # none of these belong: wrong domain, zero weight, not an affix, a ring
    "wrong_domain": _mod("increased Magic Monsters", "item", "tablet_tag"),
    "zero": _mod("increased Rare Monsters", "atlasdom", "tablet_tag", weight=0),
    "implicit": _mod("Waystones found", "atlasdom", "tablet_tag", "unique"),
    "ring": _mod("Merchant prices", "item", "ring"),
    "unreleased": _mod("Honour Resistance", "trialdom", "old_tag"),
    "junk": 5,
}


def test_derive_takes_only_the_affixes_that_roll_on_tablets_and_relics():
    pools = endgamemods.derive(MODS, BASES)
    assert pools["tablet"] == ["(3-6)% increased Pack Size", "(5-10)% increased Rarity of Items found",
                               "+1 to nothing"]
    assert pools["relic"] == ["(5-9)% increased Sacred Water found",
                              "(8-12) to maximum Honour"]
    assert endgamemods.derive(None, None) == {"tablet": [], "relic": []}


def test_tablet_and_relic_strings_use_the_snapshot_wording():
    rows = searchstr.strings(LIFE, endgamemods.derive(MODS, BASES))
    s = {r["id"]: r for r in rows}
    assert s["tablet"]["text"] == '"rarity of items|pack size"'
    assert s["relic"]["text"] == '"maximum honour|sacred water"'
    for sid in ("tablet", "relic"):
        assert len(s[sid]["text"]) <= searchstr.MAX_LEN and s[sid]["dropped"] == 0
        assert s[sid]["label"] and s[sid]["why"].endswith(".")
        assert "confirmed" not in s[sid]["why"].lower()
    # the earlier strings are unchanged and stay first
    assert [r["id"] for r in rows][-2:] == ["tablet", "relic"]
    assert rows[:-2] == searchstr.strings(LIFE)


def test_without_the_wording_there_is_no_tablet_or_relic_string():
    for pools in (None, {}, {"tablet": [], "relic": ["nothing wanted here"]}):
        ids = [r["id"] for r in searchstr.strings(LIFE, pools)]
        assert "tablet" not in ids and "relic" not in ids
    assert searchstr.strings(None, endgamemods.derive(MODS, BASES)) == []


def _cache(directory, mods=MODS, sha="1"):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "mods.json").write_text(json.dumps(mods), encoding="ascii")
    (directory / "base_items.json").write_text(json.dumps(BASES), encoding="ascii")
    return {"files": {"mods": {"sha256": sha}, "base_items": {"sha256": "b"}}}


def test_refresh_writes_once_and_the_pool_follows_a_new_snapshot(tmp_path):
    pool = endgamemods.Pool(tmp_path / endgamemods.FILE_NAME)
    assert pool.get() == {} and not pool.changed()
    assert endgamemods.refresh(tmp_path, {}).startswith("skipped")
    man = _cache(tmp_path)
    assert endgamemods.refresh(tmp_path, man).startswith("written")
    assert endgamemods.refresh(tmp_path, man) == "fresh"
    assert pool.changed() and not pool.changed()
    assert pool.get()["tablet"]
    man = _cache(tmp_path, {"c": MODS["c"]}, sha="2")
    assert endgamemods.refresh(tmp_path, man).startswith("written")
    assert pool.changed()
    assert pool.get() == {"tablet": [], "relic": ["(8-12) to maximum Honour"]}
    (tmp_path / endgamemods.FILE_NAME).write_text("not json", encoding="ascii")
    assert pool.get() == {}


def test_a_snapshot_run_derives_the_wording_file(tmp_path, capsys, monkeypatch):
    bodies = {"mods": MODS, "base_items": BASES}

    def fetch(url, headers):
        name = next(n for n, u in snapshot.SOURCES.items() if u == url)
        return 200, {}, json.dumps(bodies.get(name, {})).encode("ascii")

    monkeypatch.setattr(snapprobe, "PROBES", {})
    monkeypatch.setattr(snapshot.paths, "runtime_dir", lambda: tmp_path / "rt")
    monkeypatch.setattr(snapshot.paths, "sidecar_dir", lambda *a, **k: tmp_path / "logs")
    assert snapshot.main(["--dir", str(tmp_path)], environ={}, fetch=fetch,
                         contact="test-contact", web_data=True) == 0
    assert "snapshot: endgame_mods: written" in capsys.readouterr().out
    assert endgamemods.Pool(tmp_path / endgamemods.FILE_NAME).get()["relic"]


def test_the_core_shows_the_strings_and_bumps_the_view_on_a_new_snapshot(tmp_path):
    from server.al.theorycraft import codec
    from server.al.theorycraft.store import BuildStore
    from tc_eval_fixtures import EVAL_BUILD_XML
    bumps, ticks = [], {}
    core = types.SimpleNamespace(
        base_names=types.SimpleNamespace(path=tmp_path / "gamedata" / "base_items.json"),
        builds=BuildStore(tmp_path / "build.xml"),
        state=types.SimpleNamespace(bump_calc_rev=lambda: bumps.append(1)),
        add_tick=lambda name, fn: ticks.update({name: fn}))
    core.builds.load_code(codec.encode(EVAL_BUILD_XML))
    plug.attach(core)
    tick = ticks["tick_endgame_mods"]
    tick()
    assert not bumps
    directory = tmp_path / "gamedata"
    endgamemods.refresh(directory, _cache(directory))
    tick()
    tick()
    assert bumps == [1]
    ids = [r["id"] for r in core.builds.snapshot()["search_strings"]]
    assert ids[-2:] == ["tablet", "relic"]
