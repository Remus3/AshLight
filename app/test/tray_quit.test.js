"use strict";
/* REL-TRAY-QUIT-CORE (decisions 0005, 0041): a tray Quit stops core and
   supervisor. On the operator's installed copy the Quit left both running:
   stop.ps1 was spawned with detached false, which on Windows puts it in
   libuv's kill-on-close job object, and app.quit() right after killed it
   before it wrote stop.request or a run.log line. Now stopAll writes
   <data>/stop.request itself, synchronously, before anything else, and
   stop.ps1 runs detached. Nothing real is started here: spawn is a fake
   and the homes are temp folders. */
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

test("stopAll in an installed home writes data/stop.request before stop.ps1, and detaches it", (t) => {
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
  // detached: outside libuv's kill-on-close job, so the client's exit
  // does not kill stop.ps1
  assert.equal(seen[0].opts.detached, true);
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
  const realSpawn = childProcess.spawn;
  childProcess.spawn = (exe, args, opts) => {
    order.push("spawn:" + (opts && opts.detached === true ? "detached" : "attached"));
    return { pid: 77, unref() {} };
  };
  t.after(() => { childProcess.spawn = realSpawn; });
  const electron = {
    app: {
      getPath: () => os.tmpdir(),
      quit() { order.push("quit:" + (fs.existsSync(stopFile) ? "requested" : "none")); }
    }
  };
  const client = Client.createClient({
    electron: electron, http: {}, repo: h.root, port: 8962, readToken: () => "",
    runtimeDir: h.data, log: () => {}, argv: ["electron.exe", "app", "--client"],
    toggleOverlay() {}, overlayVisible: () => true, restartOverlay() {}, overlayBounds: () => null
  });
  client.quit();
  assert.deepEqual(order, ["spawn:detached", "quit:requested"]);
});
