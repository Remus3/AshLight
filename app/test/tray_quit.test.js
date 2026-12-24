"use strict";
/* REL-TRAY-QUIT-CORE (decisions 0005, 0041): a tray Quit stops core and
   supervisor. On the operator's installed copy the Quit left both running:
   stop.ps1 was spawned with detached false, which on Windows puts it in
   libuv's kill-on-close job object, and app.quit() right after killed it
   before it wrote stop.request or a run.log line. Now stopAll writes
   <data>/stop.request itself, synchronously, before anything else.
   CLIENT-QUIT-STOP-SCRIPT: stop.ps1 starts through its -Detach switch
   (PowerShell spawned with detached true never ran it); a real quit is in
   tests/test_client_quit_stop.py. Nothing real is started here: spawn is a
   fake and the homes are temp folders. */
const test = require("node:test");
const assert = require("node:assert/strict");
const os = require("node:os");
const fs = require("node:fs");
const path = require("node:path");
const childProcess = require("node:child_process");
const Launcher = require("../client/launcher.js");
const Client = require("../client/window.js");

/* <tmp>/home with install.json, app/<version>/app and data/ (an installed
   copy as tools/release.py lays it out); returns {home, root, data}. */
function installedHome(t) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), "al-quit-"));
  t.after(() => fs.rmSync(home, { recursive: true, force: true }));
  const root = path.join(home, "app", "0.3.0");
  fs.mkdirSync(path.join(root, "app"), { recursive: true });
  fs.mkdirSync(path.join(home, "data"));
  fs.writeFileSync(path.join(home, "install.json"), JSON.stringify({ version: "0.3.0" }));
  return { home, root, data: path.join(home, "data") };
}

function checkoutRepo(t) {
  const repo = fs.mkdtempSync(path.join(os.tmpdir(), "al-quit-repo-"));
  t.after(() => fs.rmSync(repo, { recursive: true, force: true }));
  fs.mkdirSync(path.join(repo, "app"));
  fs.mkdirSync(path.join(repo, "ops", "runtime"), { recursive: true });
  return { root: repo, data: path.join(repo, "ops", "runtime") };
}

const ENV = { SystemRoot: "C" + ":" + "\\Windows", PATH: "" };

test("stopAll in an installed home writes data/stop.request before stop.ps1 -Detach", (t) => {
  const h = installedHome(t);
  const stopFile = path.join(h.data, "stop.request");
  const seen = [];
  const fake = (exe, args, opts) => {
    seen.push({ args, opts, requested: fs.existsSync(stopFile) });
    return { pid: 31, unref() {} };
  };
  assert.equal(Launcher.stopAll(h.root, fake, ENV), 31);
  assert.equal(seen.length, 1);
  assert.equal(seen[0].requested, true, "stop.request is written before stop.ps1 starts");
  assert.equal(fs.readFileSync(stopFile, "utf8").trim(), "stop");
  assert.equal(seen[0].args[seen[0].args.indexOf("-File") + 1], path.join(h.root, "scripts", "stop.ps1"));
  assert.equal(seen[0].opts.cwd, h.root);
  // PowerShell spawned with detached true gets no console and exits 0 unrun
  assert.equal(seen[0].args[seen[0].args.length - 1], "-Detach");
  assert.equal(seen[0].opts.detached, false);
  assert.equal(seen[0].opts.windowsHide, true);
  assert.equal(seen[0].opts.stdio, "ignore");
});

test("stopAll writes stop.request even when stop.ps1 cannot start", (t) => {
  const h = installedHome(t);
  assert.equal(Launcher.stopAll(h.root, () => { throw new Error("no ps"); }, ENV), 0);
  assert.ok(fs.existsSync(path.join(h.data, "stop.request")));
});

test("stopAll in a checkout writes ops/runtime/stop.request", (t) => {
  const r = checkoutRepo(t);
  const fake = () => ({ pid: 5, unref() {} });
  assert.equal(Launcher.stopAll(r.root, fake, ENV), 5);
  assert.ok(fs.existsSync(path.join(r.data, "stop.request")));
});

test("stopAll makes no folder when the data dir does not exist", (t) => {
  const repo = fs.mkdtempSync(path.join(os.tmpdir(), "al-quit-none-"));
  t.after(() => fs.rmSync(repo, { recursive: true, force: true }));
  assert.equal(Launcher.stopAll(repo, () => ({ pid: 6 }), ENV), 6);
  assert.ok(!fs.existsSync(path.join(repo, "ops")));
});

test("tray Quit in an installed-copy home: stop.request is on disk before the client exits", (t) => {
  const h = installedHome(t);
  const stopFile = path.join(h.data, "stop.request");
  const order = [];
  const lines = [];
  const realSpawn = childProcess.spawnSync;
  childProcess.spawnSync = (exe, args) => {
    order.push("spawn:" + args[args.length - 1]);
    return { pid: 0, status: null, error: Object.assign(new Error("x"), { code: "EACCES" }) };
  };
  t.after(() => { childProcess.spawnSync = realSpawn; });
  const electron = {
    app: {
      getPath: () => os.tmpdir(),
      quit() { order.push("quit:" + (fs.existsSync(stopFile) ? "requested" : "none")); }
    }
  };
  const client = Client.createClient({
    electron: electron, http: {}, repo: h.root, port: 8962, readToken: () => "",
    runtimeDir: h.data, log: (m) => { lines.push(m); }, argv: ["electron.exe", "app", "--client"],
    toggleOverlay() {}, overlayVisible: () => true, restartOverlay() {}, overlayBounds: () => null
  });
  client.quit();
  assert.deepEqual(order, ["spawn:-Detach", "quit:requested"]);
  assert.deepEqual(lines, ["client: stop.ps1 did not start (EACCES)"]);
});

/* AUDIT-61-QUIT-BALLOON (audit 2026-12-03 P2-2): a tray Quit closes the
   companion while the tray still exists; its "closed" handler must not show
   the "AshLight keeps running here" balloon as the app exits. In-memory
   Electron fakes; spawn is a fake, nothing real starts. */
function fakeEmitter() {
  const handlers = {};
  return {
    on(ev, fn) { (handlers[ev] = handlers[ev] || []).push(fn); return this; },
    once(ev, fn) { return this.on(ev, fn); },
    emit(ev, ...args) { for (const fn of handlers[ev] || []) { fn(...args); } }
  };
}

function balloonWorld(t) {
  const balloons = [];
  const windows = [];
  class BrowserWindow {
    constructor() {
      Object.assign(this, fakeEmitter());
      this.webContents = Object.assign(fakeEmitter(), {
        setWindowOpenHandler() {}, getURL: () => "", mainFrame: {}
      });
      windows.push(this);
    }
    setMenu() {}
    loadURL() {}
    isDestroyed() { return false; }
    isVisible() { return true; }
    isMinimized() { return false; }
    isMaximized() { return false; }
    show() {}
    showInactive() {}
    getBounds() { return { x: 0, y: 0, width: 1280, height: 860 }; }
    getNormalBounds() { return this.getBounds(); }
  }
  class Tray {
    constructor() { Object.assign(this, fakeEmitter()); }
    setToolTip() {}
    setContextMenu() {}
    displayBalloon(o) { balloons.push(o); }
    destroy() {}
  }
  const appEvents = fakeEmitter();
  const area = { x: 0, y: 0, width: 1920, height: 1040 };
  const display = { id: 1, workArea: area, bounds: area };
  const ses = { setPermissionRequestHandler() {}, setPermissionCheckHandler() {}, on() {} };
  const electron = {
    BrowserWindow, Tray,
    Menu: { buildFromTemplate: (tpl) => ({ template: tpl }) },
    nativeImage: { createEmpty: () => ({ addRepresentation() {} }) },
    session: { fromPartition: () => ses },
    shell: { openExternal: () => Promise.resolve() },
    screen: { getPrimaryDisplay: () => display, getAllDisplays: () => [display] },
    app: Object.assign(appEvents, {
      getPath: () => os.tmpdir(),
      quit() { appEvents.emit("before-quit"); for (const w of windows) { w.emit("closed"); } }
    })
  };
  const http = {
    request() {
      const req = fakeEmitter();
      req.destroy = () => {};
      req.end = () => { setImmediate(() => req.emit("error", new Error("refused"))); };
      return req;
    }
  };
  const realStart = Launcher.startCore;
  const realStop = Launcher.stopAll;
  Launcher.startCore = () => 4245;
  Launcher.stopAll = () => 0;
  const runtimeDir = fs.mkdtempSync(path.join(os.tmpdir(), "al-quit-balloon-"));
  const client = Client.createClient({
    electron: electron, http: http, repo: path.join(os.tmpdir(), "al-no-repo"),
    port: 8962, readToken: () => "", runtimeDir: runtimeDir, log: () => {},
    argv: ["electron.exe", "app", "--client"], toggleOverlay() {},
    overlayVisible: () => true, restartOverlay() {}, overlayBounds: () => null
  });
  t.after(() => {
    client.dispose();
    Launcher.startCore = realStart;
    Launcher.stopAll = realStop;
    fs.rmSync(runtimeDir, { recursive: true, force: true });
  });
  return { client, balloons, windows, electron };
}

test("tray Quit with a never-closed companion shows no closed-to-tray balloon", (t) => {
  const w = balloonWorld(t);
  w.client.open();
  assert.equal(w.windows.length, 1);
  w.client.quit();
  assert.deepEqual(w.balloons, [], "no 'keeps running' balloon while quitting");
});

test("an app quit from elsewhere (before-quit) shows no balloon either", (t) => {
  const w = balloonWorld(t);
  w.client.open();
  w.electron.app.quit();
  assert.deepEqual(w.balloons, []);
});

test("closing the companion with X still shows the balloon once", (t) => {
  const w = balloonWorld(t);
  w.client.open();
  w.windows[0].emit("closed");
  assert.equal(w.balloons.length, 1);
});
