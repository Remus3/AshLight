"""TC-ROT-XML (decision 0100 item 1): composed rotation copies of the
active build's Path of Building XML.

A copy differs from the build only in:
- `<Build mainSocketGroup>`: the skill group PoB treats as main;
- one `<Skill>` group of the active skill set set `enabled="false"` (an
  ablation);
- `<Input>` lines of the active config set for `enemyIsBoss`,
  `enemy<Element>Resist` and `conditionEnemy<Element>Exposure` (which
  exposure options PoB flag-gates is decided by the caller, decision 0100
  item 4; this module only writes the lines it is given);
- TC-CONFIG-HONEST (decision 0105): a PoB condition check box, an Input
  named `condition<Name>` (CONDITION_RE) set to a boolean. set_conditions()
  lists the ones the build's active config set ticks.

Every other byte is kept. The copy is then re-parsed and compared element
by element with the build plus exactly those edits (the decision 0089
pattern); any difference, an unknown input, a bad value or a layout this
module does not know gives None, never a guess. Pure text work: nothing is
fetched, run or written.
"""

import re

from . import model

BOSS_VALUES = ("None", "Boss", "Pinnacle")  # PoB's enemyIsBoss list
RESIST_ELEMENTS = ("Fire", "Cold", "Lightning", "Chaos")
EXPOSURE_ELEMENTS = ("Fire", "Cold", "Lightning")
RESIST_MIN = -200
RESIST_MAX = 200

BOSS_INPUT = "enemyIsBoss"
RESIST_INPUTS = tuple("enemy%sResist" % e for e in RESIST_ELEMENTS)
EXPOSURE_INPUTS = tuple("conditionEnemy%sExposure" % e for e in EXPOSURE_ELEMENTS)
INPUT_NAMES = (BOSS_INPUT,) + RESIST_INPUTS + EXPOSURE_INPUTS
# TC-CONFIG-HONEST: PoB's condition check boxes (ConfigOptions.lua vars
# "condition..."); an exposure name outside EXPOSURE_INPUTS stays refused
CONDITION_RE = re.compile(r"^condition[A-Z][A-Za-z0-9]{1,60}$")
_EXPOSURE_RE = re.compile(r"^conditionEnemy[A-Za-z]+Exposure$")


def is_condition(name):
    """True for a PoB condition check box name this module may write."""
    if not isinstance(name, str) or not CONDITION_RE.match(name):
        return False
    return not _EXPOSURE_RE.match(name) or name in EXPOSURE_INPUTS


def _tag_re(name):
    return re.compile(r"<" + name + r"(?=[\s/>])[^>]*>")


_CLOSE = {}


def _close_re(name):
    if name not in _CLOSE:
        _CLOSE[name] = re.compile(r"</" + name + r"\s*>")
    return _CLOSE[name]


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def input_attr(name, value):
    """(attribute, text) of one Input line as PoB saves it, or None for a
    name outside INPUT_NAMES or a value that does not fit it."""
    if name == BOSS_INPUT:
        return ("string", value) if value in BOSS_VALUES else None
    if name in RESIST_INPUTS:
        if _is_int(value) and RESIST_MIN <= value <= RESIST_MAX:
            return ("number", str(value))
        return None
    if name in EXPOSURE_INPUTS or is_condition(name):
        if isinstance(value, bool):
            return ("boolean", "true" if value else "false")
        return None
    return None


def set_conditions(xml):
    """The condition check boxes (is_condition) the build's active config
    set ticks: Input lines holding exactly a name and boolean="true", in
    file order, each name once. () with no config; None when `xml` is not
    a build."""
    if not isinstance(xml, str):
        return None
    try:
        model.parse(xml)
        root = model._root(xml)
    except (model.BuildError, model.ET.ParseError):
        return None
    cfg = root.find("Config")
    if cfg is None:
        return ()
    holder = model._active_set(cfg, "ConfigSet", "activeConfigSet")
    out = []
    for el in holder.findall("Input") if holder is not None else ():
        name = el.get("name")
        if (set(el.attrib) == {"name", "boolean"} and el.get("boolean") == "true"
                and is_condition(name) and name not in out):
            out.append(name)
    return tuple(out)


def _attrs(tag):
    """The attributes of one start tag's text, entities decoded."""
    body = tag[:-1]
    if body.endswith("/"):
        body = body[:-1]
    return model.ET.fromstring(body + "/>").attrib


def _set_attr(tag, name, value):
    """The start tag with attribute `name` set to `value` (a plain word),
    or None when the tag holds it more than once."""
    pat = re.compile(r"(\s" + name + r"\s*=\s*)(\"[^\"]*\"|'[^']*')")
    found = list(pat.finditer(tag))
    quoted = '"%s"' % value
    if len(found) > 1:
        return None
    if found:
        a = found[0]
        return tag[:a.start(2)] + quoted + tag[a.end(2):]
    head = re.match(r"<[A-Za-z_][\w.-]*", tag)
    return tag[:head.end()] + " " + name + "=" + quoted + tag[head.end():]


class _Span:
    """One element in the text: its start tag match and, unless it closes
    itself, the inner range and the end of its close tag."""

    def __init__(self, m, inner, end):
        self.m = m
        self.inner = inner  # (lo, hi) or None for a self-closing tag
        self.end = end


def _spans(xml, name, lo, hi):
    out = []
    for m in _tag_re(name).finditer(xml, lo, hi):
        if m.start() < (out[-1].end if out else lo):
            return None  # a start tag inside the element before it
        if m.group(0).endswith("/>"):
            out.append(_Span(m, None, m.end()))
            continue
        c = _close_re(name).search(xml, m.end(), hi)
        if c is None:
            return None
        out.append(_Span(m, (m.end(), c.start()), c.end()))
    return out


def _active(xml, spans, attr_value):
    """The span whose id equals the parent's active-set attribute, else
    the first (model._active_set)."""
    for s in spans:
        if _attrs(s.m.group(0)).get("id") == attr_value:
            return s
    return spans[0]


def _skill_holder(xml):
    """(lo, hi) of the active skill set's inside, or None."""
    sk = _spans(xml, "Skills", 0, len(xml))
    if not sk or len(sk) != 1 or sk[0].inner is None:
        return None
    lo, hi = sk[0].inner
    sets = _spans(xml, "SkillSet", lo, hi)
    if sets is None:
        return None
    if not sets:
        return lo, hi
    one = _active(xml, sets, _attrs(sk[0].m.group(0)).get("activeSkillSet"))
    return one.inner


def _input_line(name, value):
    attr, text = input_attr(name, value)
    return '<Input name="%s" %s="%s"/>' % (name, attr, text)


def _config_edits(xml, inputs):
    """Text edits [(lo, hi, text)] writing `inputs` (name -> value) into
    the active config set, or None."""
    names = sorted(inputs)
    lines = {n: _input_line(n, inputs[n]) for n in names}
    cfg = _spans(xml, "Config", 0, len(xml))
    if cfg is None or len(cfg) > 1:
        return None
    if not cfg:
        close = None
        for root in model.ROOTS:
            found = list(_close_re(root).finditer(xml))
            if len(found) == 1:
                close = found[0]
                break
        if close is None:
            return None
        body = "".join("\t\t" + lines[n] + "\n" for n in names)
        return [(close.start(), close.start(), "\t<Config>\n" + body + "\t</Config>\n")]
    holder = cfg[0]
    if holder.inner is not None:
        sets = _spans(xml, "ConfigSet", holder.inner[0], holder.inner[1])
        if sets is None:
            return None
        if sets:
            holder = _active(xml, sets, _attrs(cfg[0].m.group(0)).get("activeConfigSet"))
    tag = holder.m.group(0)
    if holder.inner is None:  # <Config/>: open it
        name = re.match(r"<([A-Za-z_][\w.-]*)", tag).group(1)
        opened = tag[:-2].rstrip() + ">"
        body = "".join(lines[n] for n in names)
        return [(holder.m.start(), holder.m.end(), opened + body + "</" + name + ">")]
    lo, hi = holder.inner
    found = _spans(xml, "Input", lo, hi)
    if found is None:
        return None
    by_name = {}
    for s in found:
        by_name.setdefault(_attrs(s.m.group(0)).get("name"), []).append(s)
    edits, added = [], []
    for n in names:
        have = by_name.get(n, [])
        if len(have) > 1 or (have and have[0].inner is not None):
            return None  # a doubled or non-empty Input line: no guess
        if have:
            edits.append((have[0].m.start(), have[0].end, lines[n]))
        else:
            added.append(lines[n])
    if added:
        tail = xml[lo:hi]
        indent = tail[len(tail.rstrip(" \t")):]  # the close tag's own indent
        body = "".join("\t" + line + "\n" + indent for line in added)
        edits.append((hi, hi, body))
    return edits


def _expected_tree(xml, main, disable, inputs):
    """The original element tree with the composed edits made in place."""
    root = model._root(xml)
    if main is not None:
        root.find("Build").set("mainSocketGroup", str(main))
    if disable is not None:
        skills = root.find("Skills")
        holder = model._active_set(skills, "SkillSet", "activeSkillSet")
        holder.findall("Skill")[disable - 1].set("enabled", "false")
    if inputs:
        cfg = root.find("Config")
        if cfg is None:
            cfg = model.ET.SubElement(root, "Config")
        holder = model._active_set(cfg, "ConfigSet", "activeConfigSet")
        for n in sorted(inputs):
            attr, text = input_attr(n, inputs[n])
            el = None
            for i in holder.findall("Input"):
                if i.get("name") == n:
                    el = i
            if el is None:
                el = model.ET.SubElement(holder, "Input")
            el.attrib.clear()
            el.set("name", n)
            el.set(attr, text)
    return root


def _ws(text):
    return "" if text is None or not text.strip() else text


def _same(a, b):
    if a.tag != b.tag or a.attrib != b.attrib:
        return False
    if _ws(a.text) != _ws(b.text) or _ws(a.tail) != _ws(b.tail):
        return False
    ka, kb = list(a), list(b)
    return len(ka) == len(kb) and all(_same(x, y) for x, y in zip(ka, kb))


def compose(xml, main=None, disable=None, inputs=None):
    """A rotation copy of build `xml`: `main` the 1-based skill group to
    make PoB's main group, `disable` the 1-based group of the active skill
    set to switch off, `inputs` {input name: value} for the active config
    set. None when an argument is out of range, `disable` is the main
    group, or the copy does not re-parse as exactly those edits."""
    if not isinstance(xml, str):
        return None
    inputs = dict(inputs or {})
    if any(input_attr(n, v) is None for n, v in inputs.items()):
        return None
    for v in (main, disable):
        if v is not None and (not _is_int(v) or v < 1):
            return None
    try:
        build = model.parse(xml)
    except model.BuildError:
        return None
    count = len(build.skills)
    if main is not None and main > count:
        return None
    if disable is not None:
        if disable > count:
            return None
        if disable == (main if main is not None else build.main_skill_index):
            return None  # switching the main group off is not an ablation
    try:
        edits = []
        if main is not None:
            tags = list(_tag_re("Build").finditer(xml))
            if len(tags) != 1:
                return None
            new = _set_attr(tags[0].group(0), "mainSocketGroup", str(main))
            if new is None:
                return None
            edits.append((tags[0].start(), tags[0].end(), new))
        if disable is not None:
            holder = _skill_holder(xml)
            if holder is None:
                return None
            groups = _spans(xml, "Skill", holder[0], holder[1])
            if groups is None or len(groups) != count:
                return None
            g = groups[disable - 1].m
            new = _set_attr(g.group(0), "enabled", "false")
            if new is None:
                return None
            edits.append((g.start(), g.end(), new))
        if inputs:
            more = _config_edits(xml, inputs)
            if more is None:
                return None
            edits.extend(more)
        edits.sort(key=lambda e: (e[0], e[1]))
        for (a_lo, a_hi, _), (b_lo, _bh, _) in zip(edits, edits[1:]):
            if b_lo < a_hi:
                return None
        out = xml
        for lo, hi, text in reversed(edits):
            out = out[:lo] + text + out[hi:]
        check = model.parse(out)
        want = _expected_tree(xml, main, disable, inputs)
        if not _same(want, model._root(out)):
            return None
    except (model.BuildError, model.ET.ParseError, IndexError, AttributeError):
        return None
    if main is not None and check.main_skill_index != main:
        return None
    return out
