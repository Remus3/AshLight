"""Wiring: consent -> tailer -> parser -> bus -> state.

Decision 0003: the tailer never starts until the user's opt-in is recorded in
ops/runtime/consent.json. Revoking consent stops it.

Decision 0071 (RUN-LEDGER-CONSENT): the parse ledger has its own opt-in, the
"ledger" key of the same file, never implied by the Client.txt opt-in; it
can be given only while the Client.txt opt-in is on, and revoking either
one turns it off and deletes ops/runtime/logshapes.json.
"""

import datetime as _dt
import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path

from . import (
    VERSION,
    acl,
    acts,
    campaign,
    diag,
    layout,
    logfile,
    ninja,
    parser,
    paths,
    ports,
    price,
    pricebook,
    pricewatch,
    procs,
    resume,
    runhistory,
    settingsio,
    tradestats,
    underlevel,
    upgrade,
    webfetch,
    zoneguide,
)
from . import metrics  # RUN-METRICS-SITES (decision 0067): press counters
from . import hints, mapladder  # NEWBIE-HINTS, UTIL-MAP-LADDER
from . import exitrecord  # OBS-CRASH: last-exit.json, client-exit.json
from . import hotkeys  # HOTKEYS-LIVE (decision 0058, OVL-KEYS-CORE)
from . import hotreload  # HOT-RELOAD (decision 0042)
from . import jsonfile  # RUN-DURABLE-STORES (F-014): .bak, Saver
from . import overlayview  # OVL-CARD-SLOT (F-118)
from . import playernotes  # PLAY-F-186A (decision 0074)
from . import plug  # RUN-SEAMS (decision 0056)
from . import savedsearches  # UTIL-SAVED-SEARCHES (decision 0036 amendment)
from .text.price import press_outcome
from .text import webdata as webdata_text  # UX-WEBDATA-SENTENCE-TRUE
from . import diag_data, leagues  # DATA-DIAG-SEAM, DATA-LEAGUE-PICKER-API
from . import pricerefresh  # DATA-PRICE-REFRESH-CORE (F-036)
from . import summary as summary_mod
from . import updates  # REL-UPDATE-WIRE (decision 0065): the release check
from .bus import EventBus
from .state import EMPTY_CLIPBOARD, SessionState
from .theorycraft import basetypes
from .theorycraft import calcwire, health, pobout, skillsplit
from .theorycraft import item as item_mod
from .theorycraft import live as tc_live
from .theorycraft import pobconfig  # TC-ROT-GATES (decision 0100)
from .theorycraft import pobtext
from .theorycraft import press as tc_press
from .theorycraft import refused
from .theorycraft import shareurl
from .theorycraft import store as build_store
from .theorycraft import treedata
from .theorycraft import weights as weights_mod
from .theorycraft import worngear


def _utc_now():
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_private(path, text, backup=False):
    """Write text (ASCII, LF) through the hardened jsonfile helper (unique
    temp, fsync, retried replace; F-014), then restrict it to the owner
    where the OS allows (0600). backup=True also keeps one `.bak` of it
    (the consent record); the token file keeps none (RUN-DURABLE-STORES:
    a second copy of a secret buys nothing, a new one is made each start)."""
    path = Path(path)
    jsonfile.write_text(path, text, backup=backup)
    for p in ((path, jsonfile.bak_path(path)) if backup else (path,)):
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass


# TEST-E2E: how often a consented core without a running tailer looks at
# the configured Client.txt path again (a few stat calls).
LOCATE_RETRY_S = 5.0
# RUN-TAIL-HEAL-CORE (research 0050 R1, F10): a reader thread found dead is
# restarted at once, then at most once per this many seconds while it keeps
# dying, so a reader bug cannot spin the core's loop.
RESTART_MIN_S = 5.0
LOG = logging.getLogger("al.core")
# TC-WORN-WIRE (decision 0052): the local config switch (on by default) and
# the two "nothing filed" answers of POST /api/wear
WORN_KEY = "worn_gear"
WORN_OFF = "worn gear off"
WORN_NOTHING = "nothing to wear"
# RUN-LEDGER-CONSENT (decision 0071): the parse ledger's file under the
# runtime dir and what its own consent line says it keeps
LEDGER_FILE = "logshapes.json"
LEDGER_KEEPS = ["pattern hit counts", "masked line shapes"]


def _client_log_of(cfg):
    """SEC-LOG-PATH-PERSIST: the config's "client_log" when it is a
    non-empty string, else None."""
    value = cfg.get("client_log") if isinstance(cfg, dict) else None
    return value if isinstance(value, str) and value else None


# REL-UPDATE-WIRE (ruling Q-21): the local config key holding the opt-in
# wording version the player acknowledged (updates.WORDING_VERSION).
ACK_KEY = "web_data_ack"
# PLAY-TD-04B-THEME-CHOICE: the local config key of the Theme choice
THEME_KEY = "theme"
# TRADE-LINKS-OPT-IN (decision 0017 amendment 2026-12-24): "Show trade links"
TRADE_LINKS_KEY = "trade_links"


class ConfigUnreadable(OSError):
    """AREA-AUDIT P5-1: config/local.json exists but is not a JSON object;
    nothing is written over it."""


# RUN-SEAMS (decision 0056): the core loop's built-in ticks, in the order
# the old __main__ loop called them; plug ticks (server/al/plug/) follow.
TICK_ORDER = ("ensure_tailing",  # TEST-E2E: log found later / moved
              "tick_build",      # BUILD-LIVE: this character's build, hot reload
              "tick_summary",    # UTIL-SESSION-SUMMARY: idle -> card
              "tick_calc",       # AREA-AUDIT P3-6: tc_calc off -> stop luajit
              "tick_sources",    # TEST-FULLSTACK-SSE-IDLE: calc / prices
              "tick_guide",      # ZONE-GUIDE: hot reload, save visits
              "tick_history",    # UTIL-RUN-HISTORY: save closed acts
              "tick_watch",      # UTIL-PRICE-WATCH: moves on book refresh
              "tick_diag",       # DIAG-SELF: the Checks card (ruling J)
              "tick_reload")     # HOT-RELOAD: data files, web/ (0042)
# RUN-PERF-IDLE-BACKOFF (F-178): the wait between core loop passes, and
# while the game is idle (decision 0029: the log's staleness, never a
# process check) once a second; the reader polls once a second then too.
LOOP_S = 0.5
IDLE_LOOP_S = 1.0


class Core:
    def __init__(self, runtime=None, log_path=None, tail=True, poll_s=None,
                 character=None, start_at_end=True, config_path=None, web_fetch=None,
                 update_repo=None):
        # SEC-STEAM-SCAN-A03 (decision 0003 amendment 2026-12-19): no core
        # looks for Client.txt; only a typed path (log_path, "client_log" or
        # the consent path) is ever read.
        self.runtime = Path(runtime) if runtime else paths.runtime_dir()
        self.consent_path = self.runtime / "consent.json"
        # A test core (runtime given) never reads or writes the real config.
        if config_path is not None:
            self.config_path = Path(config_path)
        elif runtime is None:
            self.config_path = paths.local_config_file()
        else:
            self.config_path = self.runtime / "local.json"
        # SEC-ACL-APPLY (decision 0051): only the real core's config/local.json
        # gets the private ACL after a write (a replaced file takes the
        # folder's ACL); a test or demo core never changes an ACL
        self.private_config = runtime is None and config_path is None
        cfg = paths.load_local_config() if runtime is None else {}
        self.poll_s = float(poll_s or cfg.get("poll_ms", 250) / 1000.0)
        self.tail_enabled = tail
        self.start_at_end = start_at_end
        self.bus = EventBus()
        self.state = SessionState(character=character or cfg.get("character"))
        # RUN-CHARACTER-PIN (F-157): the poll_ms / character values the core
        # last applied from its config file; tick_config applies an edit
        self._live_cfg = self._live_values(self._config())
        self.bus.add_listener(self.state.apply)
        # TEST-FULLSTACK-SSE-IDLE: a state change outside a log event wakes
        # the SSE streams at once (no new timer; see SessionState.on_change).
        self.state.on_change = self.bus.wake_all
        # UTIL-SESSION-SUMMARY: the last saved card shows until a new one;
        # cards are saved only under the runtime dir.
        self.summary_path = self.runtime / summary_mod.summary_file().name
        self.state.set_session_summary(summary_mod.load_last(self.summary_path))
        last = self.state.session_summary
        self._summary_saved = last.get("id") if last else None
        # SEC-LOG-PATH-PERSIST: a path typed in the consent card is kept as
        # "client_log" of the config file (record_consent), so a restart
        # keeps it; a test or demo core reads it from its own config file
        own = cfg if runtime is None else jsonfile.read_json(
            self.config_path, kind=dict, default={})
        self._configured_log = log_path or _client_log_of(own)
        self.log_path = None
        self.tailer = None
        self._next_locate = 0.0
        self._next_restart = 0.0  # RUN-TAIL-HEAL-CORE
        self.tailer_restarts = 0
        self._lock = threading.Lock()
        self.locate_log()
        self.state.set_tailer(consented=self.consented(),
                              ledger=self.ledger_consented())
        self.state.set_overlay_layout(layout.load(self.config_path))
        # TC-CODE: the last loaded PoB build reloads on start (no click).
        # DATA-TREE-SRC: node names from the cached GGG tree export when the
        # build-time snapshot fetched it; a test core never reads the sidecar.
        tree_path = (treedata.default_path() if runtime is None
                     else self.runtime / "gamedata" / treedata.FILE_NAME)
        # BUILD-LIVE (decision 0045): one build per character the log names;
        # tick_build swaps to the character being played and hot-reloads
        # its file when it changes on disk (no click)
        self.builds = build_store.BuildStore(build_store.default_path(self.runtime),
                                             tree=treedata.TreeCache(tree_path),
                                             per_character=True)
        self.builds.character_of = lambda: self.state.character
        # TC-SPEC-FOLLOW (decision 0089): the tree spec follows the level of
        # the character being played, re-picked by tick_build on a level-up
        self.builds.level_of = lambda: self.state.level
        # HUD-ACT: zone levels from the cached world areas export when the
        # build-time snapshot fetched it (decision 0020); read only, no fetch.
        zones_path = (acts.default_path() if runtime is None
                      else self.runtime / "gamedata" / acts.FILE_NAME)
        self.zone_table = acts.TableCache(zones_path)
        self._zones_path = Path(zones_path)
        self.state.set_zone_table(self.zone_table.get())
        # ZONE-GUIDE (decision 0043): our own guide file (hot reloaded on a
        # new mtime) and the waypoint graph from the same cached export.
        self.guide = zoneguide.guide_cache()
        self.area_graph = zoneguide.graph_cache(zones_path)
        self.state.set_zone_guide(guide=self.guide.get(), graph=self.area_graph.get())
        # MATH-MAGIC-BASE: a magic item's base from the cached snapshot base
        # list when the build fetched it (decision 0009); read only, no fetch.
        bases_path = (basetypes.default_path() if runtime is None
                      else self.runtime / "gamedata" / basetypes.FILE_NAME)
        self.base_names = basetypes.NamesCache(bases_path)
        # UTIL-CAMPAIGN-CHECKS (ruling H): flask base drop levels from the same
        # cached base list; read only, no fetch, nothing tracked.
        self.flask_table = campaign.FlaskCache(bases_path)
        self.state.set_campaign(flasks=self.flask_table.get())
        item_mod.set_base_names(self.base_names.get)
        # TC-UPGRADE-STATS (decision 0037): trade stat ids from the cached
        # repoe-fork snapshot, used only in the offline upgrade link and
        # only while web data is on; read only, no fetch, no trade call.
        ids_path = (tradestats.default_path() if runtime is None
                    else self.runtime / "gamedata" / tradestats.FILE_NAME)
        # MATH-TRADESTAT-POB (0037 amendment): the hash-pinned PoB checkout's
        # TradeSiteStats.lua fills only keys repoe-fork lacks, when the
        # optional calc component is installed; none with a test runtime.
        self.trade_ids = tradestats.IndexCache(
            ids_path, pob=tradestats.pob_source() if runtime is None else None)
        # TC-EVAL: editable stat weights, defaults written on first start.
        self.weights = weights_mod.WeightsStore(weights_mod.default_path(self.runtime))
        # TC-VIEW / TC-EVAL-UI: build summary and last item check in the state.
        # TC-UPGRADE: the item check card carries an offline upgrade-search link
        # for the checked slot, in the configured league (decision 0017).
        # TC-DELTA (decision 0024): the optional PoB calc callable; None while
        # the component is off (TC-BRIDGE sets it), and the item check then
        # scores with the stat weights and says so on the card.
        # MATH-VALUE: the card's `value` reads the cached rates at run time
        # (self.rates is made below; a lambda defers the lookup).
        # AUDIT-TC-WIRE: the calc comes from theorycraft.calcwire when the
        # user opted in ("tc_calc": true in config/local.json) and setup
        # installed the hash-pinned component; else None (off notice).
        # `tc_calc`, when set (tests), overrides the provider.
        self.tc_calc = None
        self.tc_provider = calcwire.Provider(self.tc_calc_enabled)
        # TC-WORN-WIRE (decision 0052): the worn-gear store, one bounded file
        # under the runtime dir; filed by POST /api/wear (wear()), emptied by
        # Clear run history, used while the worn_gear switch is on (default)
        self.worn = worngear.WornGear(worngear.default_path(self.runtime))
        self.last_eval = tc_live.attach(self.builds, self.weights, self.state,
                                        league=self.trade_league,
                                        calc=lambda: (self.tc_calc if self.tc_calc is not None
                                                      else self.tc_provider()),
                                        rates=lambda: self.rates.snapshot(),
                                        trade_ids=lambda: (self.trade_ids.get()
                                                           if self.web_data_enabled() else {}),
                                        staged=True, worn=self.worn)
        # TC-WORN-WIRE: the worn_gear switch is read at every use
        self.last_eval.worn_on = self.worn_enabled
        # TC-AUGMENT-WHATIF (decisions 0091, 0093): the pinned PoB
        # ModRunes.lua rows, read as text once per pin and only while the
        # calc component is opted in; the stage runs only with a calc
        self.augments = pobtext.Augments()
        self.last_eval.augments = lambda: (self.augments.get()
                                           if self.tc_calc_enabled() else None)
        # TC-ROT-GATES (decision 0100 item 4): PoB's flag-gated enemy
        # exposure options from the pinned ConfigOptions.lua, read as text
        # once per pin on first use; the rotation read ticks only these
        self.exposure_gates = pobconfig.ExposureGates()
        # TC-CARD-PARTS: the card parts' ctx gets the config and the area
        self.last_eval.ctx_extra = {"config": self._config, "area_id": lambda: self.state.area_id}
        # MATH-NEXT-LOOK: the build view ranks "look for next" stats with the
        # weights PoB measured for this build (never another build's)
        self.builds.weights_for = self.last_eval.pob_weights.fallback
        # TC-UPGRADE-PER-SLOT: each "look for next" row carries the offline
        # upgrade-search link (decision 0017) in the trade league, with trade
        # stat ids only while web data is on (decision 0037); never a request
        # and, like every trade link, only while "Show trade links" is on
        self.builds.link_for = lambda base, slot, top: (upgrade.slot_link(
            base, slot, top, self.trade_league(),
            self.trade_ids.get() if self.web_data_enabled() else {})
            if self.state.trade_links else None)
        self.state.set_trade_links(self.trade_links_enabled())
        # MATH-SKILL-SPLIT / MATH-DEF-BREAKDOWN: PoB's calc-only outputs for
        # the loaded build, fetched in the background when the calc is on;
        # a ready table bumps the build view (no click)
        self.pob_outputs = pobout.OutputsCache(
            lambda: self.tc_calc if self.tc_calc is not None else self.tc_provider(),
            health.VIEW_KEYS + skillsplit.KEYS, on_ready=self._outputs_ready)
        self.builds.calc_outputs = self.pob_outputs.get
        # AREA-AUDIT P7-5: the calc switch apart from "table ready", so the
        # card never says "once the calc is on" while it is on and pending
        self.builds.calc_active = self.pob_outputs.active
        self.builds.add_listener(self.pob_outputs.get)
        # Web data (decision 0013): one default-off opt-in, "web_data" in the
        # local config; every outbound request goes through server/al/webfetch.py
        # with an injectable transport (tests pass web_fetch, never the network).
        self.web_fetch = web_fetch
        rates_dir = (ninja.cache_dir() if runtime is None
                     else self.runtime / "cache" / "ninja")
        # UA-CONTACT: poe.ninja also needs a contact. DATA-CONTACT-DEFAULT
        # (decision 0015 amendment 2026-11-23): the typed "contact" key, else
        # the project's issues page from the address constant. Only the real
        # core reads config/public_repo.json; a test or demo core uses the
        # update_repo it is handed ('' when none: no default).
        self._contact_default = webfetch.default_contact(
            update_repo if update_repo is not None else (None if runtime is None else ""))
        # PRICE-UNIQUE / PRICE-STACKABLES: the unique and stackable overviews
        # share the rates' refresh, gate, opt-in and contact (pricebook.py).
        self.rates = ninja.RatesClient(rates_dir, enabled=self.web_data_enabled,
                                       league=self.configured_league, fetch=web_fetch,
                                       contact=self.effective_contact,
                                       book=pricebook.PriceBook(rates_dir))
        self.state.price_source = not self.rates.release_blocked()
        # REL-UPDATE-WIRE (decision 0065, decision 0013 amendment
        # 2026-11-21): the daily release check, only while web data is on
        # and the opt-in wording that names it is acknowledged
        # ("web_data_ack"); tick_update (from tick_sources) drives it on a
        # daemon thread, never on the loop thread. Only the real core reads
        # the repository constant (config/public_repo.json); a test or demo
        # core opens no file outside its own dirs and stays off unless it
        # is handed `update_repo`; its notes come from a CHANGELOG.md in its
        # runtime dir (normally none: no notes), never the shipped one.
        update_dir = (paths.sidecar_dir("Cache") / "updates" if runtime is None
                      else self.runtime / "cache" / "updates")
        if update_repo is None:
            update_repo = None if runtime is None else ""
        # REL-UPDATE-TRIGGER (F-077, DEP-17): the same client starts the
        # installer's update process (never in a checkout); update_spawn is
        # the spawner (None: updates.spawn_hidden; tests inject their own)
        self.updates = updates.UpdateClient(
            self.web_data_enabled, self.web_data_acked, repo=update_repo, fetch=web_fetch,
            cache_dir=update_dir,
            changelog=None if runtime is None else self.runtime / "CHANGELOG.md",
            click_only=self.update_click_only)
        self._update_thread = None
        self._update_key = None
        self.update_spawn = None
        self._update_child_running = False
        self._apply_after_run = False  # REL-UPDATE-APPLY-NOW: an 'Update now' run
        # REL-UPDATE-IDLE-APPLY (decision 0102 item 5): the version an idle
        # apply was asked for (once per version), the next look (epoch s)
        # and the item presses in flight / the last one's end (monotonic s)
        self._idle_apply_asked = None
        self._idle_apply_next = None
        self._press_lock = threading.Lock()
        self._presses = 0
        self._press_seq = 0  # presses started (CHECKS-PRESS-OVERLAP)
        self._press_end = None
        # DATA-PRICE-REFRESH-CORE: the loop's refresh gate and the last
        # /api/rates read (monotonic s; tick_prices / note_rates_read)
        self.price_gate, self.rates_read_at = pricerefresh.Gate(), None
        # PRICE-TRADE-LINK (decision 0017): one offline trade-search link per
        # item-hotkey press (POST /api/eval), published as the decision 0016
        # card with the press time. No trade-site request is ever made and
        # the core never opens the link.
        self.price = price.PriceChecker(league=self.trade_league,
                                        card=self.state.set_price,
                                        lookup=self.rates.lookup,
                                        trade_ids=lambda: (self.trade_ids.get()
                                                           if self.web_data_enabled() else {}))
        # UTIL-RUN-HISTORY (decision 0036): finished act splits and deaths
        # per zone across runs, one bounded file under the runtime dir.
        self.history = runhistory.RunHistory(self.runtime / runhistory.FILE_NAME)
        self._history_key = None
        self._parked_keys = {}  # UTIL-MULTICHAR: saved key per parked character
        # UTIL-MAP-LADDER (ruling I): finished maps per area level across
        # sessions, under the same run-history switch, one bounded file.
        self.ladder = mapladder.MapLadder(self.runtime / mapladder.FILE_NAME)
        self._ladder_since = None  # maps opened before a clear stay unsaved
        self._ladder_key = None  # RUN-LADDER-TICK: the finished maps last recorded
        # ZONE-GUIDE: zones each character entered, one bounded runtime file
        # under the same run-history switch (decision 0036).
        self.visits_path = self.runtime / zoneguide.FILE_NAME
        self.state.load_visits(zoneguide.read_visits(self.visits_path))
        self._visits_saved = self.state.visits_doc()[0]
        # PLAY-F-186A (decision 0074): the player's own note per zone and
        # character, one bounded runtime file in the hot reload registry
        # (a malformed file keeps the last good copy, a Checks note; the
        # registry poll stats it at most once a minute and a re-read is
        # published by on_change, so the tick adds no stat of its own, B3);
        # written only by save_player_note (the player's Save)
        self.player_notes = playernotes.PlayerNotes(
            playernotes.default_path(self.runtime),
            on_change=self.state.set_player_notes)
        self.state.set_player_notes(self.player_notes.book())
        # NEWBIE-HINTS (ruling L): hashed character keys and hint ids only
        self.state.use_hint_store(self.runtime / hints.FILE_NAME)
        # UTIL-PRICE-WATCH: the last priced presses, one bounded runtime
        # file; re-read from the cache on a price book refresh only.
        self.watch = pricewatch.PriceWatch(self.runtime / pricewatch.FILE_NAME)
        self._watch_key = None
        # RUN-DURABLE-STORES (F-014): a store save that fails is not lost and
        # not retried at 2 Hz; the store's Saver writes its in-memory state
        # again from a later tick, after 1, 5, 30, then every 60 s. Saves
        # run under self._lock (lock order: self._lock, then the Saver's).
        # plug/stores.py shows one Checks row while any of them is dirty.
        self.store_clock = time.monotonic  # tests replace it
        self._summary_pending = []  # session cards not yet written
        self.savers = {name: jsonfile.Saver(fn, clock=lambda: self.store_clock())
                       for name, fn in (("history", self._save_history),
                                        ("ladder", self._save_ladder),
                                        ("watch", self._save_watch),
                                        ("visits", self._save_visits),
                                        ("summary", self._save_summaries))}
        self.stores_restored = []  # plug/stores.py: store names restored from .bak
        # OVL-CARD-SLOT (F-118): the overlay view's small bounded store,
        # loaded once here and saved from tick_guide() when dirty (its own
        # Saver: a failed write is retried with the same back-off). A
        # missing, broken or oversized file loads as empty.
        self.overlay_view_path = self.runtime / overlayview.FILE_NAME
        self.state.overlay.load_doc(jsonfile.read_json(
            self.overlay_view_path, max_bytes=overlayview.MAX_BYTES, kind=dict))
        self._overlay_saver = jsonfile.Saver(self._save_overlay_view,
                                             clock=lambda: self.store_clock())
        # DIAG-SELF (ruling J): passive local checks, re-read every
        # DIAG_TICK_S from the core loop. The port is the served one (the
        # entry point sets it); a test core reads no process list or
        # sidecar log unless it injects them.
        self.port = ports.AL_PORT
        self.started_at = time.time()  # OBS-CRASH: exit records newer than this start
        self._real = runtime is None
        self.procs_status = ((lambda: procs.status(self.runtime)) if self._real
                             else (lambda: None))
        self.overlay_log = (paths.sidecar_dir("Logs") / "overlay.log" if self._real
                            else self.runtime / "overlay.log")
        self.calc_status = calcwire.component_status if self._real else (lambda: None)
        self._next_diag = 0.0
        # HOTKEYS-LIVE (decision 0058, OVL-KEYS-CORE): the client's
        # ops/runtime/hotkeys.json, re-read only when its stat changed
        # (tick_diag); the effective keys go to the snapshot and Checks.
        self.hotkeys_path = self.runtime / hotkeys.FILE_NAME
        self._hotkeys_stat = None
        self._hotkeys_runtime = None
        # HOT-RELOAD (decision 0042): data files re-read on change (always,
        # hotreload.REGISTRY); web/ edits reload the open dashboard through
        # an SSE "reload" event only in a source checkout (dev_enabled); the
        # supervisor's code reload status shows on the Checks card. A test
        # core watches no web root.
        self.hot = bool(self._real and hotreload.dev_enabled(cfg))
        self.web_watch = (hotreload.TreeWatch([paths.repo_root() / "web"])
                          if self.hot else None)
        self.reload_web = 0
        self.code_status = hotreload.Watched(self.runtime / hotreload.STATUS_FILE,
                                             hotreload.load_json, name="Code reload",
                                             default=dict, registry=False)
        self._reload_notes = []
        # RUN-SEAMS (decision 0056): the tick list tick_all runs, built-ins
        # first (looked up by name at each pass, so a subclass or a test
        # override is honoured), then each plug module's attach(core).
        self.ticks = []
        self.tick_ms = {}
        self.loop_at = None
        self.loop_idle = False  # RUN-PERF-IDLE-BACKOFF: game idle at the last pass
        self._idle_applied = (None, False)  # (tailer, flag) last handed to the reader
        self._tick_errors = plug.ErrorThrottle(logging.getLogger("al"))
        # RUN-LEDGER-WIRE (F-061): plug/ledger.py sets the wire feed_line and
        # eval_press hand their lines and presses to; its write and the
        # ledger delete (revoking the consent) share ledger_lock
        self.ledger_wire = None
        self.ledger_lock = threading.Lock()
        # TC-ROT-SITUATION (decision 0100 items 2 and 6): plug callables
        # fn(text, at) told of each item press before it is scored (the
        # rotation read is cancelled; a waystone's lines kept in memory)
        self.press_hooks = []
        for name in TICK_ORDER:
            self.add_tick(name)
        plug.attach_all(self)
        # SEC-ACL-CHECK (F-011): one read-only ACL audit of the runtime dir,
        # the AshLight folder and the sidecar root per start, on a
        # background thread (never on the diag tick); real core only, a
        # test core sets acl_open itself.
        self.acl_open = None
        self._acl_thread = None
        self._acl_stop = threading.Event()
        if self._real:
            self.start_acl_audit()
        diag_data.attach(self)  # DATA-DIAG-SEAM: the data modules' attach(core), once

    # SEC-ACL-CHECK: the entry point makes the runtime dir private right
    # after Core() (start_token); the audit waits this long so it reads the
    # repaired ACL, not the one being replaced.
    ACL_AUDIT_DELAY_S = 5.0

    def start_acl_audit(self, audit=None, delay=None):
        """Start the one ACL audit thread (a second call returns the same
        thread). It sets acl_open to the folder names anyone else can write
        to (acl.audit), or leaves None when the audit fails; the next diag
        tick shows the row. `audit` (tests) replaces the real one."""
        if self._acl_thread is not None:
            return self._acl_thread
        if audit is None:
            def audit():
                return acl.audit(self.runtime, paths.repo_root(), paths.sidecar_root())
        wait_s = self.ACL_AUDIT_DELAY_S if delay is None else float(delay)

        def run():
            if wait_s > 0 and self._acl_stop.wait(wait_s):
                return
            try:
                found = audit()
            except Exception:  # noqa: BLE001 - an unreadable ACL reads unknown
                found = None
            if isinstance(found, list):
                self.acl_open = [n for n in found if isinstance(n, str)]
                self._next_diag = 0.0  # show the row on the next loop pass

        self._acl_thread = threading.Thread(target=run, name="al-acl-audit", daemon=True)
        self._acl_thread.start()
        return self._acl_thread

    def add_tick(self, name, fn=None):
        """Append a tick to the loop list. fn None = the Core method `name`
        (looked up at each pass). A name already in the list is refused."""
        if not isinstance(name, str) or not name:
            raise ValueError("a tick needs a name")
        if fn is not None and not callable(fn):
            raise ValueError(f"tick {name}: not callable")
        if any(n == name for n, _ in self.ticks):
            raise ValueError(f"tick {name} is already in the list")
        self.ticks.append((name, fn))

    def tick_all(self, log=None, now=None):
        """One pass of the core loop (every loop_wait_s() from __main__,
        RUN-PERF-IDLE-BACKOFF): each tick in list order, then the game-idle
        flag is read into loop_idle and handed to the reader. A tick that raises never stops the loop or the ticks
        after it; its first error is logged with the traceback, then one
        line a minute with a count (C22). Records loop_at (monotonic, the
        pass start) and tick_ms (the last duration of each tick, ms).
        `now` (monotonic) is for tests of the throttle."""
        if log is not None and self._tick_errors.log is not log:
            self._tick_errors.log = log
        self.loop_at = time.monotonic()
        # GATE-FIX-37 (B3): one stat of local.json per pass on this thread
        self._config_pass = [threading.get_ident(), None]
        try:
            for name, fn in list(self.ticks):
                t0 = time.monotonic()
                try:
                    (fn if fn is not None else getattr(self, name))()
                except Exception as exc:  # noqa: BLE001 - never stops the core loop
                    self._tick_errors.failed(name, exc,
                                             now if now is not None else time.monotonic())
                self.tick_ms[name] = round((time.monotonic() - t0) * 1000.0, 3)
        finally:
            self._config_pass = None
        self._apply_idle()

    def _apply_idle(self):
        """RUN-PERF-IDLE-BACKOFF (F-178): read the game-idle flag (no stat,
        no read) into loop_idle and hand a change, or a new reader, to the
        reader. A reader that woke on a line stays awake until the flag
        changes again."""
        try:
            idle = self.game_idle()
        except Exception:  # noqa: BLE001 - unknown reads as not idle
            idle = False
        self.loop_idle = idle
        tailer = self.tailer
        if tailer is not None and self._idle_applied != (tailer, idle):
            self._idle_applied = (tailer, idle)
            setter = getattr(tailer, "set_idle", None)
            if setter is not None:
                setter(idle)

    def loop_wait_s(self):
        """RUN-PERF-IDLE-BACKOFF: the wait before the next core loop pass."""
        return IDLE_LOOP_S if self.loop_idle else LOOP_S

    def _outputs_ready(self):
        """A new PoB output table for the loaded build: the build view is
        read again (the state's build summary gets a new calc_rev). AREA-AUDIT
        P7-4: the bump runs under the state lock (no read-then-write here).
        BUILD-NUMBERS-TRUTH: a followed tree takes them as its stats first."""
        self.builds.take_outputs()
        # also when a build view took them first (it tells nobody)
        self.state.set_campaign(facts=campaign.build_facts(self.builds.build))
        self.state.bump_calc_rev()

    def tick_build(self):
        """BUILD-LIVE (decision 0045), from the core loop: follow the
        character being played and re-read its build file when it changed
        on disk. The store's listeners re-publish the build summary,
        re-score the last item and the checked items. Returns what
        happened ("switch", "reload" or None)."""
        return self.builds.sync()

    # -- RUN-CHARACTER-PIN (F-157): poll_ms and character without a restart
    @staticmethod
    def _live_values(cfg):
        cfg = cfg if isinstance(cfg, dict) else {}
        return {"poll_ms": cfg.get("poll_ms"), "character": cfg.get("character")}

    def _apply_poll_ms(self, value):
        """A valid poll_ms (settingsio's 50 to 5000) becomes the log check
        interval of the core and of a running reader (its next wait)."""
        try:
            ms = settingsio.ALLOWED["poll_ms"](value)
        except settingsio.SettingsError:
            return False
        self.poll_s = ms / 1000.0
        tailer = self.tailer
        if tailer is not None:
            tailer.poll_s = self.poll_s
        return True

    def _apply_character(self, value):
        """A valid name pins the character, "" or a removed key frees it
        (SessionState.set_character); anything else is left alone."""
        if value is None or value == "":
            return self.state.set_character(None)
        try:
            name = settingsio.ALLOWED["character"](value)
        except settingsio.SettingsError:
            return False
        return self.state.set_character(name)

    def tick_config(self):
        """RUN-CHARACTER-PIN (F-157), a plug tick (server/al/plug/charpin.py):
        re-read poll_ms and character from the config file (_config: a stat
        a pass, a parse only on a change) and apply an edit of either within
        this tick, with no restart. Only a value that changed since the last
        apply counts, so a core given its character or poll interval keeps
        them until the file says otherwise. Returns the changed keys."""
        now = self._live_values(self._config())
        seen = self._live_cfg
        changed = []
        if now["poll_ms"] != seen["poll_ms"]:
            seen["poll_ms"] = now["poll_ms"]
            if self._apply_poll_ms(now["poll_ms"]):
                changed.append("poll_ms")
        if now["character"] != seen["character"]:
            seen["character"] = now["character"]
            if self._apply_character(now["character"]):
                changed.append("character")
        return changed

    def known_characters(self):
        """The names the picker lists: the state's, then run history's."""
        names = list(self.state.character_names())
        for n in self.history.characters():
            if n not in names:
                names.append(n)
        return names

    def pin_character(self, name):
        """RUN-CHARACTER-PIN: the picker's 'This is my character' pin. A
        name AshLight has seen (known_characters) is written as the
        "character" setting of config/local.json (the same key as before)
        and applied at once; None or "" writes "" and frees it. Raises
        ValueError for any other name, ConfigUnreadable (an OSError) when
        the file cannot be written. Returns {"character", "pinned"}."""
        if name is None or name == "":
            value = ""
        else:
            try:
                value = settingsio.ALLOWED["character"](name)
            except settingsio.SettingsError as exc:
                raise ValueError("That isn't a character name.") from exc
            if not value or value not in self.known_characters():
                raise ValueError("AshLight hasn't seen that character in the log.")
        self._write_config({"character": value})
        self._live_cfg["character"] = value
        self._apply_character(value)
        return {"character": self.state.character,
                "pinned": bool(self.state.character_fixed)}

    def eval_press(self, text, slot=None):
        """One item-hotkey press (POST /api/eval): the item check and at most
        one price check, both stamped with the same press time so the
        overlay merges them (decision 0016 Fork 2). The text is the app's one
        clipboard read for this press; nothing here reads the clipboard. The
        price check is an offline trade-search link (decision 0017).
        TC-PRESS-BUILD (ruling Q-02): text that holds a PoB code, character
        JSON or share link loads that build for the character being played
        (theorycraft/press.py) and publishes a "Build loaded" card instead;
        such a press asks for no price check and adds no price-watch row.
        TC-PRESS-STAGED-LIVE (decision 0024 amendment 2026-11-19): returns the
        first stage's result (the stat-weight card, published at once); the
        Path of Building stages follow on the LastEval worker as card
        updates that keep this press's time.
        RUN-METRICS-SITES (decision 0067): each press is counted as
        `press|<outcome>` (item, not_item, unscored, build, build_failed,
        empty or error) with its milliseconds in the `press_ms` ring;
        never the item text.
        CHECKS-PRESS-VERDICT-PAIR: the emit's `at` is the card's press time.
        CHECKS-PRESS-OVERLAP: its `seq` numbers the presses in the order
        they took that time; an older press can end after a newer one."""
        t0 = time.monotonic()
        outcome, at, seq = "error", None, None
        with self._press_lock:
            self._presses += 1
        try:
            try:
                self.tick_build()  # BUILD-LIVE: score against this character's build
            except Exception:  # noqa: BLE001 - the press must still be checked
                pass
            with self._press_lock:
                self._press_seq += 1
                seq, at = self._press_seq, self.state.now()
            if isinstance(text, str) and not text.strip():
                outcome = "empty"
                return self._empty_press(slot, at)
            doc = tc_press.load(self, text, at=at)
            if doc is not None:
                # PRESS-BUILD-LOAD-FAILED: a refused share link loaded nothing
                outcome = "build" if doc.get("status") == "loaded" else "build_failed"
                return doc
            self._press_hooks(text, at)
            result = self.last_eval.run(text, slot, at=at)
            outcome = press_outcome(result)
            self._ledger_press(text)  # RUN-LEDGER-WIRE: a waystone's masked block
            doc = self.price.request(text, at=at)
            self._watch_press(text, doc, at)
            return result
        finally:
            with self._press_lock:
                self._presses -= 1
                self._press_end = time.monotonic()
            ms = round((time.monotonic() - t0) * 1000.0, 1)
            metrics.inc(f"press|{outcome}")
            metrics.timing("press_ms", ms)
            metrics.emit("press", outcome=outcome, ms=ms, at=at, seq=seq)

    def _press_hooks(self, text, at):
        """TC-ROT-SITUATION: hand the press text to each plug press hook;
        a hook that fails is logged and never fails the press."""
        for fn in list(self.press_hooks):
            try:
                fn(text, at)
            except Exception:  # noqa: BLE001 - the press must still be answered
                LOG.warning("a press hook failed")

    def _ledger_press(self, text):
        """RUN-LEDGER-WIRE (LIVE-WAYSTONE): the press text goes to the parse
        ledger, which keeps only a waystone's masked property-block shape
        and only while the ledger consent is on. Never fails the press."""
        wire = self.ledger_wire
        if wire is None:
            return None
        try:
            return wire.press(text)
        except Exception:  # noqa: BLE001 - the press must still be answered
            LOG.warning("the parse ledger could not look at an item press")
            return None

    def _empty_press(self, slot, at):
        """OVL-COPY-FIRST (F-054): the press found a blank clipboard (it
        landed before the game wrote the item). The item check publishes
        the "empty clipboard" status card ("Copy the item first") and no
        price check is asked for. The player copies the item and presses
        again: no retry, no wait for a change, no timer (decision 0003).
        As a new press it cancels an older press's pending Path of
        Building stages and leaves no item to re-score (LastEval.clear,
        TC-EVAL-CLEAR-API)."""
        result = {"ok": False, "error": EMPTY_CLIPBOARD, "slot": slot or None,
                  "build_loaded": self.builds.build is not None}
        card = dict(tc_live.compact(result), upgrade=None, value=None, waystone=None)
        self.last_eval.clear(card=card, result=result, at=at)
        return dict(card)

    # -- TC-WORN-WIRE (decision 0052)
    def worn_enabled(self):
        """The worn_gear switch: on unless the local config says false."""
        return self._config().get(WORN_KEY) is not False

    def wear(self, slot=None, text=None):
        """POST /api/wear: file the last checked item (or `text`, the item
        text the optional wear key's own press sends) as the current
        character's worn item of its slot (`slot`: an explicit slot, else
        the store's choice). Nothing here reads the clipboard (decision
        0003). Returns {"ok", "slot", "error"}; with the switch off nothing
        is stored."""
        if not self.worn_enabled():
            return {"ok": False, "slot": None, "error": WORN_OFF}
        filed = self.last_eval.wear_last(slot=slot, text=text)
        if filed is None:
            return {"ok": False, "slot": None, "error": WORN_NOTHING}
        return {"ok": True, "slot": filed, "error": None}

    def _watch_press(self, text, doc, at):
        """UTIL-PRICE-WATCH: remember what this press already priced (the
        cached poe.ninja value on its card); nothing more is read."""
        ninja = doc.get("ninja") if isinstance(doc, dict) else None
        if not ninja or not isinstance(doc.get("item"), dict):
            return False
        flags = getattr(item_mod.parse(text), "flags", None) or {}
        item = dict(doc["item"], corrupted=bool(flags.get("corrupted")
                                                or flags.get("twice_corrupted")))
        saved = self._store_op("watch", lambda: self.watch.record(item, ninja, at))
        if saved:
            self._watch_key = None  # republish on the next tick
        return saved

    def _read_config_strict(self):
        """The local config for a write: {} when the file is missing,
        else its object. AREA-AUDIT P5-1: a file the user broke by hand
        (bad JSON, not an object) raises ConfigUnreadable instead of
        reading as {}, so a write never wipes the contact and paths
        (the layout.save rule). CONFIG-READ-BOUND: at most
        paths.LOCAL_CONFIG_MAX_BYTES are read; a bigger file is unreadable
        too (restored from the .bak when it can be)."""
        cap = paths.LOCAL_CONFIG_MAX_BYTES
        try:
            with open(self.config_path, "rb") as fh:
                raw = fh.read(cap + 1)
        except FileNotFoundError:
            return {}
        if len(raw) > cap:
            cfg = self._config_from_bak()
            if cfg is None:
                raise ConfigUnreadable(
                    "config/local.json is larger than %d bytes" % cap)
            return cfg
        try:
            cfg = json.loads(raw.decode("utf-8"))
        except ValueError as e:
            cfg = self._config_from_bak()
            if cfg is None:
                raise ConfigUnreadable("config/local.json is unreadable") from e
        if not isinstance(cfg, dict):
            cfg = self._config_from_bak()
            if cfg is None:
                raise ConfigUnreadable("config/local.json is not a JSON object")
        return cfg

    def _config_from_bak(self):
        """RUN-DURABLE-STORES: a damaged config/local.json restored from the
        .bak of its last good write (jsonfile records the restore; Checks
        then shows one note); None when there is no good .bak."""
        return jsonfile.read_json(self.config_path, kind=dict, backup=True,
                                  max_bytes=paths.LOCAL_CONFIG_MAX_BYTES)

    def _write_config(self, update):
        """Merge `update` into the local config and persist it, keeping
        every other key (the contact included; only set_contact writes it).
        Atomic, ASCII + LF, with one .bak of the written copy (F-014).
        Raises ConfigUnreadable (an OSError) on a hand-broken file that
        no .bak can restore."""
        with self._lock:
            cfg = self._read_config_strict()
            cfg.update(update)
            jsonfile.write_json(self.config_path, cfg, indent=2, backup=True)
            pass_ = getattr(self, "_config_pass", None)
            if pass_ is not None:
                pass_[1] = None  # GATE-FIX-37: the next read stats again
            self._private_config()
            return cfg

    def _private_config(self):
        """SEC-ACL-APPLY: re-apply the private ACL to the config file after
        a write, real core only (decision 0051)."""
        if self.private_config:
            acl.make_private(self.config_path)
            # RUN-DURABLE-STORES: its .bak holds the same keys (the contact)
            bak = jsonfile.bak_path(self.config_path)
            if bak.is_file():
                acl.make_private(bak)

    # -- UX-SETTINGS-IO (ruling E)
    def export_settings(self):
        """AshLight's own settings for the download (allow-list only: no
        contact, token, cookie or path). TC-WEIGHTS-DELTA-EXPORT: schema 2
        adds the player's stat weight changes from self.weights; a weights
        file that did not load (defaults in use) adds no block; one
        restored from its .bak does (SF-HARDEN-WEIGHTS-NOTE)."""
        block = weights_mod.export_block(self.weights.snapshot())
        doc = settingsio.export_doc(self._config(), VERSION, weights=block)
        # KINDLER-STORE-EXPORT-WIRE (decision 0081 point 7): the Kindler
        # tabs block, left out with no tab or past the size cap
        store = getattr(self, "gen_builds", None)
        tabs = store.export_block() if store is not None else None
        return settingsio.with_gen_builds(doc, tabs)

    def import_settings(self, doc):
        """Merge an imported settings file's allowed keys into the local
        config; web data is never switched on here. A schema 2 weights
        block becomes the stat weights (defaults plus the file's changes)
        through self.weights and the last item is re-scored at once.
        Returns the report; raises settingsio.SettingsError with nothing
        applied."""
        update, report = settingsio.parse_import(doc, self._config())
        weights = settingsio.weights_of(doc)
        gen_tabs = settingsio.gen_builds_of(doc)  # checked before anything applies
        searches = settingsio.saved_searches_of(doc, self.search_hosts())
        if update:
            self._write_config(update)
            self.state.set_overlay_layout(layout.load(self.config_path))
            self.tick_trade_links()
        if weights is not None:
            self.weights.put(weights)
            self.last_eval.rerun()  # TC-EVAL-UI: re-score at once
        if gen_tabs is not None:
            report.update(self._import_gen_builds(gen_tabs))
        if searches is not None:
            report.update(self._import_saved_searches(searches))
        return report

    def search_hosts(self):
        """UTIL-SAVED-SEARCHES: the link hosts a saved link may name (the
        store's copy of config/link_hosts.json, else a lazy copy read on
        the first link check)."""
        store = getattr(self, "saved_searches", None)
        if store is not None:
            return store.hosts
        return savedsearches.LazyHosts()

    def export_saved_searches(self, doc):
        """UTIL-SAVED-SEARCHES (decision 0036 amendment 2026-12-02): doc
        plus the saved searches block; called only when the player ticked
        "Include my saved searches". No store or nothing saved: doc."""
        store = getattr(self, "saved_searches", None)
        if store is None:
            return doc
        return settingsio.with_saved_searches(doc, store.export_block(), store.hosts)

    def _import_saved_searches(self, rows):
        """UTIL-SAVED-SEARCHES: add imported entries after the player's own
        while there is room (never replacing one). A failed write keeps them
        in memory and marks the store's Saver (RUN-DURABLE-STORES)."""
        store = getattr(self, "saved_searches", None)
        if store is None:
            return {"searches_added": 0, "searches_full": len(rows)}
        have = len(store.view()["entries"])
        try:
            return settingsio.merge_saved_searches(store, rows)
        except OSError as exc:
            LOG.warning("imported saved searches not saved yet: %s", type(exc).__name__)
            saver = getattr(self, "savers", {}).get("searches")
            if saver is not None:
                saver.mark()
            added = len(store.view()["entries"]) - have
            return {"searches_added": added, "searches_full": 0}

    def _import_gen_builds(self, tabs):
        """KINDLER-STORE-EXPORT-WIRE (decision 0081 point 7): add imported
        Kindler tabs after the player's own while there is room (never
        overwriting one). A failed write keeps the tabs in memory and marks
        the store's Saver, which retries from the tick (RUN-DURABLE-STORES);
        the counts then come from memory. No store: nothing is added."""
        store = getattr(self, "gen_builds", None)
        if store is None:
            return {"gen_tabs_added": 0, "gen_tabs_full": len(tabs)}
        have = len(store.view()["tabs"])
        try:
            return settingsio.merge_gen_builds(store, tabs)
        except OSError as exc:
            LOG.warning("imported Kindler tabs not saved yet: %s", type(exc).__name__)
            saver = getattr(self, "savers", {}).get("genbuilds")
            if saver is not None:
                saver.mark()
            added = len(store.view()["tabs"]) - have
            return {"gen_tabs_added": added, "gen_tabs_full": len(tabs) - added}

    # -- RUN-DURABLE-STORES (F-014): store saves with retry and back-off
    def _save_history(self):
        """Saver callable: the run history as it is in memory."""
        runhistory.save(self.history.path, self.history.runs)

    def _save_ladder(self):
        """Saver callable: the map ladder as it is in memory."""
        self.ladder._save()

    def _save_watch(self):
        """Saver callable: the watched prices as they are in memory."""
        self.watch._save()

    def _save_visits(self):
        """Saver callable: the visited zones as the state has them (an
        empty book also removes the .bak, zoneguide.write_visits)."""
        version, doc = self.state.visits_doc()
        zoneguide.write_visits(self.visits_path, doc)
        self._visits_saved = version

    def _save_summaries(self):
        """Saver callable: append the pending session cards, oldest first;
        a card leaves the queue only once it is written."""
        while self._summary_pending:
            summary_mod.save(self.summary_path, self._summary_pending[0])
            self._summary_pending.pop(0)

    def _flush(self, name, force=False):
        """Save store `name` when it has unsaved changes and its back-off
        allows (force: a click, ignore the back-off). True when nothing of
        it is left unsaved."""
        with self._lock:
            return self.savers[name].flush(force=force)

    def _store_op(self, name, fn):
        """Run one store change (its memory update and its own save) under
        the lock. A failed save leaves the change in memory and marks the
        store's Saver, which writes it from a later tick with back-off.
        fn's result, or False after a failed save."""
        with self._lock:
            try:
                return fn()
            except OSError:
                self.savers[name].mark()
                return False

    # -- UTIL-RUN-HISTORY
    def history_enabled(self):
        return runhistory.enabled_setting(self._config().get(runhistory.CONFIG_KEY))

    def tick_history(self):
        """From the core's loop: save the current run when an act split
        closed or the run finished (and history is on), then publish the
        history view. No request. True when the file was written.
        RUN-DURABLE-STORES: an unsaved change is retried first; while it
        stays unsaved new runs wait in the state (they are read again on
        the next tick), so a failing disk costs one write per back-off
        step, not one per tick."""
        rec = self.state.run_record()
        on = self.history_enabled()
        wrote = False
        key = None
        if rec is not None:
            key = (rec["started_at"], rec["closed"], rec["finished"])
        saver = self.savers["history"]
        was_dirty = saver.dirty
        if self._flush("history") and was_dirty:
            wrote = True
        if (not saver.dirty and on and rec is not None and rec["closed"]
                and key != self._history_key):
            wrote = self._store_op("history", lambda: self.history.record(rec)) or wrote
            self._history_key = key
        # UTIL-MULTICHAR (decision 0038): the player's other characters'
        # runs (rebuilt at core start, or parked by a switch) are saved
        # too, each under its own name, and every character gets a view.
        names = self.state.character_names()
        current = names[0] if names else None
        for name in names[1:]:
            prec = self.state.parked_record(name)
            if saver.dirty or not on or prec is None or not prec["closed"]:
                continue
            pkey = (prec["started_at"], prec["closed"], prec["finished"])
            if self._parked_keys.get(name) == pkey:
                continue
            wrote = self._store_op("history", lambda: self.history.record(prec)) or wrote
            self._parked_keys[name] = pkey
        view = self.history.view(rec, enabled=on)
        # the selector also lists characters seen only in the saved file
        others = names[1:] + [n for n in reversed(self.history.characters())
                              if n and n != current and n not in names]
        view["by_character"] = {
            name: self.history.view(self.state.parked_record(name), enabled=on,
                                    character=name)
            for name in others[:runhistory.MAX_CHARACTERS - 1]}
        self.state.set_run_history(view)
        return self.tick_ladder(on) or wrote

    # -- ZONE-GUIDE (decision 0043)
    def tick_guide(self):
        """From the core's loop: re-read the guide file and the area graph
        when their files changed (one stat each), and save the visited
        zones when they changed and run history is on. No request. True
        when the visits file was written. RUN-DURABLE-STORES: the save goes
        through the visits Saver (a failed one is retried with back-off)."""
        self.state.set_zone_guide(guide=self.guide.get(), graph=self.area_graph.get())
        self._tick_overlay_view()
        saver = self.savers["visits"]
        version, _ = self.state.visits_doc()
        if version != self._visits_saved and self.history_enabled():
            saver.mark()
        if not saver.dirty:
            return False
        return self._flush("visits")

    # -- PLAY-F-186A (decision 0074)
    def save_player_note(self, text, area_id=None):
        """POST /api/player-note: the player's Save. Stores (an empty text
        removes) the note of the character being played for `area_id`, else
        the zone the player is in, and publishes it at once. Returns the
        note dict or None when removed. playernotes.NoteError when no
        character or zone is known or the text is refused (nothing
        written); OSError when the file could not be written."""
        with self.state._lock:
            character, current = self.state.character, self.state.area_id
        if not character:
            raise playernotes.NoteError(playernotes.NO_CHARACTER)
        area = area_id if area_id is not None else current
        if not area:
            raise playernotes.NoteError(playernotes.NO_ZONE)
        note = self.player_notes.save(character, area, text)
        self.state.set_player_notes(self.player_notes.book())
        return note

    # -- OVL-CARD-SLOT (F-118)
    def _save_overlay_view(self):
        """The overlay view store, atomic, ASCII and LF (jsonfile); raises
        on a failed write (the Saver retries it)."""
        doc = self.state.overlay_doc()
        try:
            jsonfile.write_json(self.overlay_view_path, doc)
        except OSError:
            self.state.overlay_doc(failed=True)
            raise

    def _tick_overlay_view(self):
        """Save the overlay view store when it changed (from tick_guide;
        no tick of its own). True when nothing is left unsaved."""
        if self.state.overlay.dirty:
            self._overlay_saver.mark()
        return self._overlay_saver.flush()

    def show_overlay_sample(self):
        """OVL-CARD-SLOT: the Settings button's sample card, on the overlay
        for overlayview.SAMPLE_S, then gone by itself. Display state only:
        nothing is recorded and nothing is sent to the game."""
        return self.state.set_overlay_sample()

    def _clear_visits(self):
        """Caller holds self._lock. The empty book is written at once (a
        click; a failure is retried by the visits Saver) and the .bak is
        removed even when that write fails: a cleared store keeps no copy
        (decision 0036 amendment 2026-11-18)."""
        self.state.clear_visits()
        saver = self.savers["visits"]
        saver.mark()
        saver.flush(force=True)
        runhistory.drop_bak(self.visits_path)

    def tick_ladder(self, on=None):
        """UTIL-MAP-LADDER: save the session's finished maps (run history
        on) and publish the all-sessions ladder; off publishes none. True
        when the file was written. RUN-DURABLE-STORES: an unsaved change
        is retried first; new maps wait in the state while it fails.
        RUN-LADDER-TICK (AUDIT-P8-LOW P8-5): the finished maps are recorded
        only when they changed (a map closed, a character switch, a clear,
        run history turned on) and the ladder returns its cached view while
        nothing that shapes it changed, so a quiet tick costs no matching."""
        if on is None:
            on = self.history_enabled()
        saver = self.savers["ladder"]
        was_dirty = saver.dirty
        wrote = self._flush("ladder") and was_dirty
        if not on:
            self._ladder_key = None  # turned on again: record what closed meanwhile
            self.state.set_map_ladder(None)
            return wrote
        character, rows = self.state.map_ladder_rows()
        since = self._ladder_since
        if since is not None:
            rows = [r for r in rows if isinstance(r.get("opened_at"), (int, float))
                    and r["opened_at"] > since]
        if not saver.dirty:
            done = [r for r in rows if r.get("done")]
            key = (character, since, self.ladder.rev,
                   tuple((r.get("area_id"), r.get("seed"), r.get("opened_at")) for r in done))
            if key != self._ladder_key:
                wrote = self._store_op("ladder",
                                       lambda: self.ladder.record(character, done)) or wrote
                if not saver.dirty:  # a failed save records again after its retry
                    self._ladder_key = key[:2] + (self.ladder.rev,) + key[3:]
        with self._lock:
            view = self.ladder.view(character, rows)
        self.state.set_map_ladder(view)
        return wrote

    def set_history(self, enabled=None, clear=False):
        """The dashboard switch and clear button."""
        if enabled is not None:
            self._write_config({runhistory.CONFIG_KEY: bool(enabled)})
        if clear:
            # the current run is cleared too: it is saved again only when
            # its next act split closes
            rec = self.state.run_record()
            with self._lock:
                self.history.clear()
                self.ladder.clear()  # UTIL-MAP-LADDER: same switch, same button
                self._clear_visits()  # ZONE-GUIDE: same switch, same button
                self._ladder_since = self.state.now()
                self._history_key = ((rec["started_at"], rec["closed"], rec["finished"])
                                     if rec else None)
                # TC-WORN-WIRE (decision 0052): the worn set, same button;
                # a failed write leaves it empty in memory (the next wear
                # writes the file again)
                try:
                    self.worn.clear()
                except OSError:
                    LOG.warning("worn gear clear: the file was not written")
                # UTIL-MULTICHAR: the parked characters' runs likewise
                self._parked_keys = {}
                for name in self.state.character_names()[1:]:
                    prec = self.state.parked_record(name)
                    if prec is not None:
                        self._parked_keys[name] = (prec["started_at"], prec["closed"],
                                                   prec["finished"])
        self.tick_history()
        return self.state.snapshot()["run_history"]

    # -- NEWBIE-HINTS
    def reset_hints(self):
        """The dashboard's "reset hints" click."""
        return self.state.reset_hints()

    # -- UTIL-PRICE-WATCH
    def watch_pct(self):
        return pricewatch.pct_setting(self._config().get(pricewatch.CONFIG_KEY))

    def tick_watch(self):
        """From the core's loop: while web data is on, re-read the watched
        items from the cached price book once per book refresh (no
        request), then publish the view. True when a price changed."""
        on = self.web_data_enabled()
        book = getattr(self.rates, "book", None)
        stamps = []
        if book is not None:
            stamps = sorted(t.get("checked_at") for t in (book.doc.get("types") or {}).values()
                            if isinstance(t, dict)
                            and isinstance(t.get("checked_at"), (int, float)))
        key = (on, tuple(stamps), self.rates.doc.get("checked_at"), len(self.watch.items))
        changed = False
        # RUN-DURABLE-STORES: a refresh or press whose save failed is
        # written again from here with back-off (the prices are in memory)
        self._flush("watch")
        if key != self._watch_key:
            if on:
                changed = self._store_op("watch",
                                         lambda: self.watch.refresh(self.rates.lookup))
            self._watch_key = key
        self.state.set_price_watch(self.watch.view(on, self.watch_pct()))
        return changed

    def clear_watch(self):
        with self._lock:
            self.watch.clear()
        self._watch_key = None
        self.tick_watch()
        return self.state.snapshot()["price_watch"]

    # -- web data opt-in (decision 0013)
    # AREA-AUDIT P5-4: FAT keeps a 2 s mtime, SMB / exFAT can be as coarse.
    CONFIG_COARSE_S = 2.0

    def _read_config_bytes(self):
        return self.config_path.read_bytes()

    def _config(self):
        """The local config as a fresh dict ({} when missing or bad).
        AREA-AUDIT P4-4: the 0.5 s loop tick asks for it, so the file is
        stat-ed each call and read and parsed only when its mtime or size
        changed. AREA-AUDIT P5-4: on a coarse-timestamp filesystem a
        same-size rewrite inside one tick keeps (mtime, size), so while
        the last read was within CONFIG_COARSE_S of the file's mtime the
        bytes are re-read and compared (a hash); once a read lands later
        than that, any further write must move the mtime and the stat
        alone decides again. GATE-FIX-37 (B3): inside one tick_all pass,
        on the loop's own thread, the first call's stat is reused, so a
        pass stats the file once; _write_config drops it, and any other
        thread or a call outside a pass stats as before."""
        pass_ = getattr(self, "_config_pass", None)
        if pass_ is not None and pass_[0] != threading.get_ident():
            pass_ = None
        st = pass_[1] if pass_ is not None else None
        if st is None:
            try:
                st = self.config_path.stat()
            except OSError:
                st = False
            if pass_ is not None:
                pass_[1] = st
        if st is False:
            self._config_cache = None
            return {}
        key = (st.st_mtime_ns, st.st_size)
        cache = getattr(self, "_config_cache", None)
        if cache is not None and cache[0] == key and cache[3]:
            return dict(cache[1])
        read_at = time.time()
        if st.st_size > paths.LOCAL_CONFIG_MAX_BYTES:
            # CONFIG-READ-BOUND: an oversized hand edit is never read whole
            # on the tick; it reads like a damaged file (.bak, else {})
            restored = self._config_from_bak()
            cfg = restored if restored is not None else {}
            self._config_cache = (key, cfg, None, True)
            return dict(cfg)
        try:
            raw = self._read_config_bytes()
        except OSError:
            self._config_cache = None
            return {}
        digest = hashlib.blake2b(raw, digest_size=16).digest()
        stable = read_at - st.st_mtime_ns / 1e9 > self.CONFIG_COARSE_S
        if cache is not None and cache[0] == key and cache[2] == digest:
            self._config_cache = (key, cache[1], digest, stable)
            return dict(cache[1])
        try:
            cfg = json.loads(raw.decode("utf-8"))
        except ValueError:
            cfg = None
        if not isinstance(cfg, dict):
            # RUN-DURABLE-STORES: a damaged file comes back from its .bak
            # (rewritten on disk, so the next call stats a new key; if that
            # write failed, the damaged file's key keeps the restored copy
            # cached, so the .bak is not re-read on every call)
            restored = self._config_from_bak()
            cfg = restored if restored is not None else {}
        self._config_cache = (key, cfg, digest, stable)
        return dict(self._config_cache[1])

    def tc_calc_enabled(self):
        """AUDIT-TC-WIRE: the optional PoB calc opt-in (default off)."""
        return self._config().get("tc_calc") is True

    def web_data_enabled(self):
        """True only when the user turned web data on (default off)."""
        return self._config().get("web_data") is True

    def web_data_acked(self):
        """REL-UPDATE-WIRE (ruling Q-21): the opt-in wording version the
        player acknowledged ("web_data_ack" in the local config, written
        only by set_web_data from the web-data POST; never imported), or
        None. updates.ack_ok decides whether it covers the current wording."""
        value = self._config().get(ACK_KEY)
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    def update_click_only(self):
        """REL-UPDATE-TRIGGER (decision 0065): the Settings switch
        "update_click_only" (default off): on, the updater starts only on
        'Update now'."""
        return self._config().get(updates.CLICK_ONLY_KEY) is True

    def contact(self):
        """UA-CONTACT: the User-Agent contact from the gitignored local
        config ("contact"), cleaned; None when unset or unusable."""
        return webfetch.clean_contact(self._config().get(webfetch.CONTACT_KEY))

    def effective_contact(self):
        """DATA-CONTACT-DEFAULT: the contact requests send: the typed one
        (contact()), else the project's issues page; None when neither."""
        return webfetch.effective_contact(self._config().get(webfetch.CONTACT_KEY),
                                          self._contact_default)

    def web_data_sentence(self):
        """UX-WEBDATA-SENTENCE-TRUE: the web-data opt-in sentence for this
        copy (server/al/text/webdata.py), picked by the rates client's
        release gate (decision 0072: an installed copy asks poe.ninja for
        nothing while RELEASE_POLLING is off; unknown counts as installed)."""
        return webdata_text.sentence(self.rates.release_blocked())

    def web_blocked_reason(self):
        """Why poe.ninja fetches are off now ("web data off", "release
        build", "contact not set") or None: the rates client's own gate."""
        return self.rates.blocked_reason()

    def league_setting(self):
        """The "league" key of the local config as the player set it (the
        picker or a hand edit), or None."""
        value = self._config().get("league")
        return value if isinstance(value, str) and value.strip() else None

    def configured_league(self):
        """The configured league to price and link: league_setting(), with
        a solo league mapped to its trade league from the cached list
        (DATA-LEAGUE-PICKER-API, leagues.trade_league_of), so RatesClient
        and the trade links both use the trade league. None when unset."""
        value = self.league_setting()
        rates = getattr(self, "rates", None)  # None while __init__ builds it
        if value is None or rates is None:
            return value
        return leagues.trade_league_of(value, rates.doc.get("leagues"))

    def league_names(self):
        """The display names of poe.ninja's cached leagues list, in its
        order (newest first); [] while none is cached. Never a request."""
        return [e["name"] for e in leagues.entries(self.rates.doc.get("leagues"))]

    def league_auto(self):
        """The display name of the auto league (the first of the cached
        list, decision 0026), or None. Never a request."""
        auto = self.rates.doc.get("league_auto")
        if not (isinstance(auto, str) and auto.strip()):
            return None
        return leagues.name_of(self.rates.doc.get("leagues"), auto) or auto

    def league_choice(self, value):
        """DATA-LEAGUE-PICKER-API: the value set_league would store for
        `value`: the cached entry's display name, or '' for '' / blank
        (clears the key). Raises ValueError (settingsio.SettingsError) for a
        value settingsio.ALLOWED["league"] refuses or one outside the
        cached leagues list. Writes nothing."""
        if not isinstance(value, str):
            raise ValueError("the league must be text")
        if not value.strip():
            return ""
        checked = settingsio.ALLOWED["league"](value)
        hit = leagues.entry_of(self.rates.doc.get("leagues"), checked)
        if hit is None:
            raise ValueError("not a league in the cached list")
        return hit["name"]

    def set_league(self, value):
        """DATA-LEAGUE-PICKER-API (F-141): store the league picked in the
        dashboard as "league" in the local config; '' (or blank) removes
        the key, so the auto league is followed again (decision 0026).
        Checked by league_choice first, nothing written on a refusal.
        Makes no request: the next due refresh prices the new league
        (the hourly gates decide). Raises ValueError for a refused value
        and ConfigUnreadable (an OSError) on a hand-broken file. Returns
        the stored name or None."""
        stored = self.league_choice(value)
        with self._lock:
            cfg = self._read_config_strict()
            if stored:
                cfg["league"] = stored
            else:
                cfg.pop("league", None)
            jsonfile.write_json(self.config_path, cfg, indent=2, backup=True)
            self._private_config()
        return stored or None

    def trade_league(self):
        """UTIL-1.0-READY: the league for the offline trade links and the
        price card label: the configured one, else the current league read
        from poe.ninja's cached leagues list while web data is on (so a new
        league, e.g. PoE2 1.0's, is followed without a setting), else None
        (trade.py then uses Standard). Never a request."""
        configured = self.configured_league()
        if configured:
            return configured
        if not self.web_data_enabled():
            return None
        league = self.rates.doc.get("league")
        return league.strip() if isinstance(league, str) and league.strip() else None

    def set_web_data(self, enabled, ack=None):
        """Persist the opt-in in the local config, keeping every other key
        (the contact included; only set_contact writes it). AREA-AUDIT
        P5-1: raises ConfigUnreadable on a hand-broken file.
        REL-UPDATE-WIRE: `enabled` None keeps the switch as it is; `ack`
        (the wording version the page showed, which must be
        updates.WORDING_VERSION, else ValueError with nothing written)
        stores "web_data_ack" in the same write. Returns the switch."""
        if ack is not None and not (isinstance(ack, int) and not isinstance(ack, bool)
                                    and ack == updates.WORDING_VERSION):
            raise ValueError("not the current wording version")
        change = {}
        if enabled is not None:
            change["web_data"] = bool(enabled)
        if ack is not None:
            change[ACK_KEY] = updates.WORDING_VERSION
        if change:
            self._write_config(change)
        if enabled:
            self.rates.refresh_async()
        return bool(enabled) if enabled is not None else self.web_data_enabled()

    # -- PLAY-TD-04B-THEME-CHOICE (TD-04, F-086): the Theme choice
    def theme(self):
        """The dashboard's Theme choice ("theme" in the local config): one
        of settingsio.THEMES, "dark" when unset or not a known choice."""
        value = self._config().get(THEME_KEY)
        return value if value in settingsio.THEMES else settingsio.THEME_DEFAULT

    def set_theme(self, value):
        """GET / POST /api/theme: store the Theme choice, keeping every
        other key. ValueError (nothing written) for a value that is not one
        of settingsio.THEMES; ConfigUnreadable (an OSError) on a hand-broken
        config, as set_web_data. Returns the stored choice."""
        if not isinstance(value, str) or value not in settingsio.THEMES:
            raise ValueError("not a theme choice")
        self._write_config({THEME_KEY: value})
        return value

    # -- TRADE-LINKS-OPT-IN (decision 0017 amendment 2026-12-24)
    def trade_links_enabled(self):
        """The "Show trade links" setting ("trade_links" in the local
        config): off unless it says true. It never touches web data."""
        return self._config().get(TRADE_LINKS_KEY) is True

    def set_trade_links(self, on):
        """GET / POST /api/trade-links: store the choice, keeping every
        other key, and apply it at once. An OSError (nothing changed) when
        the config cannot be written. Returns the stored choice."""
        self._write_config({TRADE_LINKS_KEY: on is True})
        self.tick_trade_links()
        return on is True

    def tick_trade_links(self):
        """Also a plug tick (plug/tradelinks.py): the cards on show follow
        the setting, and the page reads the build's "look for next" rows
        again (calc_rev). True when it changed."""
        if not self.state.set_trade_links(self.trade_links_enabled()):
            return False
        self.state.bump_calc_rev()
        return True

    def tick_update(self, now=None):
        """REL-UPDATE-WIRE (decision 0065), ZERO-CLICK, from tick_sources:
        start the day's one release read on a daemon thread when the
        UpdateClient allows it (web data on, the wording acknowledged, the
        repository constant set) and it is due (24 h, a server wait
        honoured); a read still running is never doubled. The snapshot
        'update' block is published again when the opt-in or the
        acknowledgement changed and when a read ends. No request is made
        on the loop thread. Returns the started thread or None. `now`
        (epoch s) is for tests; None reads the client's clock.
        REL-UPDATE-TRIGGER: also tick_trigger() (the updater start) on
        every pass; the click-only switch is part of the publish key. The
        local config is read once per pass (the tick stat budget).
        REL-WITHDRAW-RECHECK: returns the confirming read's thread when
        tick_idle_apply started one this pass."""
        cfg = self._config()
        ack = cfg.get(ACK_KEY)
        ack = ack if isinstance(ack, int) and not isinstance(ack, bool) else None
        key = (cfg.get("web_data") is True, ack, cfg.get(updates.CLICK_ONLY_KEY) is True)
        if key != self._update_key:
            self._update_key = key
            self.publish_update()
        client = self.updates
        allowed = bool(client.repo) and key[0] and updates.ack_ok(ack)
        before = self._update_thread
        self.tick_trigger(now, allowed=allowed, click_only=key[2])
        running = self._update_thread
        if running is not None and running.is_alive():
            # REL-WITHDRAW-RECHECK: a confirming read started by this pass
            return running if running is not before else None
        when = float(client.clock() if now is None else now)
        if not (allowed and client.due(when)):
            return None

        def run():
            try:
                client.tick(when)
            finally:
                self.publish_update()

        thread = threading.Thread(target=run, name="al-update-check", daemon=True)
        self._update_thread = thread
        thread.start()
        return thread

    def tick_trigger(self, now=None, allowed=None, click_only=None):
        """REL-UPDATE-TRIGGER (F-077), ZERO-CLICK, from tick_update: with a
        newer release in the cached answer, the release check allowed (web
        data on, the wording acknowledged), the click-only switch off and
        game_idle true (decision 0029: the log's staleness, never a process
        check), start the installer's `update --yes` process hidden at
        below-normal priority (UpdateClient.maybe_start: once a day per
        version, never beside a run still going, never in a checkout). The
        'update' block is published again when such a run ends (its staged
        version). True when a run started. `allowed`: the release check
        gate as tick_update read it (None: ask the client); `click_only`:
        the switch as tick_update read it (None: read the config).
        REL-UPDATE-IDLE-APPLY: also tick_idle_apply() while no run goes."""
        client = self.updates
        alive = client.running()
        if self._update_child_running and not alive:
            # REL-DOWNLOAD-RESUME: the ended run's result sets the next hold
            facts = self._install_facts()
            client.note_result(facts.get("last") if isinstance(facts, dict) else None)
            self.publish_update()
            if self._apply_after_run:
                self._apply_after_run = False
                self._ask_apply()
        self._update_child_running = alive
        if alive:
            return False
        when = float(client.clock() if now is None else now)
        self.tick_idle_apply(when, click_only=click_only)
        if not (client.allowed() if allowed is None else allowed):
            return False
        started = client.maybe_start(when, self.game_idle(), spawn=self.update_spawn,
                                     staged=self._staged_version)
        if started:
            self._update_child_running = client.running()
        return started

    def update_now(self):
        """REL-UPDATE-TRIGGER: 'Update now' (the token-gated POST
        /api/update-now, the player's click): start the installer's update
        process at once, without the game_idle gate and whatever the
        click-only switch says (UpdateClient.update_now). Nothing while web
        data is off or its wording is not acknowledged, and never in a
        checkout. The core only starts that process; it downloads nothing
        itself. Returns the client's fixed word (started, running, off,
        checkout, current, staged or failed)."""
        word = self.updates.update_now(spawn=self.update_spawn, staged=self._staged_version)
        if word == updates.STARTED:
            self._update_child_running = self.updates.running()
            self._apply_after_run = True
        elif word == updates.STAGED:
            self._ask_apply()
        self.publish_update()
        return word

    def _ask_apply(self):
        """REL-UPDATE-APPLY-NOW: one 'Update now' click finishes the update.
        When this installed copy has a staged version, write
        <runtime>/apply_now.request ({"version": <staged>}, no path); the
        desktop client takes it on its watch (launcher.takeApplyRequest),
        stops this core through stop.request and runs the installer's
        apply-staged. Only after the click: right away when the release was
        staged already, else when the click's update run ends. True when
        the request was written; a failed write is logged, never raised
        (the version then applies at the next client start)."""
        return self._write_apply_request(self._staged_version())

    def _write_apply_request(self, version):
        """<runtime>/apply_now.request ({"version": <version>}); True when
        written, a failed write logged, never raised."""
        if not version:
            return False
        try:
            jsonfile.write_json(self.runtime / updates.APPLY_REQUEST, {"version": version})
        except OSError as exc:
            LOG.warning("update: apply request not written (%s)", type(exc).__name__)
            return False
        return True

    def press_held(self):
        """REL-UPDATE-IDLE-APPLY: True while an item press runs or ended
        under calcwire.PRESS_HOLD_S ago, or the calc holds a press
        (Provider.held: a call in flight or one that ended under
        PRESS_HOLD_S ago, a press between two of its stages)."""
        with self._press_lock:
            if self._presses > 0:
                return True
            end = self._press_end
        if end is not None and time.monotonic() - end < calcwire.PRESS_HOLD_S:
            return True
        try:
            return bool(self.tc_provider.held())
        except Exception:  # noqa: BLE001 - unknown reads as held
            return True

    def tick_idle_apply(self, now=None, click_only=None):
        """REL-UPDATE-IDLE-APPLY (decision 0102 item 5), ZERO-CLICK, from
        tick_trigger while no update run goes: when this installed copy's
        newest staged version is due (updates.staged_due: the installer's
        apply_after and staged floor rule) and not withdrawn by the cached
        latest answer, game_idle is true (decision 0029, never a process
        check), "update_click_only" is off and no press or calc is held
        (press_held), write <runtime>/apply_now.request once per version so
        the desktop client's applyNow stops the core, runs apply-staged and
        relaunches. The cheap memory gates come first and the staged files
        are read at most every updates.IDLE_APPLY_EVERY_S. A client that is
        not running leaves the request to its next start, and the next
        client start's own apply-staged --if-due stays the fallback;
        rollback and confirm are the installer's, unchanged. True when the
        request was written. REL-WITHDRAW-RECHECK: a due version is asked
        for only when a releases/latest answer read at or after its due
        time still names it (UpdateClient.confirmation); with none, one
        confirming read per staged version runs on a daemon thread
        (web data on and acknowledged, the server's waits honoured), and
        with web data off nothing is read and the idle game applies
        nothing."""
        when = float(self.updates.clock() if now is None else now)
        try:
            idle = self.game_idle()
        except Exception:  # noqa: BLE001 - unknown reads as not idle
            idle = False
        if idle is not True:
            return False
        nxt = self._idle_apply_next
        if nxt is not None and when < nxt and when > nxt - 2 * updates.IDLE_APPLY_EVERY_S:
            return False
        if (self.update_click_only() if click_only is None else click_only) is True:
            return False
        if self.press_held():
            return False
        self._idle_apply_next = when + updates.IDLE_APPLY_EVERY_S
        facts = self._install_facts()
        staged = facts.get("staged") if isinstance(facts, dict) else None
        version = staged.get("version") if isinstance(staged, dict) else None
        record = self._apply_asked_record(version, drop=isinstance(facts, dict))
        # AUDIT-61-IDLE-REASK (audit 2026-12-03 P3-6): an apply that ended
        # "busy" after this version's last ask left this core running; it
        # may ask again, bounded by ask_gate's gap and daily cap
        if version and version == self._idle_apply_asked and updates.ended_busy(record):
            self._idle_apply_asked = None
        if not isinstance(staged, dict) or facts.get("pending_confirm") is True:
            return False
        if not version or version == self._idle_apply_asked:
            return False
        if not updates.staged_due(staged.get("apply_after"), staged.get("staged_at"), when):
            return False
        # REL-APPLY-LOOP-BOUND: at most APPLY_ASK_MAX asks a local day,
        # APPLY_ASK_GAP_S apart, counted across core restarts; a request the
        # client has not taken yet is neither written nor counted again
        if updates.ask_gate(record, version, when) != updates.ASK:
            return False
        if self._pending_apply_request() == version:
            self._idle_apply_asked = version
            return False
        if updates.withdrawn_by(self.updates.cached_latest(), version):
            return False
        # REL-WITHDRAW-RECHECK (research 0070 F1, decision 0065 / 0102
        # amendment 2026-11-30): apply only when an answer read at or after
        # the due time still names this version; else make that one
        # confirming read on a daemon thread (never on the loop thread)
        due = updates.due_at(staged.get("apply_after"), staged.get("staged_at"), when)
        verdict = self.updates.confirmation(version, due, when)
        if verdict == updates.NEED_READ:
            self._start_confirm(version, due, when)
            return False
        if verdict != updates.CONFIRMED:
            return False
        if not self._count_apply_ask(record, version, when):
            return False  # an uncounted ask could loop again: ask nothing
        if not self._write_apply_request(version):
            return False
        self._idle_apply_asked = version
        LOG.info("update: %s is due and the game is idle; asked the client to apply it",
                 version)
        return True

    def _apply_asked_record(self, version, drop=True):
        """REL-APPLY-LOOP-BOUND: the idle apply's ask record
        (updates.read_apply_asked) for the staged `version`; a record of
        another version, or any record while nothing is staged, is removed
        when `drop` (the install facts were read) and reads as None."""
        record = updates.read_apply_asked(self.runtime)
        if record is None or record["version"] == version:
            return record
        if drop:
            try:
                (self.runtime / updates.APPLY_ASKED).unlink()
            except FileNotFoundError:
                pass
            except OSError as exc:
                LOG.warning("update: ask record not removed (%s)", type(exc).__name__)
        return None

    def _pending_apply_request(self):
        """The version an apply request the client has not taken yet names,
        or None."""
        doc = jsonfile.read_json(self.runtime / updates.APPLY_REQUEST, max_bytes=4096,
                                 kind=dict)
        return doc.get("version") if isinstance(doc, dict) else None

    def _count_apply_ask(self, record, version, when):
        """REL-APPLY-LOOP-BOUND: write the ask record after one more ask
        (private, like the runtime's other files). True when written; a
        failed write is logged, never raised."""
        doc = updates.next_apply_asked(record, version, when)
        try:
            write_private(self.runtime / updates.APPLY_ASKED, json.dumps(doc) + "\n")
        except OSError as exc:
            LOG.warning("update: ask record not written (%s)", type(exc).__name__)
            return False
        return True

    def _start_confirm(self, version, due, when):
        """REL-WITHDRAW-RECHECK: run UpdateClient.confirm on the release
        check's daemon thread slot (never beside a read still going); the
        next idle-apply pass looks again as soon as it ends. Returns the
        started thread or None."""
        running = self._update_thread
        if running is not None and running.is_alive():
            return None
        client = self.updates

        def run():
            try:
                client.confirm(version, due, when)
            finally:
                self._idle_apply_next = None
                self.publish_update()

        thread = threading.Thread(target=run, name="al-update-confirm", daemon=True)
        self._update_thread = thread
        thread.start()
        return thread

    def _staged_version(self):
        """The newest staged version of an installed copy
        (_install_facts()["staged"]), or None."""
        facts = self._install_facts()
        staged = facts.get("staged") if isinstance(facts, dict) else None
        return staged.get("version") if isinstance(staged, dict) else None

    def publish_update(self):
        """REL-UPDATE-WIRE: hand UpdateClient.view() to the state as the
        snapshot's 'update' block (no event, no card text). True on a
        change. REL-UPDATE-TRIGGER: the block also carries "staged" (the
        staged version of an installed copy, or None) and "click_only"
        (the Settings switch)."""
        view = dict(self.updates.view(), staged=self._staged_version(),
                    click_only=self.update_click_only())
        return self.state.set_update(view)

    def set_contact(self, value):
        """DATA-CONTACT-FIELD (F-018): store the User-Agent contact typed
        in the dashboard as "contact" in the gitignored local config, its
        only store (decision 0015); '' (or blank) removes the key. The value
        is never returned, echoed or logged. Raises ValueError for an
        unusable value (webfetch.clean_contact) with nothing written, and
        ConfigUnreadable (an OSError) on a hand-broken file. A set contact
        starts a due price refresh at once (the opt-in and the hourly gates
        still decide). Returns True when a contact is now set."""
        if not isinstance(value, str):
            raise ValueError("the contact must be text")
        cleaned = webfetch.clean_contact(value) if value.strip() else ""
        if cleaned is None:
            raise ValueError("unusable contact")
        with self._lock:
            cfg = self._read_config_strict()
            if cleaned:
                cfg[webfetch.CONTACT_KEY] = cleaned
            else:
                cfg.pop(webfetch.CONTACT_KEY, None)
            jsonfile.write_json(self.config_path, cfg, indent=2, backup=True)
            self._private_config()
        if cleaned:
            self.rates.refresh_async()
        return bool(cleaned)

    def note_rates_read(self, now=None):
        """DATA-PRICE-REFRESH-CORE: a page read /api/rates (monotonic s)."""
        self.rates_read_at = time.monotonic() if now is None else now

    def tick_prices(self, now=None):
        """DATA-PRICE-REFRESH-CORE (F-036), from the core loop: at most once
        a minute, while web data is on and either the log is active
        (consented and not idle, decision 0029) or /api/rates was read in
        the last 10 minutes, start a due price refresh. The hourly gates,
        the back-off and the contact rule of RatesClient.refresh_async still
        decide; no request is made here. True when a refresh started."""
        now = time.monotonic() if now is None else now
        gate = self.price_gate
        if not gate.ready(now):
            return False
        web_on = self.web_data_enabled()
        idle = True
        if web_on:
            # read the way diag_facts reads it, once a minute at most
            tl = self.state.checks_facts()["tailer"]
            idle = not tl.get("consented") or bool(tl.get("idle"))
        if not gate.due(now, web_on, idle, self.rates_read_at):
            return False
        return bool(self.rates.refresh_async())

    def load_share_url(self, url):
        """TC-URL: fetch a pasted share URL once (opt-in, allowlist, size cap,
        no redirect off the allowlist) and load the fetched build text like
        a paste. Raises webfetch.FetchError (WebDataOff / UrlNotAllowed
        included), codec.CodeError or model.BuildError."""
        text = shareurl.fetch_build_text(url, enabled=self.web_data_enabled,
                                         fetch=self.web_fetch)
        return self.builds.load_code(text)

    # -- Client.txt location
    def locate_log(self):
        """A configured path is used as is, existing or not (it may appear
        later; Checks says when it is missing). Without one there is no
        path: AshLight never looks for Client.txt (SEC-STEAM-SCAN-A03)."""
        if self._configured_log:
            found = logfile.configured_log_file(self._configured_log)
        else:
            found = None
        self.log_path = found
        self.state.set_tailer(path=str(found) if found else None)
        return found

    # -- consent
    def consent_record(self):
        """The saved opt-in ({} when missing or bad). RUN-DURABLE-STORES: a
        half-written consent.json is restored from its .bak."""
        return jsonfile.read_json(self.consent_path, kind=dict, default={}, backup=True)

    def consented(self):
        return bool(self.consent_record().get("consented"))

    def ledger_consented(self):
        """RUN-LEDGER-CONSENT (decision 0071): the parse ledger's own opt-in,
        the "ledger" key of consent.json. Only an explicit {"consented":
        true} there counts, and only while the Client.txt opt-in is on; the
        Client.txt opt-in alone never grants it."""
        rec = self.consent_record()
        led = rec.get("ledger")
        return (bool(rec.get("consented")) and isinstance(led, dict)
                and led.get("consented") is True)

    def ledger_path(self):
        return self.runtime / LEDGER_FILE

    def _delete_ledger(self):
        """Revoking the ledger deletes its file (and a .bak of it): the
        player's choice to stop keeping it removes what was kept.
        RUN-LEDGER-WIRE: under ledger_lock, so a write in flight finishes
        first, and the in-memory ledger is emptied too."""
        with self.ledger_lock:
            wire = self.ledger_wire
            if wire is not None:
                wire.reset()
            for p in (self.ledger_path(), jsonfile.bak_path(self.ledger_path())):
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass
                except OSError:
                    LOG.warning("could not delete the parse ledger file")

    def record_ledger_consent(self, consented):
        """POST /api/consent {"ledger": bool}: record the parse ledger's own
        opt-in. Allowing it needs the Client.txt opt-in first (ValueError,
        nothing changed); revoking it deletes ops/runtime/logshapes.json.
        Returns the whole consent record."""
        rec = dict(self.consent_record())
        if consented and not rec.get("consented"):
            raise ValueError("the parse record needs the Client.txt opt-in first")
        rec["ledger"] = {"consented": bool(consented), "at": _utc_now(),
                         "file": LEDGER_FILE, "keeps": list(LEDGER_KEEPS)}
        write_private(self.consent_path, json.dumps(rec, indent=1) + "\n", backup=True)
        if not consented:
            self._delete_ledger()
        self.state.set_tailer(ledger=bool(consented))
        return rec

    def _keep_log_path(self, path):
        """SEC-LOG-PATH-PERSIST: write the checked, typed Client.txt path to
        the config file's "client_log" (as typed: the file or its folder),
        so the next core start uses it (locate_log). A config that cannot
        be written keeps the path for this run only; the consent goes on."""
        text = str(path)
        if self._config().get("client_log") == text:
            return
        try:
            self._write_config({"client_log": text})
        except OSError:
            LOG.warning("could not save the Client.txt path in the local config")

    def record_consent(self, consented, path=None):
        if path and not logfile.consent_path_ok(path):
            # AUDIT-HTTP-HARDEN S4: checked before any file system access.
            raise ValueError("path must be a local Client.txt or the folder holding it")
        if path and Path(path).name.lower() != logfile.LOG_NAME and Path(path).is_file():
            # SEC-NO-DISCOVERY: an existing file must be named Client.txt;
            # nothing is changed (the API answers 400).
            raise ValueError("path must be a local Client.txt or the folder holding it")
        if path:
            self._configured_log = path
            self.locate_log()
            self._keep_log_path(path)
        rec = {"consented": bool(consented), "at": _utc_now(), "app_version": VERSION,
               "file": "Client.txt", "derives": ["zone", "level", "deaths",
                                                 "whispers", "session times"]}
        # RUN-LEDGER-CONSENT (decision 0071): the ledger's own key is kept
        # while the Client.txt opt-in stays on; revoking the Client.txt
        # opt-in turns the ledger off too and deletes its file
        old = self.consent_record().get("ledger")
        if consented and isinstance(old, dict):
            rec["ledger"] = old
        elif not consented and isinstance(old, dict) and old.get("consented") is True:
            rec["ledger"] = dict(old, consented=False, at=_utc_now())
        write_private(self.consent_path, json.dumps(rec, indent=1) + "\n", backup=True)
        if not consented:
            self._delete_ledger()
        self.state.set_tailer(consented=bool(consented),
                              ledger=self.ledger_consented())
        if consented:
            self.start_tailing()
        else:
            self.stop_tailing()
        return rec

    # -- overlay layout (OVL-POS)
    def overlay_layout(self):
        return layout.load(self.config_path)

    def set_overlay_layout(self, changes):
        """Merge changes into the stored layout, persist, publish. Raises
        layout.LayoutError on a bad field."""
        if not isinstance(changes, dict):
            raise layout.LayoutError("layout must be an object")
        merged = dict(self.overlay_layout())
        merged.update(changes)
        with self._lock:
            saved = layout.save(self.config_path, merged)
            self._private_config()
        self.state.set_overlay_layout(saved)
        return saved

    def displays(self):
        return layout.read_displays(self.runtime)

    # -- tailing
    def feed_line(self, line):
        """One tailed line: parse, publish, then the parse ledger
        (RUN-LEDGER-WIRE, F-061): class and drift counters always, hit
        counts and masked shapes only while the ledger consent is on. A
        ledger error never stops the tailer. AUDIT-61-BUS-GUARD (P3-7): the
        bus guards its listeners, and the ledger is fed in a finally, so a
        publish error never skips it."""
        ev = parser.parse_line(line)
        try:
            if ev is not None:
                self.bus.publish(ev)
        finally:
            wire = self.ledger_wire
            if wire is not None:
                try:
                    wire.feed(line, ev)
                except Exception as exc:  # noqa: BLE001 - the tailer reads on
                    self._tick_errors.failed("ledger feed", exc)
        return ev

    def _on_status(self, ev):
        ev.setdefault("source", "tailer")
        self.bus.publish(ev)

    def _resume(self, path, end):
        """LIVE-RESUME: recover zone, character, class, level and deaths
        from the bytes before the tailer's start offset (decision 0008)."""
        t0 = time.perf_counter()
        fixed = self.state.character if self.state.character_fixed else None
        result = resume.scan(path, end=end, character=fixed)
        if result is None:
            # RUN-TAIL-HEAL-CORE: the counts are not recovered this time;
            # say so in the log (the tailer reads on either way).
            LOG.warning("the Client.txt resume scan could not read the file; "
                        "counts are not recovered")
            return
        fields = resume.state_fields(result)
        self.state.restore(fields)
        try:  # TEST-LIVE-EXIT: a game closed before the core started
            self.state.seed_last_line(os.path.getmtime(path))
        except OSError:
            pass
        recovered = [k for k in ("zone", "character", "class", "level", "area_id")
                     if fields.get(k) is not None]
        recovered += [k for k in ("deaths", "level_ups") if fields.get(k)]
        snap = self.state.snapshot()
        if snap["acts"]["splits"] and fields.get("act_areas"):
            recovered.append("acts")
        if fields.get("run_events") and snap["maps"]["count"]:
            recovered.append("maps")
        self.state.set_tailer(resume={
            "bytes": result["bytes_scanned"], "hit_marker": result["hit_marker"],
            "ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "recovered": recovered})

    def start_tailing(self):
        """Start the tailer when enabled, consented and the file is known."""
        with self._lock:
            if self.tailer is not None or not self.tail_enabled:
                return False
            if not self.consented():
                return False
            if self.log_path is None and self.locate_log() is None:
                return False
            self.tailer = logfile.Tailer(self.log_path, self.feed_line, self._on_status,
                                         poll_s=self.poll_s,
                                         start_at_end=self.start_at_end,
                                         on_resume=self._resume)
            self.tailer.start()
            return True

    def ensure_tailing(self, now=None):
        """TEST-E2E, ZERO-CLICK: called from the core's main loop. With
        consent recorded, start the tailer once a typed Client.txt path is
        known (the tailer itself waits for a missing file to appear). A
        configured path is never second-guessed and nothing is searched for
        (SEC-STEAM-SCAN-A03). Rate limited to one look per LOCATE_RETRY_S.
        True when a tailer was started.

        RUN-TAIL-HEAL-CORE (research 0050 R1, F10): a reader whose thread
        died is restarted on the first call that sees it (not rate limited
        by the locate look), then at most once per RESTART_MIN_S; it goes
        on from its own offset, so nothing is read twice."""
        now = time.monotonic() if now is None else now
        restarted = self._heal_reader(now)
        if restarted is not None:
            return restarted
        if now < self._next_locate:
            return False
        self._next_locate = now + LOCATE_RETRY_S
        if not self.tail_enabled or not self.consented():
            return False
        if self.tailer is None:
            return self.start_tailing()
        return False

    def reader_alive(self):
        """True while a tailer exists and its thread runs."""
        t = self.tailer
        return bool(t is not None and t.running)

    def _heal_reader(self, now):
        """None when there is no dead reader; else True when it was
        restarted now, False while the restart waits for RESTART_MIN_S."""
        t = self.tailer
        if t is None or t.running or not self.tail_enabled:
            return None
        if now < self._next_restart:
            return False
        self._next_restart = now + RESTART_MIN_S
        with self._lock:
            if self.tailer is not t:
                return False  # stopped or replaced meanwhile
            t.start()
        self.tailer_restarts += 1
        if self.tailer_restarts == 1:
            LOG.warning("the Client.txt reader had stopped; restarted it")
        else:
            LOG.warning("the Client.txt reader had stopped again; restarted it "
                        "(%d restarts)", self.tailer_restarts)
        self._on_status({"type": "tailer_restarted", "restarts": self.tailer_restarts})
        return True

    def stop_tailing(self):
        with self._lock:
            t, self.tailer = self.tailer, None
        if t is not None:
            t.stop()
        self.state.set_tailer(reading=False)

    def replay(self, lines):
        """Feed fixture lines through the parser (demos and tests)."""
        n = 0
        for line in lines:
            if self.feed_line(line) is not None:
                n += 1
        return n

    def tick_summary(self, now=None):
        """UTIL-SESSION-SUMMARY, ZERO-CLICK: from the core's main loop. Set
        the quiet-log idle state (TEST-LIVE-EXIT) and close an idle play
        stretch (with the price movers the dashboard has; no
        request) and save any new card. Returns the saved card or None."""
        idle = self.state.log_idle_due(now)  # TEST-LIVE-EXIT (decision 0029)
        if idle or self.state.session_end_due(now):
            movers = None
            if self.web_data_enabled():
                movers = self.rates.snapshot().get("movers")
            if idle:
                self.state.check_log_idle(now=now, movers=movers)
            self.state.check_session_end(now=now, movers=movers)
        # RUN-DURABLE-STORES: a card whose save failed waits in the queue
        # and is written from a later tick with back-off
        self._flush("summary")
        card = self.state.session_summary
        if not card or card.get("id") == self._summary_saved:
            return None
        self._summary_saved = card.get("id")
        with self._lock:
            self._summary_pending.append(card)
            del self._summary_pending[:-summary_mod.MAX_SAVED]
            self.savers["summary"].mark()
        self._flush("summary")
        return card

    def tick_sources(self, now=None):
        """TEST-FULLSTACK-SSE-IDLE, from the core's main loop: expire trade
        cards and publish the calc on / running state and the poe.ninja
        rates / price book check times in the snapshot, so turning the calc
        on or off and a price book refresh reach SSE clients at once. No
        request (one local config stat per tick; read only on change)."""
        self.state.expire_trades(now)
        # UTIL-UNDERLEVEL: the threshold setting (read only on change)
        self.state.set_underlevel_gap(self._config().get(underlevel.CONFIG_KEY))
        # UTIL-CAMPAIGN-CHECKS: the boots level setting (read only on change)
        self.state.set_campaign(boots_level=self._config().get(campaign.CONFIG_KEY))
        # AREA-AUDIT P7-6: the flask table again when its file changed (one
        # stat per tick; FlaskCache reads only on a new mtime / size)
        self.state.set_campaign(flasks=self.flask_table.get())
        # HOT-RELOAD: the zone level table likewise (it was read at start only)
        self.state.set_zone_table(self.zone_table.get())
        try:
            calc_on = self.tc_calc_enabled()
        except Exception:  # noqa: BLE001 - a bad config reads as off
            calc_on = False
        book = getattr(self.rates, "book", None)
        book_at = None
        if book is not None:
            stamps = [t.get("checked_at") for t in (book.doc.get("types") or {}).values()
                      if isinstance(t, dict) and isinstance(t.get("checked_at"), (int, float))]
            book_at = max(stamps) if stamps else None
        rates_at = self.rates.doc.get("checked_at")
        # AUDIT-61-WORNGAP-GATE: the process, not the held calc object
        up = getattr(self.tc_provider, "process_up", None)
        try:
            calc_running = bool(up() if callable(up) else self.tc_provider.running())
        except Exception:  # noqa: BLE001 - a broken provider reads as down
            calc_running = False
        changed = self.state.set_sources(
            calc_on=calc_on, calc_running=calc_running,
            # Path of Building does not load this build (decision 0022)
            calc_refused=calc_on and refused.why(self.builds.build) is not None,
            rates_checked_at=rates_at if isinstance(rates_at, (int, float)) else None,
            book_checked_at=book_at)
        # REL-UPDATE-WIRE: the release check rides this tick (the built-in
        # tick list is pinned, decision 0056); it starts a thread at most
        # once a day and makes no request here
        self.tick_update()
        return changed

    def reload_notes(self):
        """HOT-RELOAD: one line per data file holding its last good copy,
        then the supervisor's code reload error, if any."""
        notes = list(hotreload.REGISTRY.notes())
        code = hotreload.read_code_error(self.code_status.get())
        if code:
            notes.append(code)
        return notes

    def tick_reload(self):
        """HOT-RELOAD, ZERO-CLICK, from the core's main loop: stat the
        registered data files (re-read on change), and in a source checkout
        scan web/ (stat only, at most once a second); a change bumps
        reload_web, which every SSE stream sends as a "reload" event. A new
        or cleared note refreshes the Checks card at once. True when the
        dashboard was told to reload."""
        hotreload.REGISTRY.poll()
        notes = self.reload_notes()
        if notes != self._reload_notes:
            self._reload_notes = notes
            self.tick_diag(force=True)
        if self.web_watch is not None and self.web_watch.poll():
            self.reload_web += 1
            self.bus.wake_all()
            return True
        return False

    def tick_calc(self):
        """AREA-AUDIT P3-6, from the core's main loop: stop the shared calc
        process once the user turned "tc_calc" off. True when it stopped.
        TC-CALC-IDLE (F-154): also after IDLE_STOP_S without a calc call or
        while the game is idle: the state's game-idle flag, the decision
        0029 Client.txt staleness (never a process-list check), read only
        while a calc is running."""
        if not self.tc_provider.running():
            return False
        return self.tc_provider.reap(idle=self.game_idle())

    def game_idle(self):
        """The snapshot's game_idle flag (decision 0029) without building a
        snapshot: the log is consented to and has been stale for 20 min."""
        tailer = self.state.tailer
        return bool(tailer.get("consented") and tailer.get("idle"))

    # -- DIAG-SELF (ruling J)
    DIAG_TICK_S = 5.0

    def diag_facts(self, now=None):
        """The local facts the checks read (diag.checks). Keys starting
        with "_" are the values the report must mask, never shown.
        RUN-SEAMS: plug modules' facts(core, now) are merged in; a
        built-in key always wins."""
        now = time.time() if now is None else now
        # RUN-QUIET-FEED (F-093): the light accessor, never a whole snapshot
        sf = self.state.checks_facts()
        tl = sf["tailer"]
        log = self.log_path
        try:
            log_found = bool(log) and Path(log).is_file()
        except OSError:
            log_found = False
        rates = self.rates.doc if isinstance(self.rates.doc, dict) else {}
        calc_on = self.tc_calc_enabled()
        st = None
        try:
            st = self.procs_status()
        except Exception:  # noqa: BLE001 - a process list error reads unknown
            st = None
        def live(name):
            return bool(((st or {}).get(name) or {}).get("live")) if st else None
        overlay = live("overlay")
        hk_file = self.hotkeys_runtime()
        try:
            zones_at = self._zones_path.stat().st_mtime
        except OSError:
            zones_at = None
        all_paths = {}
        if self._real:
            try:
                all_paths = {"_repo": str(paths.repo_root()),
                             "_sidecar": str(paths.sidecar_root())}
            except Exception:  # noqa: BLE001
                all_paths = {}
        built = dict(all_paths, **{
            "log_found": log_found, "log_configured": bool(self._configured_log),
            "consented": bool(tl.get("consented")),
            # RUN-TAIL-HEAL-CORE: the flag follows the reader thread, so a
            # dead reader never reads PASS before it is restarted
            "reading": bool(tl.get("reading")) and self.reader_alive(),
            "unreadable": bool(tl.get("unreadable")),
            "last_line_at": tl.get("last_line_at"),
            "idle": bool(tl.get("idle")), "character_seen": bool(sf["character"]),
            "lang": sf["lang"],
            "web_data": self.web_data_enabled(), "contact_set": self.effective_contact() is not None,
            "book_checked_at": sf["book_checked_at"] or sf["rates_checked_at"],
            "book_error": rates.get("last_error"),
            "price_source": self.state.price_source,
            "calc_on": calc_on, "calc_status": self.calc_status() if calc_on else None,
            "snapshot": sf["levels"],
            "snapshot_at": zones_at,
            "overlay": overlay, "supervisor": live("supervisor"),
            # HOTKEYS-LIVE (OVL-KEYS-CORE): the keys view from the client's
            # runtime file; the overlay log is read only while there is none
            "hotkeys": self.hotkeys_view() if hk_file is not None else None,
            "hotkey": (diag.hotkey_registered(self.overlay_log)
                       if overlay and hk_file is None else None),
            "port": self.port,
            "reload_notes": self.reload_notes(),
            # GGG-DOCS-WATCH (decision 0044): tools/ggg_docs_watch.py flag
            "ggg_reg_open": self._ggg_reg_open(),
            # LOOP-DEV-CHECKS (F-125, AUTO-08, F-130): the dev loop status
            # file's age and the tracked Electron pin's end of life, local
            # reads only; a test core reads neither
            "loop_tick_age_s": (diag.loop_tick_age(paths.repo_root(), now)
                                if self._real else None),
            "electron_eol": diag.electron_eol(paths.repo_root()) if self._real else None,
            # SEC-ACL-CHECK: folder names from the start-up audit, no path
            "acl_open": list(self.acl_open) if self.acl_open is not None else None,
            # OBS-CRASH: why the core and the desktop client last exited
            # (this core's runtime dir; missing file = None)
            "last_exit": exitrecord.read(self.runtime),
            "client_exit": exitrecord.read_client(self.runtime),
            "started_at": self.started_at,
            # REL-UPDATE-CHECKS (F-077, DEP-11): the installed copy's marker,
            # staged version and last update result; read only
            "install": self._install_capped(self._install_facts(), now),
            "_log_path": str(log) if log else None,
            "_contact": self.effective_contact(), "_character": sf["character"],
        })
        return dict(diag_data.facts(self, plug.collect_facts(self, now)), **built)

    # REL-UPDATE-CHECKS: the update words the installer writes (switch.py,
    # update.py); any other word reads as no result
    _UPDATE_ACTIONS = ("update", "apply", "rollback", "confirm")
    _UPDATE_STAGES = ("space", "download")
    _STAGED_MAX_BYTES = 64 * 1024
    _REPORT_MAX_BYTES = 256 * 1024

    @staticmethod
    def _install_version(value):
        """(key, text) of a SemVer word X.Y.Z[-pre], else None (a pre-release
        sorts below its release)."""
        if not isinstance(value, str) or len(value) > 40:
            return None
        core, _, pre = value.partition("-")
        nums = core.split(".")
        if len(nums) != 3 or not all(n.isdigit() for n in nums):
            return None
        if "-" in value and not all(p.isalnum() for p in pre.split(".")):
            return None
        ids = tuple((0, int(x), "") if x.isdigit() else (1, 0, x)
                    for x in pre.split(".")) if pre else ()
        return (tuple(int(n) for n in nums) + ((0, ids) if pre else (1, ())), value)

    @staticmethod
    def _install_time(value):
        """Epoch seconds of an installer stamp (ISO 8601 UTC), else None."""
        if not isinstance(value, str) or len(value) > 40:
            return None
        try:
            when = _dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=_dt.timezone.utc)
        return when.timestamp()

    def _install_capped(self, facts, now):
        """REL-APPLY-LOOP-BOUND: the install facts plus "apply_capped" (True
        when the day's idle asks for the staged version are used up), read
        from the ask record only; nothing is removed here."""
        if not isinstance(facts, dict) or facts.get("mode") != "installed":
            return facts
        staged = facts.get("staged")
        version = staged.get("version") if isinstance(staged, dict) else None
        facts["apply_capped"] = bool(version) and updates.apply_capped(
            updates.read_apply_asked(self.runtime), version, now)
        return facts

    def _install_facts(self):
        """REL-UPDATE-CHECKS: {"mode": "checkout"} in a checkout; in an
        installed copy also "version", "previous" and "pending_confirm"
        from the marker (paths.read_marker), "staged" ({"version",
        "apply_after", "staged_at"} of the newest staged version above the marker's that
        update_skip.json does not name, or None) and "last" ({"action",
        "status", "version", "from", "at"} of the last update report, or
        None). Plain reads of the home's own small files through jsonfile
        (never a .bak restore here); the core never imports the installer,
        never fetches and never switches. Values are versions, fixed words
        and times only."""
        try:
            home = paths.install_home()
        except paths.HomeRefused:
            return {"mode": "installed"}
        except Exception:  # noqa: BLE001 - an unreadable home reads as no facts
            return None
        if home is None:
            return {"mode": "checkout"}
        marker = paths.read_marker()
        ver = self._install_version(marker.get("version"))
        prev = self._install_version(marker.get("previous"))
        out = {"mode": "installed", "version": ver[1] if ver else None,
               "previous": prev[1] if prev else None,
               "pending_confirm": marker.get("pending_confirm") is True,
               "staged": None, "last": None}
        skip = jsonfile.read_json(home / paths.DATA_DIR / "update_skip.json",
                                  max_bytes=self._STAGED_MAX_BYTES, kind=dict, default={})
        skipped = paths.held_skips(skip)  # REL-CONFIRM-PATIENCE: re-offers
        try:
            names = os.listdir(home / "staged")
        except OSError:
            names = []
        found = [self._install_version(n[:-5]) for n in names if n.endswith(".json")]
        found = sorted(k for k in found if k and k[1] not in skipped
                       and (ver is None or k[0] > ver[0]))
        for _key, name in reversed(found):
            doc = jsonfile.read_json(home / "staged" / f"{name}.json",
                                     max_bytes=self._STAGED_MAX_BYTES, kind=dict)
            if isinstance(doc, dict) and doc.get("version") == name:
                out["staged"] = {"version": name,
                                 "apply_after": self._install_time(doc.get("apply_after")),
                                 "staged_at": self._install_time(doc.get("staged_at"))}
                break
        rep = jsonfile.read_json(home / "logs" / "reports" / "last-update.json",
                                 max_bytes=self._REPORT_MAX_BYTES, kind=dict)
        if isinstance(rep, dict):
            sw = rep.get("switch")
            last = dict(sw) if isinstance(sw, dict) else dict(rep, action="update")
            word = last.get("status")
            if last["action"] in self._UPDATE_ACTIONS and isinstance(word, str)                     and 0 < len(word) <= 24 and word.replace(" ", "").isalpha():
                new = self._install_version(last.get("version"))
                old = self._install_version(last.get("from"))
                out["last"] = {"action": last["action"], "status": word,
                               "version": new[1] if new else None,
                               "from": old[1] if old else None,
                               "at": self._install_time(last.get("at"))}
                # REL-DISK-PRECHECK / REL-DOWNLOAD-RESUME: only the fixed
                # stage words the Checks row and the retry hold read; never
                # the free-text reason
                if last.get("stage") in self._UPDATE_STAGES:
                    out["last"]["stage"] = last["stage"]
        return out

    def _ggg_reg_open(self):
        """True while the dev docs watch's REG_OPEN flag exists (a stat of a
        local file under this core's own runtime root: the real core's is
        the live runtime dir, a test or demo core's is its own folder, so it
        never stats the live ops/runtime path; CORE-REGOPEN-ROOT)."""
        try:
            return (self.runtime / "ggg_docs" / "REG_OPEN").is_file()
        except OSError:
            return False

    def hotkeys_runtime(self):
        """The client's hotkeys file (hotkeys.read_runtime), re-read only
        when its (mtime, size) changed; None while it is missing."""
        try:
            st = self.hotkeys_path.stat()
            key = (st.st_mtime_ns, st.st_size)
        except OSError:
            key = None
        if key != self._hotkeys_stat:
            self._hotkeys_stat = key
            self._hotkeys_runtime = (hotkeys.read_runtime(self.runtime)
                                     if key is not None else None)
        return self._hotkeys_runtime

    def hotkeys_view(self):
        """The effective keys view (hotkeys.view) from the config and the
        client's runtime file."""
        return hotkeys.view(self._config(), self.hotkeys_runtime())

    def publish_hotkeys(self):
        """Publish the keys view; True when it changed."""
        return self.state.set_hotkeys(self.hotkeys_view())

    def set_hotkey(self, name, key):
        """POST /api/hotkeys: store one shortcut ("eval" or "toggle") in
        config/local.json (eval_hotkey / overlay_toggle), canonical. The
        client re-registers on its config change hook (decision 0058); the
        core registers nothing and sends nothing anywhere. Raises
        ValueError with the refusal sentence (a game key, the other
        shortcut's key) and ConfigUnreadable (an OSError) on a broken file;
        returns the published view."""
        ok = hotkeys.check_new(name, key, self._config(), self.hotkeys_view())
        self._write_config({hotkeys.CONFIG_KEYS[name]: ok})
        view = self.hotkeys_view()
        self.state.set_hotkeys(view)
        return view

    def tick_diag(self, now=None, force=False):
        """DIAG-SELF, ZERO-CLICK: from the core's loop, at most once per
        DIAG_TICK_S, publish the checks view. No request, no game probe.
        HOTKEYS-LIVE: the keys view is published on every pass (a stat of
        the client's runtime file; read only when it changed)."""
        self.publish_hotkeys()
        mono = time.monotonic()
        if not force and mono < self._next_diag:
            return False
        self._next_diag = mono + self.DIAG_TICK_S
        now = time.time() if now is None else now
        # RUN-QUIET-FEED (F-093, F-109): no report text and no age in the
        # snapshot's copy, so an idle minute publishes nothing
        return self.state.set_diag(diag.view(self.diag_facts(now), VERSION, now=now,
                                             with_report=False))

    def close(self):
        stop = getattr(self, "_acl_stop", None)
        if stop is not None:
            stop.set()  # SEC-ACL-CHECK: a pending audit never starts
        self.stop_tailing()
        # TC-PRESS-STAGED-LIVE: no stage is published after close; the
        # worker is joined once the bridge stop ends a calc call in flight
        self.last_eval.close(timeout=0)
        self.tc_provider.close()  # AUDIT-TC-WIRE: stop the bridge if started
        self.last_eval.close()
