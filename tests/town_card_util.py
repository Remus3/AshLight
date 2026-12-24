"""Shared town card fakes (TOWN-CARD-FIX): an invented area graph, invented log
lines and a session fed through the real parser. No game file is read."""

from server.al import parser, resume, zoneguide
from server.al.state import SessionState

SHIPPED = zoneguide.load()
T0 = 70000.0
OPEN = "2026/11/16 20:00:00 ***** LOG FILE OPENING *****"

# area id: (name, level, linked area ids); a town id holds "_town"
AREAS = {
    "G1_1": ("The Riverbank", 1, ["G1_town"]),
    "G1_town": ("Clearfell Encampment", 15, ["G1_1", "G1_2", "G2_1"]),
    "G1_2": ("Clearfell", 2, ["G1_town", "G1_3", "G1_4"]),
    "G1_3": ("Mud Burrow", 3, ["G1_2"]),
    "G1_4": ("The Grelwood", 4, ["G1_2", "G1_5", "G1_6"]),
    "G1_5": ("The Red Vale", 5, ["G1_4"]),
    "G1_6": ("The Grim Tangle", 6, ["G1_4", "G1_7"]),
    "G1_7": ("Cemetery of the Eternals", 7, ["G1_6", "G1_8", "G1_9", "G1_11"]),
    "G1_8": ("Mausoleum of the Praetor", 8, ["G1_7"]),
    "G1_9": ("Tomb of the Consort", 8, ["G1_7"]),
    "G1_11": ("Hunting Grounds", 10, ["G1_7"]),
    "G1_12": ("Freythorn", 11, []),
    "G1_15": ("Ogham Manor", 15, []),
    "G2_1": ("Vastiri Outskirts", 16, ["G1_town", "G2_town"]),
    "G2_town": ("The Ardura Caravan", 32, ["G2_1", "G2_10_1", "G2_3", "G2_2", "G2_13",
                                           "G2_4_1", "G2_5_1", "G2_6", "G2_8"]),
    "G2_10_1": ("Mawdun Quarry", 17, ["G2_town", "G2_10_2"]),
    "G2_10_2": ("Mawdun Mine", 18, ["G2_10_1"]),
    "G2_3": ("The Halani Gates", 20, ["G2_town", "G2_2"]),
    "G2_2": ("Traitor's Passage", 19, ["G2_town", "G2_3"]),
    "G2_13": ("Trial of the Sekhemas", 22, ["G2_town"]),
    "G2_4_1": ("Keth", 21, ["G2_town", "G2_4_2"]),
    "G2_4_2": ("The Lost City", 22, ["G2_4_1", "G2_4_3"]),
    "G2_4_3": ("Buried Shrines", 23, ["G2_4_2"]),
    "G2_5_1": ("Mastodon Badlands", 21, ["G2_town"]),
    "G2_6": ("Valley of the Titans", 21, ["G2_town", "G2_7"]),
    "G2_7": ("The Titan Grotto", 22, ["G2_6"]),
    "G2_8": ("Deshar", 28, ["G2_town"]),
    "G3_1": ("Sandswept Marsh", 33, ["G2_town", "G3_town"]),
    "G3_town": ("Ziggurat Encampment", 44, ["G3_1", "G3_3"]),
    "G3_3": ("Jungle Ruins", 34, ["G3_town", "G3_4"]),
    "G3_4": ("The Venom Crypts", 35, ["G3_3"]),
    "G4_town": ("Kingsmarch", 53, []),
    "G4_1_1": ("Isle of Kin", 46, ["G4_town"]),
    "G5_1": ("Oriath Harbour", 54, ["G5_town"]),
    "G5_town": ("The Hideaway", 60, ["G5_1", "G5_2"]),
    "G5_2": ("Slums of Theopolis", 54, ["G5_town"]),
    "G5_16": ("Square of the Saviour", 60, ["G6_town"]),
    "G6_town": ("All That Remains", 64, ["G5_16", "G6_1"]),
    "G6_1": ("Corrupted Expanse", 61, ["G6_town"]),
}
GRAPH = zoneguide.graph_from_doc({
    k: {"name": n, "connections": links, "is_town": "_town" in k, "has_waypoint": True}
    for k, (n, _lv, links) in AREAS.items()})


def _up(level, name="Emberwright"):
    return (f"2026/11/16 20:00:01 900 1a2b3c4d [INFO Client 4242] : {name} (Witch) "
            f"is now level {level}")


def _go(area_id, level=None, name=None):
    row = AREAS.get(area_id, (name, level, ()))
    return [f"2026/11/16 20:00:04 1200 2b3c4d5e [DEBUG Client 4242] Generating level "
            f"{level or row[1]} area \"{area_id}\" with seed 1234567",
            f"2026/11/16 20:00:05 1300 2b3c4d5e [INFO Client 4242] [SCENE] Set Source "
            f"[{name or row[0]}]"]


def _route(*ids):
    return [line for i in ids for line in _go(i)]


def _state(graph=GRAPH):
    st = SessionState(clock=lambda: T0)
    st.set_zone_guide(guide=SHIPPED, graph=graph)
    return st


def _feed(st, *lines):
    for line in lines:
        ev = parser.parse_line(line)
        assert ev is not None, line
        ev["recv_ts"] = T0
        st.apply(ev)
    return st.snapshot()


RELOG = ("2026/11/16 20:00:06 1400 2b3c4d5e [INFO Client 4242] Async connecting to "
         "fra01.login.pathofexile2.com:20481")
OLD = "Emberwright"
ALT = "Birchling"


def _restart(tmp_path, lines, saved=None):
    """A core start on this log: the saved visits, then the resume scan."""
    log = tmp_path / "Client.txt"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    st = _state()
    st.load_visits(saved or {})
    st.restore(resume.state_fields(resume.scan(log), now=T0))
    return st
