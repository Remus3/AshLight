"""DEP-16: the release check client of the in-app update notice (decision 0065).

One read of the project's GitHub `releases/latest` every 6 h and at most 4
in any 24 h (REL-UPDATE-CHECK-6H, decision 0102 item 5; was 24 h), and only
while all three hold:

- the web-data opt-in is on (`enabled`, a callable read at call time;
  decision 0013: nothing hits the network while it is off);
- the player has acknowledged the opt-in wording that names the update
  check and the automatic apply (`acked` returns the acknowledged wording
  version; an opt-in given before WORDING_VERSION makes 0 requests until
  the player has seen the new sentence once, ruling Q-21);
- the repository constant is set: `<owner>/<name>` from the tracked
  config/public_repo.json the go-public address package writes; missing,
  empty or malformed = off, so nothing is requested before the address
  exists.

The request goes through server/al/webfetch only: host allow-list
api.github.com, the truthful AshLight User-Agent (no contact value is sent
to GitHub), never a cookie. A 304 against the cached ETag keeps the cached
answer and parses nothing; a 403 / 429 rate-limit reset time and a
Retry-After are honoured (the next read waits for the later of them and
the 6 h slot). Every attempt, failed or not, uses the slot's one read and
counts toward the 4 a day.

The trimmed answer (tag, flags, dates and the asset names, sizes, digests
and download URLs) is cached under `cache_dir` for the installer process
(DEP-17), which verifies and stages; this module never downloads an asset
and never applies anything. REL-CLOCK-SKEW (research 0066 F8): every
answer's HTTP Date minus local now is kept as clock_offset (bounded by
OFFSET_MAX_S; a missing or absurd Date keeps none) so the installer puts
apply_after on the server's clock. A pre-release never counts as newer than a
release. view() is the one snapshot shape; the core wiring, the
acknowledgement click and the Settings text are REL-UPDATE-WIRE.

REL-UPDATE-TRIGGER (F-077, DEP-17): maybe_start() and update_now() start
the installer's own `update --yes` process (paths.python_cmd: `<python>
boot.py server.al.install update --yes --home <home>`), hidden and at
below-normal priority, when the cached answer names a newer release that
is not staged yet. maybe_start (the core tick) runs only while the
release check is allowed (web data on, the wording acknowledged), the
"update_click_only" setting is off and the game is idle (decision 0029,
the log's staleness, never a process check), at most once a day per
version and never beside a run still going. update_now (the 'Update
now' POST) skips the idle gate and the click-only switch. A checkout (no
install home) never starts anything. The core only starts that process;
the installer downloads, verifies and stages, and this module still
fetches no asset.
"""

import email.utils
import json
import math
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from . import VERSION, jsonfile, paths, webfetch

# the opt-in sentence that names the update check; 2 = UX-WEBDATA-SENTENCE-TRUE
# (server/al/text/webdata.py: game data named, poe.ninja per copy kind);
# 3 = REL-UPDATE-CHECK-6H (decision 0102 item 5: the 6 h check and the
# apply while the player is not playing are named, so every earlier ack
# makes no request until the new sentence is acknowledged once)
WORDING_VERSION = 3
DAY_S = 24 * 3600
# REL-UPDATE-CHECK-6H (decision 0102 item 5): one read every 6 h, and never
# more than MAX_READS_DAY reads in any 24 h (a rolling count kept in the
# state file, so a clock that jumped or a stale next_at cannot add reads;
# the confirming read of REL-WITHDRAW-RECHECK counts and waits for it too)
CHECK_S = 6 * 3600
MAX_READS_DAY = 4
WAIT_MAX_S = 7 * DAY_S       # a reset or Retry-After further out is not believed
# REL-46-P2 (research 0066 F8): no stored next_at is ever further ahead than
# DAY_S + WAIT_MAX_S; one that is was written while the PC clock ran ahead,
# so the check is due now instead of frozen until the clock catches up
FUTURE_MAX_S = DAY_S + WAIT_MAX_S
# REL-CLOCK-SKEW (research 0066 F8): the server's clock offset (the answer's
# HTTP Date minus local now, seconds) is kept with the answer so the
# installer puts apply_after on the server's clock; an offset further out
# than this is absurd and kept as none (the local clock decides, as before)
OFFSET_MAX_S = 400 * DAY_S
API_HOST = "api.github.com"
ALLOWED_HOSTS = (API_HOST,)
MAX_BYTES = 1024 * 1024
STATE_NAME = "update_check.json"
STATE_MAX_BYTES = 256 * 1024
REPO_FILE = "public_repo.json"
REPO_MAX_BYTES = 4096
MAX_ASSETS = 32
TEXT_MAX = 200
URL_MAX = 512
NOTES_VERSIONS = 3
NOTES_TEXT_MAX = 600
CHANGELOG_MAX_BYTES = 2 * 1024 * 1024
UA_PURPOSE = "update check"
# REL-UPDATE-TRIGGER: the installer's update process
INSTALLER_MODULE = "server.al.install"
UPDATE_ARGS = ("update", "--yes")
CLICK_ONLY_KEY = "update_click_only"   # the Settings switch (local config)
RETRY_S = DAY_S              # one automatic start per version a day
# REL-DOWNLOAD-RESUME (research 0066 F1): after an automatic run that failed
# while downloading, or was deferred because the game woke (REL-UPDATE-AUTO-
# IDLE), the next automatic starts wait 1 h, then 4 h, then RETRY_S again
RETRY_SOON_S = (3600, 4 * 3600)
AUTO_ARG = "--auto"          # REL-UPDATE-AUTO-IDLE: the automatic start's flag
STATUS_DEFERRED = "deferred"  # the installer report's word (install/update.py)
BELOW_NORMAL = 0x00004000    # BELOW_NORMAL_PRIORITY_CLASS
NO_WINDOW = 0x08000000       # CREATE_NO_WINDOW
DETACHED = 0x00000008        # DETACHED_PROCESS
NEW_GROUP = 0x00000200       # CREATE_NEW_PROCESS_GROUP
# start answers (fixed words, never a path); WAITING is the automatic
# start's once-a-day hold and never reaches the POST
STARTED, RUNNING, OFF, CHECKOUT, CURRENT, STAGED, FAILED, WAITING = (
    "started", "running", "off", "checkout", "current", "staged", "failed", "waiting")
# REL-UPDATE-APPLY-NOW: the core's ask, in its runtime dir, that the desktop
# client applies the staged version now (app/client/launcher.js
# takeApplyRequest / applyNow); written after an 'Update now' click, and
# (REL-UPDATE-IDLE-APPLY, decision 0102 item 5) once per version when a due
# staged version meets an idle game, click-only off and no press held
APPLY_REQUEST = "apply_now.request"
# REL-UPDATE-IDLE-APPLY: the installer's due rule (install/switch.py
# STAGED_MIN, STAGED_FUTURE_MAX), mirrored in seconds because the core never
# imports the installer; tests/test_update_switch.py holds the two equal
STAGED_MIN_S = 3600.0
STAGED_FUTURE_MAX_S = 8 * DAY_S
IDLE_APPLY_EVERY_S = 60.0    # the core looks for a due staged version at most this often
# REL-APPLY-LOOP-BOUND: the idle apply's ask record (read_apply_asked) and
# its bounds; the end words app/client/launcher.js writeApplyEnd may add
APPLY_ASKED = "apply_asked.json"
APPLY_ASKED_MAX_BYTES = 4096
APPLY_ASK_MAX = 3
APPLY_ASK_GAP_S = 600.0
APPLY_END_WORDS = ("restarted", "busy", "rolled-back", "failed")
ASK, ASK_WAIT, ASK_CAPPED = "ask", "wait", "capped"
# REL-WITHDRAW-RECHECK (research 0070 F1): the answers of
# UpdateClient.confirmation; a due staged version is applied by an idle game
# only on CONFIRMED (an answer read at or after its due time still names it)
CONFIRMED, PULLED, NEED_READ, NO_READ = "confirmed", "pulled", "read", "no-read"

_REPO = re.compile(r"^(?!-)[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$")
_SEMVER = re.compile(
    r"^v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+[0-9A-Za-z.-]+)?$")
_HEAD = re.compile(r"^## \[([^\]]{1,40})\](?: - (\d{4}-\d{2}-\d{2}))?\s*$")
_ETAG = re.compile(r'^(W/)?"[\x21\x23-\x7e]{0,200}"$')


# ---------------------------------------------------------------- inputs

def clean_repo(value):
    """`<owner>/<name>` in GitHub's character set, else '' (off)."""
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not _REPO.match(value) or value.split("/")[1] in (".", ".."):
        return ""
    return value


def load_repo(path=None):
    """The repository constant from config/public_repo.json ('repo'), or ''
    when the file is missing, not JSON, or the value is malformed."""
    p = Path(path) if path is not None else paths.repo_root() / "config" / REPO_FILE
    doc = jsonfile.read_json(p, max_bytes=REPO_MAX_BYTES, kind=dict, default=None)
    return clean_repo((doc or {}).get("repo"))


def ack_ok(value):
    """True when the acknowledged wording version covers WORDING_VERSION.
    A bool, a string or a missing value is no acknowledgement."""
    return isinstance(value, int) and not isinstance(value, bool) and value >= WORDING_VERSION


def _call(value):
    return value() if callable(value) else value


# --------------------------------------------------------------- trigger

def update_command(root=None, environ=None):
    """The installer's update start in an installed copy, through the one
    command builder (DEP-06): [<pythonw>, <root>/boot.py,
    'server.al.install', 'update', '--yes', '--home', <home>]. None in a
    checkout, or for a home paths refuses: then nothing is ever started."""
    try:
        home = paths.install_home(environ)
    except paths.HomeRefused:
        return None
    if home is None:
        return None
    return paths.python_cmd(INSTALLER_MODULE, *UPDATE_ARGS, "--home", str(home),
                            windowless=True, root=root, environ=environ)


def creation_flags():
    """Hidden, detached, its own process group and below-normal priority
    on Windows; 0 elsewhere."""
    if os.name != "nt":
        return 0
    return DETACHED | NEW_GROUP | NO_WINDOW | BELOW_NORMAL


def spawn_hidden(argv, creationflags=0):
    """The default spawner: the child with no console and no inherited
    streams. Returns the Popen (tests inject their own spawner)."""
    return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, close_fds=True,
                            creationflags=creationflags)


def _alive(child):
    """True while a started child has not exited (its own poll())."""
    poll = getattr(child, "poll", None)
    if not callable(poll):
        return False
    try:
        return poll() is None
    except OSError:
        return False


# --------------------------------------------------------------- versions

def parse_version(text):
    """(major, minor, patch, prerelease ids tuple) of a SemVer text with an
    optional leading 'v', or None. Build metadata is dropped."""
    if not isinstance(text, str) or len(text) > 64:
        return None
    m = _SEMVER.match(text.strip())
    if not m:
        return None
    pre = tuple(m.group(4).split(".")) if m.group(4) else ()
    if any(p.isdigit() and len(p) > 1 and p[0] == "0" for p in pre):
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), pre


def _pre_key(pre):
    # SemVer 11: no pre-release sorts above any pre-release; numeric ids
    # below alphanumeric; numeric compared as numbers; shorter list first.
    if not pre:
        return (1,)
    return (0,) + tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre) + ((-1, 0, ""),)


def version_key(parsed):
    return parsed[:3] + (_pre_key(parsed[3]),)


def is_newer(latest, installed, latest_prerelease=False):
    """True when `latest` is a release (never a pre-release, by its SemVer
    text or the API flag) that sorts above `installed`."""
    a, b = parse_version(latest), parse_version(installed)
    if a is None or b is None or a[3] or latest_prerelease:
        return False
    return version_key(a) > version_key(b)


def due_at(apply_after, staged_at, now):
    """REL-WITHDRAW-RECHECK: the epoch second a staged version becomes due
    by the installer's own rule (see staged_due), or None when apply_after
    is unknown."""
    if not isinstance(apply_after, (int, float)) or isinstance(apply_after, bool):
        return None
    due = float(apply_after)
    if isinstance(staged_at, (int, float)) and not isinstance(staged_at, bool):
        floor = float(staged_at) + STAGED_MIN_S
        if floor - now <= STAGED_FUTURE_MAX_S:
            due = max(due, floor)
    return due


def staged_due(apply_after, staged_at, now):
    """REL-UPDATE-IDLE-APPLY: True when a staged version is due, by the
    installer's own rule (switch.apply with if_due): apply_after reached
    and, when staged_at is known and not more than STAGED_FUTURE_MAX_S
    ahead, STAGED_MIN_S after staged_at too. All epoch seconds; an unknown
    apply_after is never due."""
    due = due_at(apply_after, staged_at, now)
    return due is not None and now >= due


def names_version(latest, version):
    """REL-WITHDRAW-RECHECK: True when the trimmed latest answer is a
    stable release whose tag is exactly v<version>."""
    if not isinstance(latest, dict) or latest.get("prerelease") is True:
        return False
    tag = latest.get("tag")
    return isinstance(tag, str) and isinstance(version, str) and bool(version) \
        and tag == "v" + version


def withdrawn_by(latest, version):
    """REL-UPDATE-IDLE-APPLY: True when the cached releases/latest answer
    (`latest`, the trimmed dict) names a stable release older than the
    staged `version` (REL-UPDATE-WITHDRAW: the release was pulled). No
    answer, a pre-release answer or an unreadable tag decides nothing."""
    if not isinstance(latest, dict) or latest.get("prerelease") is True:
        return False
    a, b = parse_version(latest.get("tag")), parse_version(version)
    if a is None or b is None or a[3] or b[3]:
        return False
    return version_key(a) < version_key(b)


# ------------------------------------------------- idle apply ask record
# REL-APPLY-LOOP-BOUND: <runtime>/apply_asked.json {version, count, first_at,
# last_at} counts the idle apply's asks for one staged version, so a core
# that the failed apply restarts does not ask again at once. At most
# APPLY_ASK_MAX asks per local day (the day of first_at), APPLY_ASK_GAP_S
# apart; launcher.applyNow adds "result" (one of APPLY_END_WORDS) and
# "result_at" (epoch s). The 'Update now' click is never counted.

def _finite_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def _plain_version(value):
    return (isinstance(value, str) and len(value) <= 40 and not value.startswith("v")
            and parse_version(value) is not None)


def read_apply_asked(runtime):
    """The ask record in `runtime`, checked, or None (missing, over
    APPLY_ASKED_MAX_BYTES, not JSON, or a field of the wrong kind). An
    unknown result word reads as None; other keys are dropped."""
    doc = jsonfile.read_json(Path(runtime) / APPLY_ASKED, max_bytes=APPLY_ASKED_MAX_BYTES,
                             kind=dict)
    if not isinstance(doc, dict) or not _plain_version(doc.get("version")):
        return None
    count = doc.get("count")
    if not (isinstance(count, int) and not isinstance(count, bool) and 0 <= count <= 1000):
        return None
    if not (_finite_number(doc.get("first_at")) and _finite_number(doc.get("last_at"))):
        return None
    out = {"version": doc["version"], "count": count, "first_at": doc["first_at"],
           "last_at": doc["last_at"]}
    if "result" in doc:
        out["result"] = doc["result"] if doc["result"] in APPLY_END_WORDS else None
    if "result_at" in doc:
        out["result_at"] = doc["result_at"] if _finite_number(doc["result_at"]) else None
    return out


def _local_day(epoch):
    try:
        return time.localtime(epoch)[:3]
    except (OverflowError, OSError, ValueError):
        return None


def _todays(record, version, now):
    """The record when it is this version's and its count started on the
    local day of `now`, else None."""
    if not isinstance(record, dict) or record.get("version") != version:
        return None
    day = _local_day(record.get("first_at"))
    return record if day is not None and day == _local_day(now) else None


def ask_gate(record, version, now):
    """ASK, ASK_WAIT (under APPLY_ASK_GAP_S since the last ask, either way
    of the clock) or ASK_CAPPED (APPLY_ASK_MAX asks already on this local
    day) for an idle ask of `version` at `now`. The wait holds across
    midnight too."""
    if (isinstance(record, dict) and record.get("version") == version
            and _finite_number(record.get("last_at"))
            and abs(now - record["last_at"]) < APPLY_ASK_GAP_S):
        return ASK_WAIT
    rec = _todays(record, version, now)
    if rec is not None and rec["count"] >= APPLY_ASK_MAX:
        return ASK_CAPPED
    return ASK


def ended_busy(record):
    """True when the launcher wrote "busy" for the record's last ask: a
    result_at newer than last_at (AUDIT-61-IDLE-REASK)."""
    return (isinstance(record, dict) and record.get("result") == "busy"
            and _finite_number(record.get("result_at"))
            and _finite_number(record.get("last_at"))
            and record["result_at"] > record["last_at"])


def apply_capped(record, version, now):
    """True when the day's asks for `version` are used up (the Checks note)."""
    rec = _todays(record, version, now)
    return rec is not None and rec["count"] >= APPLY_ASK_MAX


def next_apply_asked(record, version, now):
    """The record after one more ask of `version` at `now`: a new count on
    another version or local day; a launcher result is dropped."""
    rec = _todays(record, version, now)
    if rec is None:
        return {"version": version, "count": 1, "first_at": now, "last_at": now}
    return {"version": version, "count": rec["count"] + 1, "first_at": rec["first_at"],
            "last_at": now}


# -------------------------------------------------------------- changelog

def changelog_notes(path=None, limit=NOTES_VERSIONS):
    """The newest `limit` version sections of the shipped CHANGELOG.md, each
    {"version", "date", "text"}: the hand-written lead when there is one,
    else the first bullet lines, cut at NOTES_TEXT_MAX characters. A
    missing or unreadable file gives []."""
    p = Path(path) if path is not None else paths.repo_root() / "CHANGELOG.md"
    try:
        if not p.is_file() or p.stat().st_size > CHANGELOG_MAX_BYTES:
            return []
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out, cur = [], None
    for line in lines:
        m = _HEAD.match(line)
        if m:
            if len(out) >= limit:
                break
            cur = {"version": m.group(1), "date": m.group(2), "lead": [], "items": [], "in_lead": False}
            out.append(cur)
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith("<!-- lead"):
            cur["in_lead"] = True
        elif s.startswith("<!-- /lead"):
            cur["in_lead"] = False
        elif cur["in_lead"] and s:
            cur["lead"].append(s)
        elif s.startswith("- "):
            cur["items"].append(s[2:].strip())
    notes = []
    for c in out:
        text = " ".join(c["lead"]) if c["lead"] else "; ".join(c["items"])
        if len(text) > NOTES_TEXT_MAX:
            text = text[:NOTES_TEXT_MAX - 3].rstrip() + "..."
        notes.append({"version": c["version"], "date": c["date"], "text": text})
    return notes


# ----------------------------------------------------------------- answer

def _text(value, cap=TEXT_MAX):
    if not isinstance(value, str):
        return None
    value = value.strip()
    if not value or len(value) > cap or not value.isascii():
        return None
    return value


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _parse_release(body):
    """The trimmed releases/latest answer, or None when it is not a usable
    release object (not JSON, no tag, a draft)."""
    try:
        doc = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    if not isinstance(doc, dict) or doc.get("draft") is True:
        return None
    tag = _text(doc.get("tag_name"), 64)
    if tag is None:
        return None
    assets = []
    for a in doc.get("assets") or []:
        if len(assets) >= MAX_ASSETS:
            break
        if not isinstance(a, dict):
            continue
        name = _text(a.get("name"))
        if name is None:
            continue
        assets.append({"name": name, "size": _int(a.get("size")),
                       "digest": _text(a.get("digest"), 100),
                       "url": _text(a.get("browser_download_url"), URL_MAX)})
    return {"tag": tag, "prerelease": doc.get("prerelease") is True,
            "published_at": _text(doc.get("published_at"), 40),
            "html_url": _text(doc.get("html_url"), URL_MAX), "assets": assets}


def _wait_s(headers, now):
    """Seconds the server asked us to wait (Retry-After, or a rate-limit
    reset with no requests left), at most WAIT_MAX_S; 0 when none."""
    waits = [webfetch.retry_after_s(headers, now, lo=0, hi=WAIT_MAX_S) or 0.0]
    remaining = webfetch.header(headers, "X-RateLimit-Remaining")
    reset = webfetch.header(headers, "X-RateLimit-Reset")
    reset = str(reset).strip() if reset is not None else ""
    # ASCII digits only: U+00B2 passes isdigit() but not int()
    # (over 12 digits is a far reset: the cap, never int() of a huge string)
    if str(remaining).strip() == "0" and reset.isascii() and reset.isdigit():
        epoch = float(int(reset)) if len(reset) <= 12 else now + WAIT_MAX_S
        waits.append(min(max(epoch - now, 0.0), float(WAIT_MAX_S)))
    return max(waits)


def clean_offset(value):
    """A clock offset in seconds when it is a finite number within
    OFFSET_MAX_S, else None (no offset: the local clock decides)."""
    v = _num(value)
    if v is None or not math.isfinite(v) or abs(v) > OFFSET_MAX_S:
        return None
    return v


def clock_offset(headers, now):
    """REL-CLOCK-SKEW: the answer's HTTP Date minus `now` (epoch seconds),
    bounded by clean_offset; None for a missing, unparsable, zoneless or
    absurd Date header."""
    raw = webfetch.header(headers, "Date")
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 64:
        return None
    try:
        when = email.utils.parsedate_to_datetime(raw.strip())
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if when is None or when.tzinfo is None:
        return None
    try:
        return clean_offset(when.timestamp() - float(now))
    except (OverflowError, OSError, ValueError):
        return None


def _num(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _clean_reads(value):
    """The state file's recent read times: finite, non-negative numbers
    only, the newest MAX_READS_DAY kept; anything else is dropped."""
    if not isinstance(value, list):
        return []
    out = [n for n in (_num(v) for v in value[-64:])
           if n is not None and math.isfinite(n) and n >= 0]
    return out[-MAX_READS_DAY:]


# ----------------------------------------------------------------- client

class UpdateClient:
    """The 6-hourly releases/latest read and its snapshot view.

    enabled: callable -> the web-data opt-in (read at call time).
    acked: callable -> the acknowledged opt-in wording version.
    repo: '<owner>/<name>', or None to read config/public_repo.json.
    fetch: webfetch transport fetch(method, url, headers, body); tests inject.
    clock: callable -> epoch seconds (used when tick() gets no `now`).
    cache_dir: folder for update_check.json (None: memory only).
    """

    def __init__(self, enabled, acked, repo=None, fetch=None, clock=time.time,
                 cache_dir=None, changelog=None, installed=VERSION, click_only=False,
                 command=update_command):
        self.enabled = enabled
        self.acked = acked
        # REL-UPDATE-TRIGGER: click_only (callable or bool) is the
        # "update_click_only" setting; command() the installer start, None
        # in a checkout
        self.click_only = click_only
        self.command = command
        self._child = None
        self._attempt = None     # (version, epoch s) of the last start
        self._soon = 0           # REL-DOWNLOAD-RESUME: retriable results in a row
        # its own lock: a start never waits on a release read in flight
        self._start_lock = threading.Lock()
        self.repo = load_repo() if repo is None else clean_repo(repo)
        self.fetch = fetch
        self.clock = clock
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.changelog = changelog
        self.installed = installed
        self._lock = threading.Lock()
        self.state = self._load()

    # state file ---------------------------------------------------------

    def state_file(self):
        return self.cache_dir / STATE_NAME if self.cache_dir is not None else None

    def _load(self):
        st = {"checked_at": None, "next_at": None, "etag": None, "latest": None,
              "error": None, "repo": self.repo, "clock_offset": None,
              # REL-WITHDRAW-RECHECK: the last read GitHub answered (200, 304
              # or 404), the end of a server wait (Retry-After or a
              # rate-limit reset) and the staged version whose one
              # confirming read was sent
              "ok_at": None, "wait_until": None, "confirm": None,
              # REL-UPDATE-CHECK-6H: the times of the last MAX_READS_DAY reads
              "reads": []}
        f = self.state_file()
        if f is None:
            return st
        doc = jsonfile.read_json(f, max_bytes=STATE_MAX_BYTES, kind=dict, default={})
        if doc.get("repo") != self.repo:
            return st  # another repository's answer is never reused
        st["checked_at"] = _num(doc.get("checked_at"))
        st["next_at"] = _num(doc.get("next_at"))
        latest = doc.get("latest")
        if isinstance(latest, dict) and _text(latest.get("tag"), 64):
            st["latest"] = latest
            etag = doc.get("etag")
            st["etag"] = etag if isinstance(etag, str) and _ETAG.match(etag) else None
        st["error"] = _text(doc.get("error"))
        st["clock_offset"] = clean_offset(doc.get("clock_offset"))
        st["ok_at"] = _num(doc.get("ok_at"))
        st["wait_until"] = _num(doc.get("wait_until"))
        st["reads"] = _clean_reads(doc.get("reads"))
        confirm = doc.get("confirm")
        st["confirm"] = confirm if isinstance(confirm, str) and _SEMVER.match(confirm) \
            and len(confirm) <= 64 else None
        return st

    def _save(self):
        f = self.state_file()
        if f is None:
            return
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            jsonfile.write_json(f, self.state)
        except OSError:
            pass  # next_at stays in memory: still one read per 6 h this run

    # gate ---------------------------------------------------------------

    def allowed(self):
        """True when a read may be made at all (enabled, acked, repo set)."""
        return bool(self.repo) and bool(_call(self.enabled)) and ack_ok(_call(self.acked))

    def reads_full(self, now):
        """REL-UPDATE-CHECK-6H: True while MAX_READS_DAY reads were made
        under DAY_S ago, either way (a clock set back cannot free the day; a
        read stamped far ahead by a clock that ran ahead is not counted, so
        the REL-46-P2 far-ahead rule still frees the check). A state with no
        read list (an older in-memory shape) has made none."""
        reads = self.state.get("reads") or []
        return sum(1 for t in reads if abs(now - t) < DAY_S) >= MAX_READS_DAY

    def due(self, now):
        if self.reads_full(now):
            return False
        nxt = self.state["next_at"]
        if nxt is None and self.state["checked_at"] is not None:
            nxt = self.state["checked_at"] + CHECK_S
        if nxt is not None and nxt - now > FUTURE_MAX_S:
            return True  # written under a clock that ran ahead (F8)
        return nxt is None or now >= nxt

    # the read -----------------------------------------------------------

    def url(self):
        return f"https://{API_HOST}/repos/{self.repo}/releases/latest"

    def tick(self, now=None):
        """Make the slot's one read when allowed and due. True when a request
        was sent. Never raises on network or answer trouble."""
        with self._lock:
            if not self.allowed():
                return False
            now = float(self.clock() if now is None else now)
            if not self.due(now):
                return False
            self._read(now, regular=True)
            return True

    def _read(self, now, regular):
        """One releases/latest GET (the caller holds self._lock and checked
        the gate). The regular read moves next_at 6 h on; the confirming
        read (REL-WITHDRAW-RECHECK) leaves the 6 h slot alone and only
        pushes next_at out for a server wait. Both honour Retry-After and a
        rate-limit reset (wait_until), send the same headers and save the
        state file, so the installer's withdraw check sees the answer."""
        headers = {"User-Agent": webfetch.user_agent(UA_PURPOSE),
                   "Accept": "application/vnd.github+json",
                   "X-GitHub-Api-Version": "2022-11-28"}
        if self.state["etag"] and self.state["latest"]:
            headers["If-None-Match"] = self.state["etag"]
        st = self.state
        st["checked_at"] = now
        st["reads"] = (list(st.get("reads") or []) + [now])[-MAX_READS_DAY:]
        if regular:
            st["next_at"] = now + CHECK_S
        try:
            fetch = self.fetch or webfetch.make_transport(MAX_BYTES)
            status, rh, body = webfetch.request("GET", self.url(), headers, ALLOWED_HOSTS,
                                                fetch=fetch, max_bytes=MAX_BYTES)
        except webfetch.FetchError as e:
            st["error"] = _text(f"request failed: {type(e).__name__}") or "request failed"
            self._save()
            return
        wait = _wait_s(rh, now)
        st["wait_until"] = now + wait if wait > 0 else None
        if regular:
            st["next_at"] = now + max(float(CHECK_S), wait)
        elif wait > 0:
            st["next_at"] = max(_num(st["next_at"]) or 0.0, now + wait)
        # REL-CLOCK-SKEW: every answer refreshes the offset; one with no
        # usable Date header clears it (the local clock decides)
        st["clock_offset"] = clock_offset(rh, now)
        if status == 304:
            st["error"] = None
            st["ok_at"] = now
        elif status == 200:
            rel = _parse_release(body or b"")
            if rel is None:
                st["error"] = "unreadable release answer"
            else:
                st["latest"] = rel
                etag = webfetch.header(rh, "ETag")
                st["etag"] = etag if isinstance(etag, str) and _ETAG.match(etag) else None
                st["error"] = None
                st["ok_at"] = now
        elif status == 404:
            st["latest"], st["etag"], st["error"] = None, None, None  # no release yet
            st["ok_at"] = now
        elif status in (403, 429):
            st["error"] = "refused or rate limited by GitHub"
        else:
            st["error"] = f"HTTP {int(status)}"
        self._save()

    # the confirming read (REL-WITHDRAW-RECHECK) ---------------------------

    def confirmation(self, version, due, now):
        """REL-WITHDRAW-RECHECK (research 0070 F1): may an idle game apply
        the staged `version`, due at epoch `due`? CONFIRMED when an answer
        GitHub gave at or after `due` still names v<version>; PULLED when
        such an answer names anything else (an older release, none, a
        newer one: the installer decides what to drop); NEED_READ when no
        such answer exists, the check is allowed, this version's one
        confirming read is unused and no server wait runs; NO_READ
        otherwise (web data off or the wording not acknowledged, the read
        used, a server wait): no apply by the idle game, the regular reads
        and the next client start stay the fallback. Memory only, no lock
        (the loop thread never waits on a read in flight)."""
        if not self.allowed() or not isinstance(version, str) or due is None:
            return NO_READ
        st = self.state
        ok_at = _num(st["ok_at"])
        if ok_at is not None and ok_at >= due:
            return CONFIRMED if names_version(st["latest"], version) else PULLED
        if st["confirm"] == version or self.reads_full(now):
            return NO_READ
        wait = _num(st["wait_until"])
        if wait is not None and now < wait and wait - now <= WAIT_MAX_S:
            return NO_READ
        return NEED_READ

    def confirm(self, version, due, now=None):
        """Make the one confirming releases/latest read for the staged
        `version` when confirmation() says NEED_READ (re-checked under the
        lock). The version is recorded as used before the request, so a
        failed read is not repeated; the state file keeps it across a core
        restart. True when a request was sent."""
        with self._lock:
            now = float(self.clock() if now is None else now)
            if self.confirmation(version, due, now) != NEED_READ:
                return False
            self.state["confirm"] = version
            self._read(now, regular=False)
            return True

    # the updater start (REL-UPDATE-TRIGGER) -----------------------------

    def cached_latest(self):
        """REL-UPDATE-IDLE-APPLY: the cached trimmed latest answer (a copy),
        or None while the repository constant is empty or nothing is cached.
        No lock, as newer_version: tick() holds it over the request and the
        loop thread must not wait on the network."""
        latest = self.state["latest"] if self.repo else None
        return dict(latest) if isinstance(latest, dict) else None

    def newer_version(self):
        """The X.Y.Z of the cached latest release when it is newer than the
        installed version (never a pre-release), else None."""
        latest = self.state["latest"] if self.repo else None
        tag = latest.get("tag") if isinstance(latest, dict) else None
        if not tag or not is_newer(tag, self.installed, bool(latest.get("prerelease"))):
            return None
        return tag[1:] if tag.startswith("v") else tag

    def running(self):
        """True while the update process this client started still runs."""
        return _alive(self._child)

    def retry_hold(self):
        """Seconds an automatic start of the attempted version waits after
        the last start: RETRY_SOON_S[n - 1] after n retriable results in a
        row (note_result), RETRY_S otherwise and once those are used up."""
        if 0 < self._soon <= len(RETRY_SOON_S):
            return RETRY_SOON_S[self._soon - 1]
        return RETRY_S

    def _held(self, version, now):
        return (self._attempt is not None and self._attempt[0] == version
                and 0 <= now - self._attempt[1] < self.retry_hold())

    def note_result(self, last):
        """REL-DOWNLOAD-RESUME (research 0066 F1), from the core when a run
        it started has ended. `last`: the installed copy's last update
        result ({"action", "status", "version"[, "stage"]}, the core's
        install facts). A result for the attempted version that failed at
        stage 'download' or was deferred (the game was not idle) is
        retriable: the next automatic start comes sooner. Any other result
        goes back to the once-a-day hold."""
        if not isinstance(last, dict):
            last = {}
        retriable = last.get("action") == "update" and (
            last.get("status") == STATUS_DEFERRED
            or (last.get("status") == FAILED and last.get("stage") == "download"))
        with self._start_lock:
            if self._attempt is None:
                return
            if retriable and last.get("version") != self._attempt[0]:
                retriable = False
            self._soon = self._soon + 1 if retriable else 0

    def _start(self, now, spawn, staged, auto):
        """Start the installer's update process once; one fixed word."""
        if not self.allowed():
            return OFF
        if _alive(self._child):
            return RUNNING
        version = self.newer_version()
        if version is None:
            return CURRENT
        if auto and self._held(version, now):
            return WAITING
        cmd = self.command() if callable(self.command) else None
        if not cmd:
            return CHECKOUT
        try:
            done = _call(staged)
        except Exception:  # noqa: BLE001 - an unreadable staged list reads as none
            done = None
        if done == version:
            return STAGED
        if self._attempt is None or self._attempt[0] != version:
            self._soon = 0
        self._attempt = (version, now)
        # REL-UPDATE-AUTO-IDLE (research 0066 F4): the automatic start is not
        # a click; --auto makes the installer re-check game_idle before the
        # download and the self-test. 'Update now' stays a click.
        argv = list(cmd) + ([AUTO_ARG] if auto else [])
        try:
            self._child = (spawn or spawn_hidden)(argv, creationflags=creation_flags())
        except (OSError, ValueError):
            self._child = None
            return FAILED
        return STARTED

    def maybe_start(self, now, idle, spawn=None, staged=None):
        """ZERO-CLICK, from the core tick: start the installer's update
        process when the check is allowed, the click-only switch is off,
        the game is idle (`idle`: the core's game_idle, exactly True) and
        a newer release is known and not staged (`staged`: callable -> the
        staged version or None, read only right before a start). At most
        one automatic start per version every retry_hold() (RETRY_S, or
        sooner after a retriable result), never beside a run still going;
        the command carries AUTO_ARG. True when it started one."""
        now = float(now)
        with self._start_lock:
            # the cheap memory checks first: the tick calls this every pass
            if idle is not True or _alive(self._child):
                return False
            version = self.newer_version()
            if version is None or self._held(version, now):
                return False
            if bool(_call(self.click_only)):
                return False
            return self._start(now, spawn, staged, auto=True) == STARTED

    def update_now(self, spawn=None, staged=None, now=None):
        """'Update now' (the player's click): the same start without the
        idle gate, the click-only switch and the once-a-day hold; still
        nothing while web data is off or its wording is not acknowledged,
        in a checkout, with no newer release, with it staged already or
        beside a run still going. Returns one fixed word: started,
        running, off, checkout, current, staged or failed."""
        with self._start_lock:
            when = float(self.clock() if now is None else now)
            return self._start(when, spawn, staged, auto=False)

    # the snapshot view --------------------------------------------------

    def view(self):
        """The one snapshot shape: installed, latest, newer, prerelease,
        notes (newest 3 versions of the shipped CHANGELOG.md), releases_url
        (None while the repository constant is empty), checked_at,
        next_at, error and ack_needed."""
        with self._lock:
            latest = self.state["latest"] if self.repo else None
            tag = latest.get("tag") if latest else None
            pre = bool(latest.get("prerelease")) if latest else False
            parsed = parse_version(tag) if tag else None
            enabled = bool(_call(self.enabled))
            return {
                "installed": self.installed,
                "latest": tag[1:] if parsed and tag.startswith("v") else tag,
                "newer": bool(tag) and is_newer(tag, self.installed, pre),
                "prerelease": pre or bool(parsed and parsed[3]),
                "notes": changelog_notes(self.changelog),
                "releases_url": f"https://github.com/{self.repo}/releases" if self.repo else None,
                "checked_at": self.state["checked_at"] if self.repo else None,
                "next_at": self.state["next_at"] if self.repo else None,
                "error": self.state["error"] if self.repo else None,
                "ack_needed": bool(self.repo) and enabled and not ack_ok(_call(self.acked)),
            }
