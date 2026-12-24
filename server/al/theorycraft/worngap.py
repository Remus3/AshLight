"""TC-WORN-GAP (decision 0106): the worn gear against the plan, per slot.

For every gear slot where the player filed a worn item (decision 0052) and
the active build plans an item, the worn item is swapped into the build's
slot through the calc (delta.item_delta, the same swap a press makes) and
the change is read as how far the worn item is behind the plan. Only Path
of Building's numbers are used (decision 0004): the DPS and EHP percent
changes and their decision 0024 blend; nothing is recomputed.

- pairs(): the (slot, worn item text) pairs, in model.SLOTS order; none
  while the build is planned too far above the character.
- measure(): one base calc and one swap per pair, at most MAX_CALLS calls
  and TIME_S seconds (inside R7, decisions 0024 and 0028); a cancel (a
  press) stops it before its next call. A swap PoB marks unusable (a weapon
  the main skill cannot use) or that fails is left out, never guessed; a
  failing base calc fails the read.
- rank(): the slots behind the plan by more than the 1 percent sidegrade
  band, worst blend first, at most MAX_SLOTS.
- result_key(): sha256 over the build XML, the pairs, the level band
  (kindler.level_band) and the PoB pin.

Nothing is fetched, written or sent; standard library only.
"""

import hashlib
import json
import time

from . import delta as delta_mod
from . import evaluate, kindler, model, worngear

MAX_CALLS = delta_mod.MAX_PROBES
TIME_S = 12.0  # the R7 warm press ceiling (decision 0028)
MAX_SLOTS = 3

FINAL, PARTIAL, FAILED, PENDING = "final", "partial", "failed", "pending"
WHY_CALLS, WHY_TIME, WHY_CANCEL = "calls", "time", "cancelled"


def pairs(build, store, character, level=None):
    """[(slot, worn item text)] for slots with a worn and a planned item
    the character could wear at `level` (evaluate.plan_item: none at all
    while the build is a plan too far ahead). Flask and charm slots are
    left out: DPS and EHP do not move for them."""
    if build is None or store is None:
        return []
    out = []
    for slot in model.SLOTS:
        if slot.startswith(("Flask", "Charm")) or \
                evaluate.plan_item(build, slot, level) is None:
            continue
        entry = store.entry(character, slot)
        if entry:
            out.append((slot, worngear.item_text(entry)))
    return out


def result_key(xml, slot_pairs, level, pin):
    doc = [xml or "", [list(p) for p in slot_pairs or ()], kindler.level_band(level),
           pin or ""]
    raw = json.dumps(doc, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def _gap(pct):
    """A percent change read as 'behind' (positive), 0 when ahead or unknown."""
    if pct is None or pct >= 0:
        return 0.0
    return round(-pct, 4)


def measure(calc, build, slot_pairs, blend=None, cancelled=None, clock=time.monotonic,
            max_calls=MAX_CALLS, time_s=TIME_S):
    """{"state", "why", "calls", "slots": [{"slot", "dps", "ehp", "score"}]}:
    dps / ehp are percent behind the plan (0 when not behind), score the
    blended percent change of wearing the worn item (negative: behind)."""
    doc = {"state": FAILED, "why": "", "calls": 0, "slots": []}
    start = clock()

    def stop():
        if cancelled is not None and cancelled():
            return WHY_CANCEL
        if doc["calls"] >= max_calls:
            return WHY_CALLS
        if clock() - start >= time_s:
            return WHY_TIME
        return None

    why = stop()
    if why is not None:
        doc["state"], doc["why"] = PARTIAL, why
        return doc
    doc["calls"] += 1
    try:
        base = delta_mod.outputs(calc, build)
    except Exception:  # noqa: BLE001 - any calc failure: a failed read
        doc["why"] = "calc"
        return doc
    for slot, text in slot_pairs or ():
        why = stop()
        if why is not None:
            doc["state"], doc["why"] = PARTIAL, why
            return doc
        doc["calls"] += 1
        try:
            d = delta_mod.item_delta(calc, build, slot, text, blend=blend, base=base)
        except Exception:  # noqa: BLE001 - unusable, implausible or failed: left out
            continue
        doc["slots"].append({"slot": slot, "dps": _gap(d["dps"]["pct"]),
                             "ehp": _gap(d["ehp"]["pct"]), "score": d["score_delta"]})
    doc["state"] = FINAL
    return doc


def rank(doc):
    """The slots behind the plan past the sidegrade band, worst first."""
    slots = [s for s in (doc or {}).get("slots") or ()
             if s["score"] < -delta_mod.SIDEGRADE_PCT]
    order = {s: i for i, s in enumerate(model.SLOTS)}
    slots.sort(key=lambda s: (s["score"], order.get(s["slot"], len(order))))
    return slots[:MAX_SLOTS]
