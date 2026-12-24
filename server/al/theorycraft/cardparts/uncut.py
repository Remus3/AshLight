"""TC-UNCUT-GEM (research 0064 G2, decision 0094): uncut gem advice.

A card part (TC-CARD-PARTS). On an item-check press of an Uncut Skill,
Support or Spirit Gem of level N it names the loaded build's gems of that
kind that a level N cut can make and that the build does not show as
socketed at that level yet (theorycraft/gemadvice.py: the press's own
text, the build's gems, the cached gems snapshot). The build is the
Kindler stage the Progression view shows while a plan is its source (ctx
"plan_gems", a callable the plug server/al/plug/gemadvice.py adds; a plan
in use is also composed into ctx "build", whose level 20 gems are for
scoring and not sockets), else the pasted PoB build. No
build or no snapshot adds nothing.

Value: the gemadvice.cut_options answer (the field list is there). "gems"
can be claimed; "unchecked" can not, and "inferred" names its gems whose
cut is AshLight's reading.

Words: dashboard notes only (server/al/text/gemadvice.py, copy sheet
docs/design/copy/gemadvice.md); the verdict word, tone and head are left
alone, so no design 0001 section 9 word is added. Nothing here reads the
clipboard or sends anything anywhere.
"""

from ...text import gemadvice as gemwords
from .. import gemadvice

NAME = "uncut"
ORDER = 25  # after keep (20): an item part


def _table(ctx):
    """The snapshot table: the core's (ctx "gem_table", its own cache
    path), else the sidecar cache's."""
    fn = ctx.get("gem_table")
    if callable(fn):
        try:
            return fn()
        except Exception:  # noqa: BLE001 - no table then means no advice
            return None
    return gemadvice.index()


def _gems(ctx):
    fn = ctx.get("plan_gems")
    try:
        got = fn() if callable(fn) else None
    except Exception:  # noqa: BLE001 - no plan then means the pasted build
        got = None
    if isinstance(got, list) and got:
        return got
    return gemadvice.pob_gems(ctx.get("build"), ctx.get("level"))


def compute(ctx):
    if not isinstance(ctx, dict) or gemadvice.parse_uncut(ctx.get("text")) is None:
        return None
    gems = _gems(ctx)
    if not gems:
        return None
    tab = _table(ctx)
    if not tab:
        return None
    return gemadvice.cut_options(ctx["text"], gems, tab)


def words(value, card, out):
    out["notes"].extend(gemwords.cut_notes(value))
