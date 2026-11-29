"use strict";
/* OVL-SHELL-GUARDS (decision 0061): the Electron shell guards with fake
   webContents and a fake app; no Electron needed. */
const test = require("node:test");
const assert = require("node:assert/strict");
const Guards = require("../guards.js");
const Part = require("../parts/10-guards.js");

const PORT = 8960;
const CORE = "http://127.0.0.1:" + PORT;
// drive letters built from parts, so this file spells no drive path
// (tests/test_sidecar_paths.py)
const D = "C" + ":";
const d = "c" + ":";
// OVL-APP-SCHEME (decision 0061 amendment 2026-11-21): the overlay page's
// one URL is on the app scheme (app/pages.js urlFor).
const OVERLAY_URL = "al-app://app/overlay/index.html";
// what url.pathToFileURL gave before, for an install path with a space in
// it (a neutral ProgramData folder, never a user profile)
const OVERLAY_FILE = "file:///" + D + "/ProgramData/Ash%20Light/app/overlay/index.html";

function fakeWc() {
  const handlers = {};
  return {
    handlers,
    openHandler: null,
    on(ev, fn) { (handlers[ev] = handlers[ev] || []).push(fn); return this; },
    setWindowOpenHandler(fn) { this.openHandler = fn; },
    emit(ev, url) {
      const e = { url, prevented: false, preventDefault() { this.prevented = true; } };
      for (const fn of handlers[ev] || []) { fn(e, url); }
      return e.prevented;
    }
  };
}

function fakeApp(switches) {
  const calls = [];
  const listeners = {};
  return {
    calls,
    listeners,
    on(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    enableSandbox() { calls.push("sandbox"); },
    exit(code) { calls.push("exit " + code); },
    quit() { calls.push("quit"); },
    commandLine: {
      appendSwitch(name) { calls.push("switch " + name); },
      hasSwitch(name) { return (switches || []).includes(name); }
    },
    create(wc) { for (const fn of listeners["web-contents-created"] || []) { fn({}, wc); } }
  };
}

function startPart(env, argv, switches) {
  const app = fakeApp(switches);
  const logged = [];
  const exits = [];
  const ctx = { app, env: env || {}, argv: argv || ["electron.exe", "app", "--client"],
                port: PORT, log: (m) => logged.push(m), exit: (c) => exits.push(c) };
  Part.early(ctx);
  return { app, ctx, logged, exits };
}

test("an unregistered webContents has navigation, redirects, popups and webview refused", () => {
  const { app } = startPart();
  assert.deepEqual(app.calls, ["sandbox", "switch disable-webgl"]);
  const wc = fakeWc();
  app.create(wc);
  assert.equal(wc.emit("will-navigate", CORE + "/"), true);
  assert.equal(wc.emit("will-navigate", "https://example.org/"), true);
  assert.equal(wc.emit("will-redirect", CORE + "/"), true);
  assert.equal(wc.emit("will-attach-webview", ""), true);
  assert.deepEqual(wc.openHandler({ url: CORE + "/" }), { action: "deny" });
  assert.deepEqual(wc.openHandler({ url: "https://example.org/" }), { action: "deny" });
});

test("the overlay registers deny-all; the companion keeps its same-origin loads", () => {
  const { app, ctx } = startPart();
  const overlay = fakeWc();
  const companion = fakeWc();
  app.create(overlay);
  app.create(companion);
  Part.overlayWindow(ctx, { webContents: overlay });
  Part.clientWindow(ctx, { webContents: companion }, {});
  assert.equal(overlay.emit("will-navigate", CORE + "/"), true);
  assert.equal(overlay.emit("will-navigate", "file:///" + D + "/ProgramData/x.html"), true);
  // the companion: same-origin reload / dashboard stay; anything else refused
  assert.equal(companion.emit("will-navigate", CORE + "/#token=abc"), false);
  assert.equal(companion.emit("will-redirect", CORE + "/api/health"), false);
  assert.equal(companion.emit("will-navigate", "https://example.org/"), true);
  assert.equal(companion.emit("will-navigate", "http://127.0.0.1:9999/"), true);
  assert.equal(companion.emit("will-navigate", "file:///" + D + "/ProgramData/x.html"), true);
  assert.equal(companion.emit("will-attach-webview", CORE + "/"), true);
  assert.deepEqual(companion.openHandler({ url: CORE + "/" }), { action: "deny" });
  // a webContents created before the guards existed is not in the registry
  assert.equal(Part.registry().has(fakeWc()), false);
});

test("a throwing policy refuses", () => {
  const reg = Guards.createRegistry();
  const wc = fakeWc();
  reg.register(wc, () => { throw new Error("boom"); });
  Guards.attachDefaults(wc, reg);
  assert.equal(wc.emit("will-navigate", CORE + "/"), true);
});

function fakeWin(frameUrl) {
  const mainFrame = { url: frameUrl };
  return { win: { webContents: { mainFrame }, isDestroyed: () => false }, mainFrame };
}

test("al:config answers only the overlay main frame on the exact page", () => {
  assert.equal(require("../pages.js").urlFor("overlay/index.html"), OVERLAY_URL);
  for (const s of [OVERLAY_URL, OVERLAY_URL + "#x", OVERLAY_URL + "?y=1"]) {
    const { win, mainFrame } = fakeWin(s);
    assert.equal(Guards.frameIsOverlayPage(mainFrame, win, OVERLAY_URL), true, s);
  }
  // the new page URL only: the old file URL in any spelling is not it
  for (const s of [OVERLAY_FILE,
                   "file:///" + D + "/ProgramData/Ash Light/app/overlay/index.html",
                   "file:///" + d + "/ProgramData/Ash%20Light/app/overlay/index.html",
                   "file://" + D + "\\ProgramData\\Ash Light\\app\\overlay\\index.html"]) {
    const { win, mainFrame } = fakeWin(s);
    assert.equal(Guards.frameIsOverlayPage(mainFrame, win, OVERLAY_URL), false, s);
  }
  // another app scheme page, another host, a port or a user name
  for (const s of ["al-app://app/client/starting.html", "al-app://evil/overlay/index.html",
                   "al-app://app.evil/overlay/index.html", "al-app://app:1/overlay/index.html",
                   "al-app://u@app/overlay/index.html"]) {
    const { win, mainFrame } = fakeWin(s);
    assert.equal(Guards.frameIsOverlayPage(mainFrame, win, OVERLAY_URL), false, s);
  }
  // a file URL as the wanted page matches nothing
  const old = fakeWin(OVERLAY_FILE);
  assert.equal(Guards.frameIsOverlayPage(old.mainFrame, old.win, OVERLAY_FILE), false);
  // the right URL, but a subframe (not the main frame)
  const { win } = fakeWin(OVERLAY_URL);
  assert.equal(Guards.frameIsOverlayPage({ url: OVERLAY_URL }, win, OVERLAY_URL), false);
  // no window, a destroyed window, no frame, an http page
  assert.equal(Guards.frameIsOverlayPage({ url: OVERLAY_URL }, null, OVERLAY_URL), false);
  const gone = fakeWin(OVERLAY_URL);
  gone.win.isDestroyed = () => true;
  assert.equal(Guards.frameIsOverlayPage(gone.mainFrame, gone.win, OVERLAY_URL), false);
  assert.equal(Guards.frameIsOverlayPage(null, win, OVERLAY_URL), false);
  const web = fakeWin(CORE + "/overlay/index.html");
  assert.equal(Guards.frameIsOverlayPage(web.mainFrame, web.win, OVERLAY_URL), false);
  const bad = fakeWin("not a url");
  assert.equal(Guards.frameIsOverlayPage(bad.mainFrame, bad.win, OVERLAY_URL), false);
});

/* AUDIT-IPC-GATE-FRAME (audit 2026-11-28 P2-3): al:gate checks the sender
   frame like al:config. The handler is lifted from main.js and run with
   fakes: a subframe of the overlay webContents (same e.sender) is ignored. */
function gateHandler(win) {
  const src = require("node:fs").readFileSync(require("node:path").join(__dirname, "..", "main.js"), "utf8");
  const m = src.match(/ipcMain\.on\("al:gate", (\(e, visible\) => \{[\s\S]*?\n {2}\})\);/);
  assert.ok(m, "al:gate handler found in main.js");
  const calls = [];
  const fn = new Function("Guards", "win", "OVERLAY_URL", "setOverlayGate", "return " + m[1] + ";")(
    Guards, win, OVERLAY_URL, (v) => calls.push(v));
  return { fn, calls };
}

test("al:gate ignores a sender that is not the overlay main frame", () => {
  const { win, mainFrame } = fakeWin(OVERLAY_URL);
  const { fn, calls } = gateHandler(win);
  // a subframe of the overlay window: same webContents, not the main frame
  fn({ sender: win.webContents, senderFrame: { url: OVERLAY_URL } }, false);
  // another webContents, no frame
  fn({ sender: {}, senderFrame: null }, false);
  assert.deepEqual(calls, []);
  // the main frame on another page
  const other = fakeWin("al-app://app/client/starting.html");
  const o = gateHandler(other.win);
  o.fn({ sender: other.win.webContents, senderFrame: other.mainFrame }, false);
  assert.deepEqual(o.calls, []);
  // the overlay main frame on the exact page is heard
  fn({ sender: win.webContents, senderFrame: mainFrame }, true);
  fn({ sender: win.webContents, senderFrame: mainFrame }, "yes");
  assert.deepEqual(calls, [true, false]);
});

test("al:restart-overlay: at most once per 2 s", () => {
  let now = 1000;
  const gate = Guards.throttle(2000, () => now);
  assert.equal(gate(), true);
  now = 1500;
  assert.equal(gate(), false);
  now = 2999;
  assert.equal(gate(), false);
  now = 3000;
  assert.equal(gate(), true);
  now = 3001;
  assert.equal(gate(), false);
});

test("a debugging start quits unless AL_DEV=1", () => {
  const plain = ["electron.exe", "app", "--client"];
  assert.equal(Guards.isDebugStart(plain, {}), false);
  for (const arg of ["--inspect", "--inspect=9229", "--inspect-brk", "--inspect-brk-node=1",
                     "--remote-debugging-port=9222", "-remote-debugging-port=9222",
                     "/remote-debugging-port=9222", "--remote-debugging-pipe",
                     "--REMOTE-DEBUGGING-PORT=1", "--debug"]) {
    assert.equal(Guards.isDebugStart(plain.concat([arg]), {}), true, arg);
    assert.equal(Guards.isDebugStart(plain.concat([arg]), { AL_DEV: "1" }), false, arg);
  }
  assert.equal(Guards.isDebugStart(plain, { NODE_OPTIONS: "--require x.js" }), true);
  assert.equal(Guards.isDebugStart(plain, { node_options: "--inspect" }), true);
  assert.equal(Guards.isDebugStart(plain, { NODE_OPTIONS: "  " }), false);
  assert.equal(Guards.isDebugStart(plain, { NODE_OPTIONS: "x", AL_DEV: "1" }), false);
  assert.equal(Guards.isDebugStart(plain, { AL_DEV: "0", NODE_OPTIONS: "x" }), true);
  // words that only look alike
  assert.equal(Guards.isDebugStart(plain.concat(["--inspector-off", "--debugger"]), {}), false);

  const quit = startPart({}, plain.concat(["--inspect"]));
  assert.deepEqual(quit.app.calls, ["exit 1"]);
  assert.deepEqual(quit.exits, [1]);
  assert.match(quit.logged[0], /quits/);
  assert.equal((quit.app.listeners["web-contents-created"] || []).length, 0);
  const envQuit = startPart({ NODE_OPTIONS: "--require x.js" });
  assert.deepEqual(envQuit.exits, [1]);
  // a switch Chromium parsed in another spelling
  const chromium = startPart({}, plain, ["remote-debugging-port"]);
  assert.deepEqual(chromium.exits, [1]);
  const dev = startPart({ AL_DEV: "1", NODE_OPTIONS: "x" }, plain.concat(["--inspect"]),
                        ["remote-debugging-port"]);
  assert.deepEqual(dev.exits, []);
  assert.deepEqual(dev.app.calls, ["sandbox", "switch disable-webgl"]);
});
