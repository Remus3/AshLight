"""AL loop review: the Tick's review, refute-round and commit methods as
ReviewMixin (LOOP-SPLIT-TICK, the plan 107 pattern of tools/loop_merge.py;
tools/al_loop.py re-exports every name here). Every side effect goes through
self.d (Deps). Stdlib only."""

import contextlib
from pathlib import Path

import al_lane
import lane_samples
from loop_base import (
    GATE_TIMEOUT_S, MARKER_RX, MAX_ROUNDS, NEED_RX, NOTE_HEAD, ROADMAP_REL, VERDICT_RX,
    VERIFY_EXTRA, _norm_path, ascii_text, epoch_of, read_json,
)
from loop_gatefail import foreign_only, gate_unknown
from loop_inbox import missing_ordered
from loop_load import load_of
from loop_prompts import fix_prompt, verify_prompt
from loop_roadmap import commit_body, commit_subject, is_duplicate, plan_titles, result_line

ROUND_LOG_CAP = 2000  # plan 129: chars kept per finding in a round_log entry
ROUND_LOG_MAX_FINDINGS = 10


SALVAGE_LINE = "salvaged: lane commit refused by hook"


def salvage_message(msg):
    """LOOP-SALVAGE-SUBJECT: the salvage commit keeps the lane commit's typed
    subject (tools/commit_subject.py) and carries the salvage fact as the
    first body line, so a salvaged row merges with no subject retype."""
    head, _, rest = (msg or "").partition("\n")
    body = rest.lstrip("\n")
    return f"{head}\n\n{SALVAGE_LINE}\n" + (f"\n{body}" if body else "")


# ---------------------------------------------------------------- review and commit

PARK_LINE = "gate-fail: "  # AL-W49-2: one commit body line per failing test id
PARK_SHORT_MAX = 48
PARK_FILE_MIN = 10  # less room than this for the file name: the test name alone
LOAD_LINE = "gate-load: "  # W51-AL-4: the load of a red that names no gate-fail line


def park_short(test_id):
    """A failing test id short enough for a WIP subject: the file's base
    name plus the test, at most PARK_SHORT_MAX. W51-AL-1: the file name is cut
    first (then left out), the test name only when it alone is too long."""
    path, sep, test = str(test_id).replace("\\", "/").partition("::")
    name = path.rsplit("/", 1)[-1]
    if len(name + sep + test) <= PARK_SHORT_MAX:
        return name + sep + test
    room = PARK_SHORT_MAX - len(sep + test)
    if room >= PARK_FILE_MIN:
        return name[:room - 3] + "..." + sep + test
    return test if len(test) <= PARK_SHORT_MAX else test[:PARK_SHORT_MAX - 3] + "..."


def gate_park_why(rec):
    """The commit-subject reason a red-gate item was parked for a session
    (LOOP-FAILED-PARK, LOOP-TRUNC), or None when it was not parked.
    AL-W49-2: a foreign park names its first failing test id (and how many
    more), so the WIP subject says the cause."""
    ids = rec.get("gate_foreign")
    if ids:
        more = f" +{len(ids) - 1}" if len(ids) > 1 else ""
        return f"gate-fail {park_short(ids[0])}{more}"
    if rec.get("gate_unknown"):
        return "gate-unknown red, no failing test ids"
    if rec.get("gate_unchanged"):
        return "tree unchanged since the last red gate"
    return None


class ReviewMixin:
    """d. a finished lane worktree: gates, verifier and fix rounds, the lane
    commit (salvaged under a keep ref when a hook refuses it). Needs the Tick's
    gate, spawn, route, blocked, step, dirty, merge, keep, orders and
    held_worktrees."""

    def process(self, rec):
        wt = Path(rec["worktree"])
        if rec["state"] in ("committed", "wave-hold", "electron-hold"):
            # LOOP-WAVE-HOLD: a wave-held record only merges (merge re-checks
            # the hold and parks it again while the folder is still held)
            return self.merge(rec)
        if not wt.is_dir() or not self.dirty(wt):
            if rec.get("rc") == 0 and self.blocked_marker(rec, wt):
                return
            if rec.get("rc") == 0:
                return self.end_no_change(rec)
            rec["state"] = "lost"
            self.items.put(rec)
            self.step(f"{rec['id']}: lost")
            return
        rounds = rec.get("rounds", 0)
        for key in ("gate_foreign", "gate_own", "gate_unknown", "gate_unchanged", "park_test",
                    "gate_load"):
            rec.pop(key, None)
        while True:
            # plan 129: after fix round 3 the review is still labelled round 3
            rnd = min(rounds + 1, MAX_ROUNDS)
            # LOOP-GATE-RERUN: the lane diff lets a cached foreign red run once more
            ok, detail = self.gate(wt, changed=lambda: self.changed_names(wt))
            findings = [] if ok else ["gates failed: " + detail]
            self.log_round(rec, rnd, "gates", findings)
            if not ok and load_of(detail):
                rec["gate_load"] = load_of(detail)  # W51-AL-4: of the last red gate
            elif not ok:
                rec.pop("gate_load", None)
            if not ok and (self.park_foreign(rec, detail, wt, findings)
                           or self.park_unknown(rec, detail)
                           or self.park_unchanged(rec)):
                break
            red_tree = None if ok else self.last_tree
            extra = self.extra_checks(rec, wt)
            self.log_round(rec, rnd, "extra_checks", extra)
            findings += extra
            if not findings:
                # plan 129: a clean tree after fix round 3 still gets one
                # review-only verifier pass; no producer answer follows it
                if self.blocked():
                    return  # retry next tick
                note = f"lane-review-{rec['id']}"
                line = self.spawn(verify_prompt(rec, rnd, self.last_tree),
                                  note=note, **self.route("verify", note),
                                  writes_code=False, cwd=wt, extra=VERIFY_EXTRA, kind="build",
                                  governor="queued", governor_timeout=GATE_TIMEOUT_S,
                                  timeout=GATE_TIMEOUT_S)
                if not line:
                    return  # refused or usage limit: backoff / next tick retries
                if line.get("rc") != 0:
                    # a crashed verifier is no verdict, but it is counted: after
                    # MAX_ROUNDS of them the item waits for the adjudicator
                    rec["verify_errors"] = rec.get("verify_errors", 0) + 1
                    rec["error"] = ascii_text(f"verifier rc={line.get('rc')} "
                                              f"{line.get('error') or ''}", 300)
                    self.log_round(rec, rnd, "verifier", [rec["error"]], always=True)
                    self.items.put(rec)
                    self.step(f"{rec['id']}: verifier failed "
                              f"{rec['verify_errors']}/{MAX_ROUNDS}")
                    if rec["verify_errors"] < MAX_ROUNDS:
                        return
                    rec["verdict"] = "adjudicate"
                    break
                m = VERDICT_RX.findall(line.get("result") or "")
                if m and m[-1].upper() == "PASS":
                    rec["verdict"] = "PASS"
                    self.log_round(rec, rnd, "verifier", [], always=True)
                    break
                findings = [(line.get("result") or "no verdict line")[-6000:]]
                self.log_round(rec, rnd, "verifier", findings)
            if rounds >= MAX_ROUNDS:
                # after round 3 the adjudicator rules (CLAUDE.md rule 7): the
                # loop never self-accepts; the item waits unmerged for a session
                rec["verdict"] = "adjudicate"
                break
            if self.blocked():
                return
            rounds += 1
            rec["rounds"] = rounds
            # LOOP-TRUNC: the red tree this fix round is sent for (park_unchanged)
            if red_tree:
                rec["red_tree"] = red_tree
            else:
                rec.pop("red_tree", None)
            self.items.put(rec)
            note = f"lane-build-{rec['id']}"
            # Order Nd11eb1 item 6: a fix round is a retry after a failure, sampled
            sampled = lane_samples.begin(self.d.main_tree, retry=True)
            line = self.spawn(fix_prompt(rec, rounds, findings), note=note,
                              **self.route("fix", note), writes_code=True, cwd=wt, extra=al_lane.CODE_EXTRA, kind="build",
                              governor="queued", governor_timeout=self.cfg["lane_timeout_s"],
                              timeout=self.cfg["lane_timeout_s"],
                              **({"session_id": sampled} if sampled else {}))
            lane_samples.finish(self.d.main_tree, sampled, rec["id"])
            if not line:
                return
            n = self.log_denied(rec, rounds, line)
            if n:
                self.step(f"{rec['id']}: fix round {rounds} had {n} denied call(s)")
        rec["rounds"] = rounds
        self.commit(rec, wt, ok)

    def park_foreign(self, rec, detail, wt, findings=None):
        """LOOP-FAILED-PARK (F-024): a red gate whose failing tests all lie
        outside the lane's diff AND all fail on main too ends the fix rounds
        where they stand (round 0 on the first gate): a fix round cannot
        repair a foreign break. The item is parked for a session (state
        adjudicate, WIP kept under a keep ref by commit()), never dropped.
        True when it parked.
        LOOP-PARK-FOREIGN-CAUSE: a file name outside the diff is not proof (a
        web/ change can turn a test of another file red). Every such id is run
        on main (Deps.main_reds); one that passes there is the lane's own
        break, so the fix rounds go on and the fix prompt names it. A main
        check that cannot tell (None) is doubt: not foreign, rounds go on."""
        ids = foreign_only(detail, self.changed_names(wt))
        if not ids:
            return False
        reds = None if self.dry else self.d.main_reds(ids)
        own = [i for i in ids if reds is None or i not in reds]
        if own:
            rec["gate_own"] = [ascii_text(i, 200) for i in own[:20]]
            why = ("could not be checked on main" if reds is None
                   else "pass on main and fail on this tree")
            note = ("gate failures outside the lane diff that " + why
                    + ", so this change broke them: " + ", ".join(own))
            if findings is not None:
                findings.insert(0, note)
            self.step(f"{rec['id']}: {len(own)} red(s) outside the diff {why}: fix rounds go on")
            return False
        rec["gate_foreign"] = [ascii_text(i, 200) for i in ids[:20]]
        rec["park_test"] = rec["gate_foreign"][0]  # AL-W49-2: the cause, by test id
        rec["verdict"] = "adjudicate"
        rec["error"] = ascii_text("gate failure outside the lane diff: " + ", ".join(ids), 300)
        self.step(f"{rec['id']}: gate failure outside the lane diff, parked "
                  f"after {rec.get('rounds', 0)} rounds")
        return True

    def park_unknown(self, rec, detail):
        """LOOP-TRUNC: a red pytest gate whose output names no failing test
        (gate_unknown) gives a fix round nothing to aim at: the item is parked
        for a session as gate-unknown (state adjudicate, WIP kept), never
        sent into a fix round. True when it parked."""
        if not gate_unknown(detail):
            return False
        rec["gate_unknown"] = True
        rec["verdict"] = "adjudicate"
        rec["error"] = ascii_text("gate-unknown: red gate with no failing test ids: "
                                  + (detail or "").splitlines()[0], 300)
        self.step(f"{rec['id']}: gate-unknown red (no failing test ids), parked "
                  f"after {rec.get('rounds', 0)} rounds")
        return True

    def park_unchanged(self, rec):
        """LOOP-TRUNC: a red gate on the same tree as the red verdict the last
        fix round was sent for means that round changed nothing; another round
        would reuse the same cached red. The item is parked for a session
        (state adjudicate, WIP kept). True when it parked."""
        tree = self.last_tree
        if not tree or rec.get("red_tree") != tree:
            return False
        rec["gate_unchanged"] = True
        rec["verdict"] = "adjudicate"
        rec["error"] = ascii_text(f"fix round left the tree unchanged since the last "
                                  f"red gate ({tree[:12]})", 300)
        self.step(f"{rec['id']}: tree unchanged since the last red gate, parked "
                  f"after {rec.get('rounds', 0)} rounds")
        return True

    @staticmethod
    def log_round(rec, rnd, source, findings, always=False):
        """Plan 129: keep what each refute round found on the loop item, so an
        adjudicator reads it instead of reconstructing it. ASCII, each finding
        capped (its tail: a verifier's verdict and findings end its reply)."""
        if not findings and not always:
            return
        entry = {"round": rnd, "source": source,
                 "findings": [ascii_text(f)[-ROUND_LOG_CAP:]
                              for f in findings[:ROUND_LOG_MAX_FINDINGS]]}
        if rec.get("rounds", 0) >= MAX_ROUNDS:
            entry["final"] = True  # the review-only pass after fix round 3
        rec.setdefault("round_log", []).append(entry)

    @classmethod
    def log_denied(cls, rec, rnd, line):
        """LANE-PY-DENIED: a lane or fix-round run's refused tool calls
        (al_lane.denied_tools) go on the round log as source "denied", so a
        'no change' after a denied probe reads as such; returns their count."""
        denied = al_lane.denied_tools(line)
        if denied:
            cls.log_round(rec, rnd, "denied", denied, always=True)
        return len(denied)

    @classmethod
    def record_ran(cls, rec, line, finished):
        """The lane worker's record of one finished lane run (state ran), its
        refused tool calls on the round log (LANE-PY-DENIED)."""
        rec.update(state="ran", worktree=line.get("worktree"), rc=line.get("rc"),
                   error=line.get("error"), finished=finished,
                   result=result_line(line.get("result")))
        cls.log_denied(rec, 0, line)

    def end_no_change(self, rec):
        """A lane that changed nothing ends as no-change. LOOP-NOCHANGE-OPEN
        (decision 0055 amendment 2026-11-24): on a row that is still open it
        is a refusal (a tool the lane lacks, say), retried up to MAX_ATTEMPTS,
        then a listed gave-up; never a silent done state."""
        rec["state"] = "no-change"
        if self.row_still_open(rec):
            rec.update(state="refused", error="no change, row still open")
        self.items.put(rec)
        self.step(f"{rec['id']}: {rec['state']}")

    def nothing_to_commit(self, wt):
        """W51-AL-3: True when the staged lane tree equals HEAD and no merge is
        in progress (a resolve run's merge commit is real with no diff)."""
        if self.dirty(wt):
            return False
        mh = self.d.git(["rev-parse", "-q", "--verify", "MERGE_HEAD"], wt)
        return mh.returncode != 0

    def row_still_open(self, rec):
        """LOOP-NOCHANGE-OPEN: True when rec is a plan item whose ROADMAP row
        (main tree, through the loader) is still open. A missing, closed or
        unreadable row keeps the plain no-change."""
        if rec.get("kind") != "plan":
            return False
        return any(r["id"] == rec["id"] and r["open"] for r in self.load_rows())

    def blocked_marker(self, rec, wt):
        """Plan 019 4a: True when this run's lane left a fresh `"status":
        "blocked"` progress marker (worktree first, then the main checkout)
        and the record is now blocked. Lane worktrees are reused, never
        cleaned, so a marker older than this run's dispatch is stale."""
        if rec.get("kind") != "plan":  # a resolve run is never a blocked plan
            return False
        rel = self.d.kit.PROGRESS_REL / f"p{rec['id']}-build.json"
        since = epoch_of(rec.get("dispatched"))
        for tree in (wt, self.d.main_tree):
            doc = read_json(Path(tree) / rel)
            if not isinstance(doc, dict) or doc.get("status") != "blocked":
                continue
            updated, needs = epoch_of(doc.get("updated")), doc.get("needs")
            if updated is None or not isinstance(needs, list) or not needs or \
                    not all(isinstance(n, str) and NEED_RX.match(n) for n in needs):
                self.step(f"{rec['id']}: malformed blocked marker ignored "
                          "(needs a row-id 'needs' list and a parsable 'updated')")
                continue
            if since is None or updated < since:
                self.step(f"{rec['id']}: stale blocked marker ignored")
                continue
            needs = list(dict.fromkeys(needs))
            rec.update(state="blocked", needs=needs,
                       blocked_runs=rec.get("blocked_runs", 0) + 1)
            self.items.put(rec)
            self.step(f"{rec['id']}: blocked on {', '.join(needs)}")
            return True
        return False

    def extra_checks(self, rec, wt):
        if rec.get("kind") == "resolve":
            return self.marker_checks(wt)
        if rec.get("kind") == "order":
            return self.order_checks(rec, wt)
        if rec.get("kind") == "self-fill":  # decision 0113: one row, tagged, no duplicate
            import loop_selffill
            return loop_selffill.selffill_checks(self.d.main_tree, wt)
        if rec.get("kind") != "deep-dive":
            return []
        main_titles = plan_titles(self.d.main_tree)
        new = {k: v for k, v in plan_titles(wt).items() if k not in main_titles}
        out = []
        cap = self.cfg["max_new_plans_per_day"]
        if len(new) > cap:
            out.append(f"{len(new)} new ROADMAP rows, cap is {cap} per day: "
                       f"keep the best {cap}")
        for k, title in sorted(new.items()):
            dup = is_duplicate(title, main_titles.values())
            if dup:
                out.append(f"row {k} '{title}' duplicates existing '{dup}': drop it")
        if not list((wt / "docs" / "research").glob(f"*-deep-dive-{rec['date']}.md")):
            out.append(f"missing docs/research/NNNN-deep-dive-{rec['date']}.md")
        return out

    def changed_names(self, wt):
        """Tracked changes vs HEAD plus untracked files of the lane worktree."""
        names = set()
        for args in (["diff", "HEAD", "--name-only", "-z"],
                     ["ls-files", "--others", "--exclude-standard", "-z"]):
            r = self.d.git(args, wt)
            if r.returncode == 0:
                names.update(n.replace("\\", "/") for n in r.stdout.split("\0") if n)
        return names

    def order_checks(self, rec, wt):
        """Plan 163: a FIX order whose ordered files are missing from the diff
        never reaches the verifier (keep-ref 9e52b0e passed with an empty app/
        diff). A file marked BLOCKED / NOT-APPLICABLE by path is exempt."""
        order = next((o for o in self.orders() if o["id"] == rec.get("id")), None)
        if order is None:
            return []
        name, text = order.get("note", ""), order.get("text", "")
        if self.fi.note_class(name, text[:NOTE_HEAD]) != "FIX":
            return []
        roadmap = Path(wt) / ROADMAP_REL
        road = roadmap.read_text(encoding="utf-8", errors="replace") \
            if roadmap.is_file() else ""
        miss = missing_ordered(text, self.changed_names(wt), road, order["id"],
                               lambda p: (Path(wt) / p).exists())
        return [f"FIX {order['id']}: ordered files missing from the diff: "
                f"{', '.join(miss)} - change them or mark each BLOCKED / "
                "NOT-APPLICABLE by path in the order's blocked-items section"] if miss else []

    def marker_checks(self, wt):
        """Plan 058: a resolve run must leave no conflict marker in any file it
        changed (the commit's `git add -A` would stage a marker as resolved)."""
        bad = []
        for name in sorted(self.changed_names(wt)):
            with contextlib.suppress(OSError):
                if MARKER_RX.search((Path(wt) / name).read_text(encoding="utf-8",
                                                                errors="replace")):
                    bad.append(name)
        return [f"conflict marker left in {', '.join(bad)}: resolve it"] if bad else []

    def commit(self, rec, wt, gates_ok):
        rounds = rec.get("rounds", 0)
        passed = rec.get("verdict") == "PASS"
        # the ROADMAP row is flipped in main at merge, never in the lane commit
        # (fix-0130: lane flips of adjacent rows collided on every parallel merge)
        # PUBREPO 1b: Conventional Commits subject; the label stays in the body
        why = gate_park_why(rec)
        foreign = not gates_ok and bool(why)
        if foreign:
            head = commit_subject(rec, wip=f"{why}, adjudicate")
        elif not gates_ok:
            head = commit_subject(rec, wip="gates failed, not merged")
        elif not passed:
            head = commit_subject(
                rec, wip=f"no verifier PASS after {MAX_ROUNDS}/{MAX_ROUNDS}, adjudicate")
        else:
            head = commit_subject(rec)
        load = "" if gates_ok else rec.get("gate_load") or ""  # W51-AL-4
        parks = "".join(f"{PARK_LINE}{i} {load}".rstrip() + "\n"
                        for i in rec.get("gate_foreign") or ()) if foreign else ""
        if load and not parks:
            parks = f"{LOAD_LINE}{load}\n"
        msg = (f"{head}{commit_body(rec)}{parks}"
               f"refute-rounds: {rounds}/{MAX_ROUNDS}\n"
               f"verifier: {rec.get('verdict', 'none')}\nloop item: {rec['id']}\n")
        rec["gates_ok"] = gates_ok  # a refused commit is salvaged with the same verdict
        r = self.d.git(["add", "-A"], wt)
        if r.returncode == 0:
            r = self.d.git(["commit", "-q", "-F", "-"], wt, input=msg)
        if r.returncode != 0:
            if self.nothing_to_commit(wt):  # asked only here: no git call on a good commit
                return self.end_no_change(rec)
            return self.commit_refused(rec, wt, r, msg)
        rec["commit"] = self.d.git(["rev-parse", "HEAD"], wt).stdout.strip()
        if not gates_ok or not passed:
            rec["state"] = "failed" if not gates_ok and not foreign else "adjudicate"
            # LOOP-FAILED-PARK: the WIP commit survives a re-claimed lane
            # worktree under refs/al/keep/<id> until a session rules on it
            self.keep(rec)
            self.items.put(rec)
            self.step(f"{rec['id']}: {rec['state']} after {rounds} rounds, WIP kept unmerged")
            return
        rec["state"] = "committed"
        self.items.put(rec)
        self.merge(rec)

    def commit_refused(self, rec, wt, r, msg):
        """fix-loop-stall: a refused lane commit (a pre-commit hook in the lane
        worktree, which runs the lane's own possibly stale tools) no longer
        parks staged work in the lane: the tree is kept as a commit under
        refs/al/keep/<id> and the worktree reset, so the dirty lowest lane
        index stops wedging every dispatch. Verified work then goes through
        merge(), whose main-side commit runs main's hooks over the same lines;
        anything else is failed, kept unmerged for a session."""
        why = ((r.stderr or "") + (r.stdout or "")).strip()
        rec["error"] = ascii_text(f"lane commit refused: {why[-260:]}", 300)
        if not self.salvage(rec, wt, msg):
            rec["state"] = "failed-dirty"
            self.items.put(rec)
            self.step(f"{rec['id']}: commit refused, salvage failed, worktree left dirty")
            return
        ok = rec.get("gates_ok") and rec.get("verdict") == "PASS"
        foreign = not rec.get("gates_ok") and bool(gate_park_why(rec))
        rec["state"] = "committed" if ok else "adjudicate" if foreign else "failed"
        self.items.put(rec)
        self.step(f"{rec['id']}: lane commit refused, work kept under {rec['keep_ref']}, "
                  f"lane worktree reset")
        if ok:
            self.merge(rec)

    def salvage(self, rec, wt, msg):
        g = self.d.git
        if g(["add", "-A"], wt).returncode != 0:
            return False
        tree = g(["write-tree"], wt)
        if tree.returncode != 0:
            return False
        parents = ["-p", "HEAD"]
        mh = g(["rev-parse", "-q", "--verify", "MERGE_HEAD"], wt)
        if mh.returncode == 0 and mh.stdout.strip():
            parents += ["-p", mh.stdout.strip()]
        c = g(["commit-tree", tree.stdout.strip(), *parents, "-F", "-"], wt,
              input=salvage_message(msg))
        if c.returncode != 0:
            return False
        rec["commit"] = c.stdout.strip()
        self.keep(rec)
        if not rec.get("keep_ref"):
            return False
        if mh.returncode == 0:
            g(["merge", "--abort"], wt)  # a resolve run's merge in progress
        return g(["reset", "-q", "--hard", "HEAD"], wt).returncode == 0

    def retry_refused(self):
        """fix-loop-stall backfill, idempotent: a failed-dirty record whose
        worktree still holds its staged work (and no other item's) re-runs
        commit(), which salvages it when the lane hook refuses again."""
        recs = self.items.all()
        for rec in recs.values():
            if rec.get("state") != "failed-dirty" or not rec.get("worktree"):
                continue
            wt = Path(rec["worktree"])
            others = self.held_worktrees({k: v for k, v in recs.items() if k != rec["id"]})
            if not wt.is_dir() or _norm_path(wt) in others or not self.dirty(wt):
                continue
            if self.dry:
                self.step(f"{rec['id']}: would retry the refused commit")
                continue
            self.commit(rec, wt, rec.get("gates_ok", rec.get("verdict") == "PASS"))
