"""Shared helpers of the tree-spec tests (decision 0089): a synthetic PoB2
build XML with several tree specs, and one level-up event."""


def spec_xml(titles, active, level=60):
    specs = []
    for i, title in enumerate(titles):
        attr = "" if title is None else f' title="{title}"'
        nodes = ",".join(str(100 * (i + 1) + n) for n in range(i + 2))
        specs.append(f'\t\t<Spec{attr} treeVersion="0_3" classId="1" ascendClassId="0" '
                     f'nodes="{nodes}">\n'
                     f'\t\t\t<URL>https://example.org/tree/spec{i + 1}</URL>\n'
                     f'\t\t</Spec>\n')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<PathOfBuilding2>\n'
            f'\t<Build level="{level}" className="Monk" ascendClassName="None"/>\n'
            f'\t<Tree activeSpec="{active}">\n' + "".join(specs) + "\t</Tree>\n"
            '\t<Notes>A &lt;Tree activeSpec="9"&gt; line in the notes</Notes>\n'
            "</PathOfBuilding2>\n")


def lvl(name, n, at=1.0):
    return {"type": "level_up", "character": name, "class": "Monk", "level": n,
            "recv_ts": at}
