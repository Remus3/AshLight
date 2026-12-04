"use strict";
/* AshLight overlay shell (Electron 45.5.0).

   One frameless, transparent, always-on-top, click-through, non-focusable
   window. It reads the AshLight core's SSE feed and draws only when a
   visible value changes. ToS floor (CLAUDE.md): it never touches the game
   process, never reads game memory, never sends any key or mouse input.
   Global shortcuts: the show/hide toggle, and the item check (TC-EVAL-UI),
   which reads the clipboard once per press (eval_hotkey.js); the keys are
   picked here and registered by app/parts/20-hotkeys.js. TC-WORN-KEY: an
   optional wear key (config wear_hotkey, no default, so never a third
   default global key) is picked and bound here; it shares the item
   check's one clipboard read site and posts to /api/wear.
   OVL-MAIN-PARTS (decision 0053): later main-process features land as
   app/parts/NN-name.js files run by app/parts.js at the hooks below; this
   file keeps the two windows' creation, the IPC handlers and the one
   clipboard read.
   OVL-SHELL-GUARDS (decision 0061): app/parts/10-guards.js gives every
   renderer the sandbox and default-deny navigation / popups / webview;
   the IPC block below answers only the exact sender frame.
   OVL-APP-SCHEME (decision 0061 amendment 2026-11-21): the overlay page
   loads from the app scheme (app/pages.js, served by app/parts/12-pages.js)
   with a header CSP naming the core port, never from file://. */

const { app, BrowserWindow, clipboard, dialog, globalShortcut, ipcMain, nativeTheme, screen, session } = require("electron");
const crypto = require("crypto");
const fs = require("fs");
const http = require("http");
const path = require("path");
const L = require("./shared/layout.js");
const EvalKey = require("./eval_hotkey.js");
const Hotkey = require("./hotkey.js");
const About = require("./about.js");
const TrayMenu = require("./client/tray_menu.js");
const OverlayGate = require("./overlay_gate.js");
const Link = require("./client/link.js");
const Launcher = require("./client/launcher.js");
const Home = require("./client/home.js");
const HotReload = require("./hotreload.js");
const Parts = require("./parts.js");
const Guards = require("./guards.js");
const Pages = require("./pages.js");
const Metrics = require("./metrics.js");
const AppLog = require("./applog.js");
const Hello = require("./hello.js");
const Selftest = require("./selftest.js");

// REL-SELFTEST-CLIENT (research 0066 F11a): "--selftest" is the update
// self-test's hidden start of a NEW version (app/selftest.js): parts load,
// the egress lock is checked, no window, no lock, no core call, then exit.
const SELFTEST = Selftest.wanted(process.argv);

// RUN-OBS-LOGS-SHELL (F-090): overlay.log in the one line format, rotated
// at start over 1 MB, the build banner first (app/applog.js). Lines before
// start() opens the file go to stderr.
const log = AppLog.createLog({ electron: process.versions.electron });

// REL-CLIENT-HOME (F-049, decision 0059): every runtime path comes from the
// one client resolver (app/client/home.js, the mirror of paths.install_mode):
// the checkout's ops/runtime and config, or <home>/data in an install. A home
// in a Steam library or the game's folder is refused before anything starts,
// with its sentence in one error box (REL-HOME-REFUSAL-UI).
let HOME = null;
try {
  HOME = Home.resolve(__dirname, process.env, fs);
} catch (e) {
  process.stderr.write("AshLight: " + e.message + "\n");
  // REL-HOME-REFUSAL-UI: a refused home also shows its one sentence in an
  // error box (no window for any other error); exit code 2 either way.
  try {
    if (!SELFTEST) { Home.refusalNotice(e, (text) => dialog.showErrorBox("AshLight", text)); }
  } catch (err) { /* the stderr line stands */ }
  process.exit(2);
}
const REPO = HOME.root;
const TOKEN_FILE = HOME.tokenFile;
const DISPLAYS_FILE = HOME.displaysFile;
// RUN-OVERLAY-REMEMBER (F-188): the player's show / hide choice, beside displays.json.
const CHOICE_FILE = path.join(path.dirname(DISPLAYS_FILE), OverlayGate.CHOICE_FILE);
const PORTS_PY = HOME.portsPy;
const LOCAL_CONFIG = HOME.localConfig;
// PUB-GUIDE-DOWNLOAD-PLACE (F-126): the About text's download line, from
// config/public_repo.json read once at start (missing file = no line).
const DOWNLOAD_LINE = About.downloadLine(readJson(path.join(REPO, "config", "public_repo.json")));
// OVL-SHELL-GUARDS, OVL-APP-SCHEME: the one page al:config answers, on the
// app scheme (app/guards.js compares origin and path exactly).
const OVERLAY_URL = Pages.urlFor("overlay/index.html");
const RESTART_MIN_MS = 2000;
const restartGate = Guards.throttle(RESTART_MIN_MS);
// AUDIT-ELECTRON S6: the overlay is never packaged, so !app.isPackaged
// would leave devTools always on; they open only with an explicit AL_DEV=1.
const DEV_TOOLS = process.env.AL_DEV === "1";
const DEFAULT_TOGGLE = "Alt+Shift+A";
const DEFAULT_EVAL_KEY = "Alt+Shift+E";
const DISCLAIMER = "This product isn't affiliated with or endorsed by Grinding Gear Games in any way.";

let win = null;
let client = null; // DESKTOP-CLIENT companion window + tray (client mode only)
let gate = null; // overlay visibility (app/overlay_gate.js)
let userOn = true; // RUN-OVERLAY-REMEMBER: the player's choice, read in start(), kept on toggle
// While no overlay window exists yet, the parts (hotkeys.json user_on) and
// the companion read the remembered choice, not a "shown" default.
const choiceGate = { userWants: () => userOn };
let stopHotReload = null; // HOT-RELOAD: stops the overlay page file watch
let dataCredit = ""; // TC-SNAP-UI: game-data credit, "" without snapshot data
let versionText = ""; // RUN-BUILD-STAMP-UI: the version line, "" until the core answers
let metrics = null; // RUN-BUDGET-LOG-CLIENT: the once-a-minute own-process sampler
let onWear = null; // TC-WORN-KEY: the wear key's press handler (built in start())
let wearRaw; // TC-WORN-KEY: the config value last bound (undefined before the first bind)
let wearBound = null; // TC-WORN-KEY: the wear accelerator really bound, null when none
let getVersion = null; // GET /api/version behind the hello check (built in start())
let overlayStarted = false; // the overlay window was built at least once
let overlayGotEmpty = false; // al:config last answered the overlay without a token

function openLog() {
  // REL-CLIENT-LOG-INSTALLED: the sidecar Logs folder when AL_SIDECAR_ROOT is
  // set (run.ps1, or the checkout client's own sidecar read), else <home>/logs
  // in an install (a Start Menu start sets no sidecar), via the one resolver.
  const dir = Home.logDir(HOME, process.env);
  if (dir) { log.open(dir); }
}

function readJson(file) {
  try { return JSON.parse(fs.readFileSync(file, "utf8")); } catch (e) { return {}; }
}

function readPortsPy() {
  try { return fs.readFileSync(PORTS_PY, "utf8"); } catch (e) { return ""; }
}

/* The core port has ONE source: server/al/ports.py (resolve: env AL_PORT,
   then config "port", then AL_PORT). P8-3 (RUN-START-REASON-CLIENT): only
   a whole number inside the block 8960-8979 is taken; any other value
   (out of the block, 0, a fraction, true, junk text) is refused with a
   warning and the next source is read, as the core's own rule does, so
   the client never talks to a port the core would not bind. 0 when none
   is usable (no dashboard URL is built for it). Pure: the call passes the
   env value, the config and the ports.py text. */
function corePort(envPort, cfg, portsText, warn) {
  const LO = 8960;
  const HI = 8979;
  const say = typeof warn === "function" ? warn : () => {};
  function inBlock(v) {
    let n = NaN;
    if (typeof v === "number") { n = Number.isInteger(v) ? v : NaN; }
    if (typeof v === "string" && /^\s*\d{1,5}\s*$/.test(v)) { n = Number(v.trim()); }
    return (n >= LO && n <= HI) ? n : 0;
  }
  const sources = [["env AL_PORT", envPort], ['config "port"', cfg ? cfg.port : undefined]];
  for (const [name, value] of sources) {
    if (value === undefined || value === null || value === "") { continue; }
    const p = inBlock(value);
    if (p) { return p; }
    say(name + " " + JSON.stringify(value) + " is not a port in the block " + LO + "-" + HI +
        "; ignored");
  }
  const m = /^AL_PORT\s*=\s*(\d+)/m.exec(typeof portsText === "string" ? portsText : "");
  return m ? inBlock(Number(m[1])) : 0;
}

function readToken() {
  try { return fs.readFileSync(TOKEN_FILE, "ascii").trim(); } catch (e) { return ""; }
}

const config = readJson(LOCAL_CONFIG);
// P8-3: a refused port value is logged once the log file is open (start()).
const portNotes = [];
const port = corePort(process.env.AL_PORT, config, readPortsPy(), (m) => portNotes.push(m));

/* SEC-HELLO-CLIENT (F-137, decision 0054): the token leaves this process
   only after the listener on the port proved, by the hello handshake
   (app/hello.js), that it holds the token and bound that port. Every
   consumer takes verifiedToken ("" until then), so the item text of a
   press, the dashboard URL and the overlay page's token never reach a
   foreign listener. Verified once per token value, again after any request
   error. readToken itself feeds only the verifier and the token-change
   watch below. */
const hello = Hello.makeVerifier(http, crypto, port, readToken, { onVerified: onCoreVerified });
const verifiedToken = hello.verifiedToken;
const TOKEN_VERIFY_MS = 30000; // a new token's core gets this long to prove itself
const TOKEN_VERIFY_STEP_MS = 1000;
// AREA-AUDIT P5-3: a bare key (or a game key like Ctrl+C) from the env or a
// hand-edited / imported config is refused before globalShortcut.register,
// which would otherwise take that key from the game system-wide.
const toggleKey = Hotkey.pick([process.env.AL_OVERLAY_TOGGLE, config.overlay_toggle],
  DEFAULT_TOGGLE, log);
const evalKey = Hotkey.pick([process.env.AL_EVAL_HOTKEY, config.eval_hotkey],
  DEFAULT_EVAL_KEY, log);

/* TC-WORN-KEY: (re)bind the optional wear key from config wear_hotkey,
   through the same Hotkey.pick rule with NO default: unset or refused
   binds nothing. Runs after the parts bound the two default keys, so it
   never takes theirs; a config save that leaves the value alone changes
   nothing. */
function bindWearKey() {
  const raw = readJson(LOCAL_CONFIG).wear_hotkey;
  const seen = JSON.stringify(raw === undefined ? null : raw);
  if (seen === wearRaw) { return; }
  wearRaw = seen;
  if (wearBound) {
    try { globalShortcut.unregister(wearBound); } catch (e) { /* already gone */ }
    wearBound = null;
  }
  const want = Hotkey.pick([raw], null, log);
  const cfg = readJson(LOCAL_CONFIG);
  const taken = [Hotkey.pick([process.env.AL_OVERLAY_TOGGLE, cfg.overlay_toggle], DEFAULT_TOGGLE),
    Hotkey.pick([process.env.AL_EVAL_HOTKEY, cfg.eval_hotkey], DEFAULT_EVAL_KEY)];
  wearBound = EvalKey.registerWearKey(globalShortcut, want, onWear, taken, log);
}

// DESKTOP-CLIENT (decision 0041): "--client" (the Start Menu shortcut,
// scripts\run.ps1) runs the companion window, tray and overlay. Started
// from a shortcut there is no AL_SIDECAR_ROOT from run.ps1, so the one
// resolver (server.al.paths) gives it: the profile, and with it the
// single-instance lock, is then the same one a run.ps1 start holds.
const CLIENT_MODE = Link.wantsClient(process.argv);
// An install needs no read: its home is the sidecar (setting AL_SIDECAR_ROOT
// there would give the children the checkout's sidecar layout).
if (CLIENT_MODE && !process.env.AL_SIDECAR_ROOT && HOME.mode === "checkout") {
  const side = Launcher.resolveSidecar(HOME);
  if (side) { process.env.AL_SIDECAR_ROOT = side; }
}

// OVL-MAIN-PARTS (decision 0053): the parts of app/parts/ in file-name
// order and the one ctx every hook gets. actions.onEval is set in start(),
// next to the one clipboard read.
const partFailures = []; // REL-SELFTEST-CLIENT: parts that did not load or threw
const PARTS = Parts.load(path.join(__dirname, "parts"), fs.readdirSync, require, log,
  partFailures);
const ctx = {
  app: app, log: log, repo: REPO, runtimeDir: path.dirname(TOKEN_FILE), port: port,
  readToken: verifiedToken, readConfig: () => readJson(LOCAL_CONFIG), env: process.env,
  clientMode: CLIENT_MODE, devTools: DEV_TOOLS, selftest: SELFTEST,
  defaults: { toggle: DEFAULT_TOGGLE, eval: DEFAULT_EVAL_KEY },
  keys: { toggle: toggleKey, eval: evalKey },
  getOverlay: () => win, getClient: () => client, getGate: () => gate || choiceGate,
  overlayBounds: () => layoutBounds(currentLayout()),
  actions: { toggle: toggle, restartOverlay: restartOverlay, openClient: openClient, onEval: null }
};
function runParts(hook, ...args) { return Parts.run(PARTS, hook, ctx, ...args); }

// Sidecar rule: Electron's profile (cache, crash dumps) never lands in the
// user's roaming profile - it goes to the AL sidecar (set by run.ps1 from
// server.al.paths) or, without it, to <home>/cache in an install, else to
// the repo's gitignored ops/runtime (Home.profileDir).
// A self-test uses the scratch profile the installer names, never the
// running client's profile.
const profileDir = (SELFTEST && process.env.AL_SELFTEST_PROFILE)
  ? process.env.AL_SELFTEST_PROFILE
  : process.env.AL_SIDECAR_ROOT
  ? path.join(process.env.AL_SIDECAR_ROOT, "Cache", "overlay-profile")
  : Home.profileDir(HOME, process.env);
app.setPath("userData", profileDir);
app.setPath("sessionData", profileDir);
app.commandLine.appendSwitch("disable-gpu-shader-disk-cache");

// Never contend for the game's GPU queue (decision 0002).
app.disableHardwareAcceleration();
// OVL-BUDGET (2026-11-16): with acceleration off Chromium still starts a
// sandboxed GPU process for software compositing; on the operator's machine a
// WMI-detached start (scripts\al_detach.ps1) failed to launch it
// (error_code=18, then "GPU process isn't usable", exit). Running the
// software compositor in the browser process removes that process: the
// overlay starts, and it is one Electron process fewer (RAM budget).
app.commandLine.appendSwitch("in-process-gpu");
// UX-OVL-RAM (2026-11-17): the network service (the overlay's only network
// use is the SSE feed from 127.0.0.1) runs in the browser process instead of
// its own utility process. Measured: 3 processes -> 2, summed working set
// 245-252 MB -> about 180 MB (decision 0002). The renderer sandbox is
// unchanged. Chromium's feature name carries the "2".
app.commandLine.appendSwitch("enable-features", "NetworkServiceInProcess2");

// Operator order 2026-11-17 (decision 0041): the overlay exists only while
// the AshLight client runs. It is a window of the client's own process, so
// quitting or a crash of the client takes it down too; a start without
// --client exits at once. Only the opt-in overlay smoke (AL_OVERLAY_SMOKE_S,
// a bounded test run) may start the overlay alone, to measure its budget.
const SMOKE_S = Number(process.env.AL_OVERLAY_SMOKE_S || 0);
const OVERLAY_ALONE_TEST = !CLIENT_MODE && SMOKE_S > 0;

for (const f of runParts("early")) { partFailures.push(f); }

if (SELFTEST) {
  // No single-instance lock (the running client holds it), no window.
  Selftest.start({ app: app, session: session, BrowserWindow: BrowserWindow, Parts: Parts,
    parts: PARTS, ctx: ctx, failures: partFailures, out: process.stdout });
} else if (!CLIENT_MODE && !OVERLAY_ALONE_TEST) {
  process.stderr.write("AshLight: the overlay starts only with the client (--client)\n");
  app.quit();
} else if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  // One process: a second start never makes a second overlay. A second
  // start with --client (the shortcut) opens the companion window here.
  app.on("second-instance", (e, argv) => {
    if (Link.wantsClient(argv)) { openClient(); }
  });
  // TD-04 (PLAY-TD-04A): AshLight's own windows open dark before the first
  // window exists; the dashboard in the client follows through the kit's
  // prefers-color-scheme block. The overlay is already dark and transparent.
  nativeTheme.themeSource = "dark";
  app.whenReady().then(start);
}

/* OVL-POS: the layout is config/local.json "overlay" (edited from the
   dashboard); the math is app/shared/layout.js. */
function currentLayout() {
  return L.normalizeLayout(readJson(LOCAL_CONFIG).overlay);
}

function layoutBounds(layout) {
  return L.computeBounds(layout, screen.getAllDisplays(), screen.getPrimaryDisplay().id);
}

let appliedLayout = "";
let opacityChain = Promise.resolve(null);

/* UX-REAL-OVERLAY: the layout's opacity value is applied as page CSS built
   by L.opacityCss, never BrowserWindow.setOpacity. On the real desktop (software compositing, transparent window) the
   window-level alpha left the whole overlay invisible: nothing reached the
   screen. Page opacity multiplies text and plate together, the same maths
   as design 0001 section 5.2. Chained so a quick second change never
   leaves an old rule behind. */
function applyOpacity(value) {
  const css = L.opacityCss(value);
  const wc = win.webContents;
  opacityChain = opacityChain
    .then((old) => (old ? wc.removeInsertedCSS(old).catch(() => null) : null))
    .then(() => wc.insertCSS(css, { cssOrigin: "author" }))
    .catch((e) => { log("opacity not applied: " + e.message); return null; });
}

function applyLayout(force) {
  if (!win) { return; }
  const layout = currentLayout();
  const b = layoutBounds(layout);
  const key = JSON.stringify([layout, b]);
  if (!force && key === appliedLayout) { return; }
  appliedLayout = key;
  const rect = { x: b.x, y: b.y, width: b.width, height: b.height };
  // Twice on purpose: moving a window onto a monitor with another DPI
  // re-scales it on arrival, so the second call lands the exact size.
  win.setBounds(rect);
  win.setBounds(rect);
  applyOpacity(layout.opacity);
  win.webContents.setZoomFactor(b.zoom); // the user scale times UX-DPI autoScale
  log("layout " + layout.corner + " display " + layout.display + " scale " + layout.scale +
      " zoom " + b.zoom +
      " at " + b.x + "," + b.y + " " + b.width + "x" + b.height + " sf " + b.scaleFactor);
}

/* The monitor list for the dashboard's layout editor (read by the core). */
function writeDisplays() {
  const doc = { updated: new Date().toISOString(),
                displays: L.describeDisplays(screen.getAllDisplays(), screen.getPrimaryDisplay().id) };
  try {
    fs.mkdirSync(path.dirname(DISPLAYS_FILE), { recursive: true });
    fs.writeFileSync(DISPLAYS_FILE + ".tmp", JSON.stringify(doc, null, 1) + "\n", "ascii");
    fs.renameSync(DISPLAYS_FILE + ".tmp", DISPLAYS_FILE);
  } catch (e) {
    log("displays.json not written: " + e.message);
  }
}

function onDisplaysChanged() {
  writeDisplays();
  applyLayout(true);
}

/* RUN-OVERLAY-REMEMBER: the gate reports each toggle once; a changed
   choice is written tmp-then-rename (OverlayGate.writeChoice). The same
   value again (restartOverlay re-applying the choice to a new window) is
   not written. A failed write is logged; the choice still holds for this
   run. */
function keepChoice(on) {
  const v = on === true;
  if (v === userOn) { return; }
  userOn = v;
  try {
    fs.mkdirSync(path.dirname(CHOICE_FILE), { recursive: true });
    OverlayGate.writeChoice(CHOICE_FILE, userOn, fs);
  } catch (e) {
    log("overlay-choice.json not written: " + e.message);
  }
}

/* seedUserOn: the first window starts from the remembered choice
   (start()); a rebuild starts shown and restartOverlay re-applies the
   choice (an unchanged value is not written again). */
function createWindow(seedUserOn) {
  const b = layoutBounds(currentLayout());
  win = new BrowserWindow({
    x: b.x, y: b.y, width: b.width, height: b.height,
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    hasShadow: false,
    alwaysOnTop: true,
    focusable: false,
    skipTaskbar: true,
    resizable: false,
    movable: false,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    show: false,
    title: "AshLight overlay",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      spellcheck: false,
      devTools: DEV_TOOLS
    }
  });
  win.setAlwaysOnTop(true, "screen-saver");
  win.setIgnoreMouseEvents(true);
  win.setMenu(null);
  win.webContents.on("will-navigate", (e) => e.preventDefault());
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("console-message", (e) => {
    log("renderer: " + (e.message || ""));
  });
  win.webContents.on("did-finish-load", () => applyLayout(true));
  const g = OverlayGate.createOverlayGate({
    isVisible: () => !!(win && win.isVisible()),
    showInactive: () => { if (win) { win.showInactive(); } },
    hide: () => { if (win) { win.hide(); } }
  }, log, { userOn: seedUserOn !== false, onUserChange: keepChoice });
  gate = g;
  // AUDIT-61-OVL-RESTART-RACE (P3-3): the grace timer acts only on this
  // window's own gate, never on the gate of a window built after a restart.
  win.once("ready-to-show", () => {
    if (gate !== g) { return; }
    g.ready();
    noteOverlayState();
    OverlayGate.armGrace(() => gate, g, noteOverlayState);
  });
  win.loadURL(OVERLAY_URL);
  runParts("overlayWindow", win);
}

/* RUN-BUILD-STAMP-UI (F-027): the tray tooltip carries the version line
   once the core has said it (TrayMenu.tooltipFor; the plain words before). */
function setTrayTooltip() {
  const t = client ? client.tray() : null;
  if (t) { t.setToolTip(TrayMenu.tooltipFor(versionText)); }
}

/* TC-SNAP-UI: the game-data credit in the About panel and (through
   al:config) the page's About. RUN-BUILD-STAMP-UI: the version line from
   the same /api/version document joins the About text and the tray
   tooltip; a doc that could not be read keeps the last version line. */
function setAbout(doc) {
  dataCredit = About.creditOf(doc);
  versionText = About.versionLine(doc) || versionText;
  app.setAboutPanelOptions({ applicationName: "AshLight overlay",
                             credits: About.aboutText(DISCLAIMER, dataCredit, versionText,
                                                      DOWNLOAD_LINE) });
  setTrayTooltip();
}

/* On a core restart: re-read the credit and the version (a new core may
   be a new build), then reload the page (the token changed, so the page
   reloads anyway; one reload, not two). */
function refreshAboutAndReload() {
  if (!getVersion) { return; }
  getVersion().then((doc) => setAbout(doc), (e) => {
    log("about: version not read: " + e.message);
  }).then(() => {
    if (win) { win.webContents.reload(); }
    if (client) { client.reload(); }
  });
}

/* SEC-HELLO-CLIENT: a hello check passed. A newly verified token value
   (a core restart) re-reads the About and reloads the overlay page and
   the companion; the same value proved again (after a request error)
   reloads only an overlay page that was handed no token. Before the
   overlay window first exists, start() builds it with the token already
   released. */
function onCoreVerified(changed) {
  if (!overlayStarted) { return; }
  if (changed) {
    refreshAboutAndReload();
  } else if (overlayGotEmpty && win) {
    win.webContents.reload();
  }
}

/* RUN-EXPLAIN-OVERLAY-STATE (F-129): the overlay's state (the gate's
   state(), AshLight's own flags) goes into overlay-state.json at once when
   it changed (app/metrics.js noteState); "starting" while no window. */
function overlayState() {
  return gate ? gate.state() : "starting";
}

function noteOverlayState() {
  if (metrics) { metrics.noteState(); }
}

function toggle() {
  if (!win || !gate) { return; }
  gate.toggleUser();
  noteOverlayState();
  if (client) { client.refresh(); }
  runParts("toggled");
}

/* DESKTOP-CLIENT: "Restart overlay" (tray, or the dashboard's button in
   the client): close the overlay window cleanly and build it again. The
   player's show / hide choice carries over; the gate re-seeds from the
   new page's first report. */
function restartOverlay() {
  // AUDIT-61-OVL-RESTART-RACE (P3-2): no rebuild before start() built the
  // first window (it waits up to About.START_WAIT_MS for /api/version);
  // a window built here would be orphaned by that first one.
  if (!overlayStarted) { log("overlay restart skipped: the overlay is still starting"); return; }
  // OVL-SHELL-GUARDS: at most one rebuild per 2 s, whoever asks (the
  // dashboard's al:restart-overlay, the tray, a part).
  if (!restartGate()) { log("overlay restart skipped: asked again within 2 s"); return; }
  const wantsIt = !gate || gate.userWants();
  if (win) {
    const old = win;
    win = null;
    gate = null;
    old.destroy();
  }
  createWindow();
  if (!wantsIt) { gate.toggleUser(); }
  noteOverlayState();
  log("overlay restarted");
  if (client) { client.refresh(); }
}

/* TC-CALC-OPTIN-BUTTON (decision 0018 opt-in, decision 0041 amendment
   2026-11-20): one calc setup at a time. A click while one runs gets the
   same outcome; the promise settles to {ok} when the script exits (ok only
   on exit code 0). The launcher holds the one spawn (no child_process
   here). */
let calcRun = null;
function setupCalc() {
  if (calcRun) { return calcRun; }
  let settle = null;
  const run = new Promise((resolve) => { settle = resolve; });
  calcRun = run;
  log("calc setup started from the client");
  Launcher.setupCalc(REPO, undefined, (code) => {
    if (calcRun === run) { calcRun = null; }
    log("calc setup ended; exit code " + code);
    settle({ ok: code === 0 });
  });
  return run;
}

/* The ONE overlay gate hook (decision 0029 amendment 2026-11-17): false
   hides the overlay while the core reports the 0029 idle "game may be
   closed" state, true shows it again on the next fresh log line. Fed by
   the overlay page (al:gate) from the snapshot's game_idle. */
function setOverlayGate(visible) {
  if (gate) { gate.setGate(visible === true); }
  noteOverlayState();
  runParts("gate", visible === true);
}

/* DESKTOP-CLIENT: the companion window (app/client/window.js), built on
   first use only, so an overlay-only start never loads a second renderer. */
function openClient() {
  if (!app.isReady()) { return; }
  if (!client) {
    const electron = require("electron");
    client = require("./client/window.js").createClient({
      electron: electron, http: http, repo: REPO, port: port, readToken: verifiedToken,
      runtimeDir: path.dirname(TOKEN_FILE), log: log, devTools: DEV_TOOLS, copyKind: HOME.mode,
      toggleOverlay: toggle, overlayVisible: () => (gate ? gate.userWants() : userOn),
      restartOverlay: restartOverlay, overlayBounds: ctx.overlayBounds,
      onWindow: (w, s) => runParts("clientWindow", w, s)
    });
  }
  client.open();
  setTrayTooltip();
}

function start() {
  openLog();
  for (const note of portNotes) { log.warn(note); }
  app.setAboutPanelOptions({ applicationName: "AshLight overlay", credits: DISCLAIMER });
  // No permission is ever granted to the page (camera, clipboard, ...).
  session.defaultSession.setPermissionRequestHandler((wc, perm, cb) => cb(false));
  // AUDIT-ELECTRON S7: permission checks (navigator.permissions, ...) too.
  session.defaultSession.setPermissionCheckHandler(() => false);

  // OVL-SHELL-GUARDS: the token goes only to the overlay window's main
  // frame (e.senderFrame === win.webContents.mainFrame) on exactly the
  // overlay page on the app scheme, never to a file URL or another page.
  // SEC-HELLO-CLIENT: only a verified token; with none the page waits and
  // a hello check starts, whose pass reloads the page (onCoreVerified).
  ipcMain.on("al:config", (e) => {
    const ok = Guards.frameIsOverlayPage(e.senderFrame, win, OVERLAY_URL);
    const token = ok ? verifiedToken() : "";
    if (ok) {
      overlayGotEmpty = !token;
      if (!token) { hello.check(); }
    }
    e.returnValue = ok ? { token: token, port: port, credit: dataCredit } : {};
  });
  ipcMain.on("al:gate", (e, visible) => {
    // AUDIT-IPC-GATE-FRAME: the overlay main frame on the overlay page only,
    // the same check as al:config (a subframe of the overlay is ignored)
    if (!Guards.frameIsOverlayPage(e.senderFrame, win, OVERLAY_URL)) { return; }
    setOverlayGate(visible === true);
  });
  // DESKTOP-CLIENT: the dashboard's "Restart overlay", from the companion
  // window's main frame on the local core only (app/client/preload.js).
  ipcMain.on("al:restart-overlay", (e) => {
    if (client && client.isCompanion(e)) { restartOverlay(); }
  });
  // TC-CALC-OPTIN-BUTTON (decision 0041 amendment 2026-11-20): the Checks
  // "Set up the calc" button, from the companion's main frame only; the
  // launcher runs the fixed scripts\calc_setup.ps1. Data is ignored.
  ipcMain.handle("al:setup-calc", (e) => {
    if (!client || !client.isCompanion(e)) { return null; }
    return setupCalc();
  });

  writeDisplays();
  // RUN-OVERLAY-REMEMBER: the choice kept by the last run, before the
  // companion, the parts and the overlay window read it.
  userOn = OverlayGate.readChoice(CHOICE_FILE, fs);
  if (!userOn) { log("overlay starts hidden (the player's choice)"); }
  // DESKTOP-CLIENT: the companion window first, so the shortcut shows
  // something at once (it starts the core itself when needed).
  if (CLIENT_MODE) { openClient(); }
  // TC-SNAP-UI: the credit is read before the page loads (at most
  // About.START_WAIT_MS), so the window never reloads just to show it.
  // SEC-HELLO-CLIENT: the version request runs only after the hello check.
  getVersion = Hello.guard(hello, About.makeGetVersion(http, port, verifiedToken));
  About.firstDoc(getVersion, About.START_WAIT_MS).then((doc) => {
    setAbout(doc);
    // AUDIT-61-OVL-RESTART-RACE (P3-2): never a second window over one
    if (!win) { createWindow(userOn); }
    overlayStarted = true;
  });
  screen.on("display-added", onDisplaysChanged);
  screen.on("display-removed", onDisplaysChanged);
  screen.on("display-metrics-changed", onDisplaysChanged);
  // The dashboard saves the layout into config/local.json; follow it.
  fs.watchFile(LOCAL_CONFIG, { interval: 1000, persistent: false }, () => {
    applyLayout(false);
    runParts("configChanged");
    bindWearKey();
  });

  // The core writes a fresh token on every start: when it changes, prove
  // the new core (SEC-HELLO-CLIENT); its pass reloads (onCoreVerified).
  // Reading the file here sends nothing.
  let lastToken = readToken();
  fs.watchFile(TOKEN_FILE, { interval: 5000, persistent: false }, () => {
    const t = readToken();
    if (t !== lastToken) {
      lastToken = t;
      Link.waitFor(hello.check, TOKEN_VERIFY_MS, TOKEN_VERIFY_STEP_MS).then((ok) => {
        if (!ok) { log.warn("the core did not prove the new token; nothing sent"); }
      });
    }
  });

  // HOT-RELOAD (decision 0042): in a source checkout, an edit of the
  // overlay page's own files reloads the page (stat poll here, none in it).
  if (HotReload.devEnabled(REPO, process.env, () => readJson(LOCAL_CONFIG), fs.existsSync)) {
    const files = HotReload.pageFiles([path.join(__dirname, "overlay"),
                                       path.join(__dirname, "shared")], fs.readdirSync);
    stopHotReload = HotReload.watch(files, () => {
      log("hot reload: overlay page files changed; reloading the page");
      if (win) { win.webContents.reload(); }
    });
  }

  // TC-EVAL-UI: one clipboard read per press, posted to the core.
  // TC-WORN-KEY: the wear key shares this one read site (still one read
  // per manual press of either key), posting to /api/wear instead.
  const pressDeps = { // the item keys' one clipboard read site
    readText: () => clipboard.readText(),
    post: Hello.guard(hello, EvalKey.makePost(http, port, verifiedToken)),
    log: log
  };
  const onEval = EvalKey.createEvalHotkey(pressDeps, EvalKey.POST_EVAL);
  onWear = EvalKey.createEvalHotkey(pressDeps, EvalKey.POST_WEAR);
  ctx.actions.onEval = onEval;
  // The parts' ready hook (the two shortcuts, app/parts/20-hotkeys.js) runs
  // before the start line: server/al/diag.py reads a shortcut failure only
  // in the lines before it. The optional wear key binds after them.
  runParts("ready");
  bindWearKey();
  // RUN-BUDGET-LOG-CLIENT (F-032): once a minute, Electron's own process
  // tree (app.getAppMetrics, never the game) into ops/runtime/overlay-state.json.
  metrics = Metrics.startSampler({ getMetrics: () => app.getAppMetrics(), dir: path.dirname(TOKEN_FILE),
    overlay: () => win, companion: () => (client ? client.window() : null),
    overlayState: overlayState, log: log });
  log("overlay started; port " + port + "; toggle " + toggleKey + "; item check " + evalKey +
    "; worn item " + (wearBound || "unset"));

  if (SMOKE_S > 0) { setTimeout(() => app.quit(), SMOKE_S * 1000); }
}

app.on("will-quit", () => {
  runParts("quit");
  if (metrics) { metrics.stop(); }
  globalShortcut.unregisterAll();
  if (client) { client.dispose(); }
  fs.unwatchFile(TOKEN_FILE);
  fs.unwatchFile(LOCAL_CONFIG);
  if (stopHotReload) { stopHotReload(); }
  log.close();
});

// With the tray up (client mode) closing windows does not quit; the tray's
// Close / Stop items do.
app.on("window-all-closed", () => {
  if (client && client.hasTray()) { return; }
  app.quit();
});
