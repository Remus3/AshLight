"""Shared gem unlock fakes (GEM-LEVEL): invented gems and levels, and the full
core fixtures with a pasted build or a generated Kindler plan."""

import json

import pytest

from server.al import parser


def _level(level, who="Emberwright"):
    return (f"2026/11/16 20:00:01 900 1a2b3c4d [INFO Client 4242] : "
            f"{who} (Witch) is now level {level}")


def _xml(*gems, disabled=()):
    rows = "".join(
        f'<Gem nameSpec="{g}" level="1" enabled="{"false" if g in disabled else "true"}"/>'
        for g in gems)
    return ('<PathOfBuilding2><Build level="1" className="Witch"/>'
            '<Tree activeSpec="1"><Spec nodes=""/></Tree>'
            f'<Skills><Skill enabled="true">{rows}</Skill></Skills></PathOfBuilding2>')


def _doc(tiers, supports=(), minions=()):
    """A gems snapshot with the export's own field names (decision 0094
    amendment; the values are invented): {name: crafting_level}."""
    return {f"Metadata/Items/Gems/{'Support' if n in supports else 'Skill'}Gem{i}": {
        "base_item": {"display_name": n, "release_state": "released"},
        "crafting_level": lv, "crafting_types": ["Elemental"] if lv else None,
        "gem_type": "support" if n in supports else "active",
        "tags": ["persistent"] if n in minions else ["spell"]}
        for i, (n, lv) in enumerate(tiers.items())}


# a synthetic curve of PoB's shape: gem level 5 needs character level 14
CURVE = {2: 2, 3: 5, 4: 9, 5: 14, 6: 15, 7: 20, 8: 24}
DOC = _doc({"Frost Bomb": 5, "Flame Wall": 5, "Spark": 1, "Arcane Surge": 6, "Ice Nova": 5,
            "Bone Archer": 5, "Sharp Edge": 5}, supports=("Sharp Edge",),
           minions=("Bone Archer",))


class _Levels:
    def __init__(self, curve=CURVE):
        self.curve, self.reads = curve, 0

    def get(self):
        self.reads += 1
        return self.curve


RELOG = {"type": "char_select"}


@pytest.fixture
def full(tmp_path):
    """The real core with two characters: Emberwright (Witch) with Flame Wall
    pasted, Frostwright with Frost Bomb; both gems open at level 14. Only the
    snapshot, the curve and the switch of the calc are stand-ins."""
    from server.al.core import Core
    from server.al.theorycraft import codec
    log = tmp_path / "Client.txt"
    log.write_bytes(b"")
    cache = tmp_path / "rt" / "gamedata"
    cache.mkdir(parents=True)
    (cache / "gems.json").write_text(json.dumps(DOC), encoding="utf-8")
    core = Core(runtime=tmp_path / "rt", log_path=str(log), tail=False)
    try:
        core.gem_unlock.path = cache / "gems.json"
        core.gem_unlock.levels = _Levels()
        core.tc_calc_enabled = lambda: True
        core.say = lambda *events: [core.state.apply(dict(
            e if isinstance(e, dict) else parser.parse_line(e),
            recv_ts=core.state._clock())) for e in events]
        for who, gem in (("Emberwright", "Flame Wall"), ("Frostwright", "Frost Bomb")):
            core.say(RELOG, _level(12, who))
            core.tick_all()
            core.builds.load_code(codec.encode(_xml(gem)))
            core.tick_all()
        yield core
    finally:
        core.close()


@pytest.fixture
def kindled(full):
    """The full core after Emberwright generated a Kindler plan (its stages
    hold Hammer Swing and Ground Crack, both open at level 14)."""
    import build_source_util as util
    gems = _doc({"Hammer Swing": 5, "Ground Crack": 5, "Flame Wall": 5, "Frost Bomb": 5})
    full.gem_unlock.path.write_text(json.dumps(gems) + " ", encoding="utf-8")
    full.kindler.sources = full.kindler_plan.sources = util.FixedSources(util.kindler_inputs())
    full.tc_calc = util.CountCalc()
    full.say(RELOG, _level(13, "Emberwright"))
    full.tick_all()
    full.tab = full.gen_builds.add(cls="Warrior")
    full.kindler.generate(full.tab, wait=True)
    full.tick_all()
    full.use = lambda: util.post_source(full, {"use": "kindler", "id": full.tab})
    return full


def _pass(core):
    core.progression._next_full = 0.0
    core.tick_all()
