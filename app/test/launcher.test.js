"use strict";
/* REL-UPDATE-LAUNCH (F-077, DEP-11): the client launcher applies a staged
   update before the core starts. app/client/launcher.js applyStaged(),
   relaunch(), startConfirm() and startCore() run against temp install
   folders with fake exec / spawn; nothing starts. */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const Home = require("../client/home.js");
const Launcher = require("../client/launcher.js");

const ENV = { SystemRoot: "C" + ":" + "\\Windows", PATH: "p", NODE_OPTIONS: "x" };
const RUNTIME_PY = "python-3.14.10";
const RUNTIME_EL = "electron-45.3.3";

function tmp(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "al-launch-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}

/* <home>/app/<version>/app, <home>/install.json and the electron.exe of
   the marker's runtime (an empty file: nothing runs it). */
function installed(root, marker, own) {
  const home = path.join(root, "AshLight Home");
  const doc = Object.assign({ version: "0.2.0", python: RUNTIME_PY, electron: RUNTIME_EL,
                              pending_confirm: false, start_attempts: 0 }, marker || {});
  for (const v of ["0.2.0", "0.3.0"]) {
    fs.mkdirSync(path.join(home, "app", v, "app"), { recursive: true });
  }
  const el = path.join(home, "runtime", RUNTIME_EL);
  fs.mkdirSync(el, { recursive: true });
  fs.writeFileSync(path.join(el, "electron.exe"), "");
  fs.writeFileSync(path.join(home, Home.MARKER_NAME), JSON.stringify(doc));
  const appDir = path.join(home, "app", own || "0.2.0", "app");
  return { home, appDir, payload: path.dirname(appDir), h: Home.resolve(appDir, {}, fs) };
}

function setMarker(home, patch) {
  const file = path.join(home, Home.MARKER_NAME);
  const doc = JSON.parse(fs.readFileSync(file, "utf8"));
  fs.writeFileSync(file, JSON.stringify(Object.assign(doc, patch)));
}

/* A recorder: one ordered list of exec / spawn calls. exec answers with
   code (0 returns out, any other code throws as execFileSync does). */
function recorder(code, out, onExec) {
  const calls = [];
  const exec = (exe, args, opts) => {
    calls.push({ kind: "exec", exe, args, opts });
    if (onExec) { onExec(); }
    if (code === 0) { return out || ""; }
    const err = new Error("exit " + code);
    err.status = code;
    err.stdout = out || "";
    throw err;
  };
  const spawn = (exe, args, opts) => {
    calls.push({ kind: "spawn", exe, args, opts });
    return { pid: 100 + calls.length, unref() {}, on() {} };
  };
  return { calls, exec, spawn };
}

function isRunPs1(c) {
  return c.kind === "spawn" && c.args.includes("-File") &&
    /scripts[\\/]run\.ps1$/.test(c.args[c.args.indexOf("-File") + 1]);
}

test("checkout mode: nothing changes, no installer process", async () => {
  const r = recorder(0);
  assert.equal(Launcher.applyStaged("R", r.exec, ENV), null);
  assert.equal(Launcher.relaunch("R", r.spawn, ENV), 0);
  assert.equal(Launcher.startConfirm("R", r.spawn, ENV), 0);
  let exited = false;
  const pid = await Launcher.startCore("R", 8961, r.spawn, ENV, { exec: r.exec, exit: () => { exited = true; } });
  assert.equal(r.calls.length, 1);
  assert.ok(isRunPs1(r.calls[0]));
  assert.equal(r.calls[0].opts.cwd, "R");
  assert.equal(pid, r.calls.length + 100);
  assert.equal(exited, false);
  // a checkout home object is the same
  const co = Home.resolve(path.resolve(__dirname, ".."), {}, fs);
  assert.equal(co.mode, "checkout");
  assert.equal(Launcher.applyStaged(co, r.exec, ENV), null);
  assert.equal(r.calls.filter((c) => c.kind === "exec").length, 0);
});

test("installed mode: applyStaged runs before startCore; a no-op costs one hidden process", async (t) => {
  const l = installed(tmp(t));
  const r = recorder(0, "apply-staged: nothing staged\n");
  const lines = [];
  await Launcher.startCore(l.h, 8960, r.spawn, ENV, { exec: r.exec, fs: fs, log: (m) => lines.push(m),
                                                exit: () => assert.fail("no exit on a no-op") });
  assert.equal(r.calls.length, 2);
  const [apply, run] = r.calls;
  assert.equal(apply.kind, "exec");
  assert.equal(apply.exe, path.join(l.home, "runtime", RUNTIME_PY, "python.exe"));
  assert.deepEqual(apply.args, [path.join(l.payload, "boot.py"), "server.al.install",
                                "apply-staged", "--if-due", "--home", l.home]);
  assert.equal(apply.opts.windowsHide, true);
  assert.equal(apply.opts.cwd, l.payload);
  assert.deepEqual(apply.opts.env, Home.childEnv(ENV));
  assert.ok(apply.opts.timeout > 0);
  assert.ok(isRunPs1(run));
  assert.equal(run.opts.cwd, l.payload);
  // nothing pending: no confirm helper
  assert.ok(!r.calls.some((c) => c.args.includes("confirm")));
  assert.deepEqual(lines, ["update: apply-staged: nothing staged"]);
});

/* AUDIT-61-APPLY-ASYNC (audit 2026-12-03 P2-1): startCore runs from the
   watch and connect() while the core is down, often in play. The installer
   (up to 120 s) must never block the Electron main thread: no
   execFileSync, run.ps1 chained on the async run. */
const CP = require("node:child_process");
const CP_REAL = { execFile: CP.execFile, execFileSync: CP.execFileSync };

function patchChildProcess(t, onExecFile) {
  const cp = CP;
  const saved = CP_REAL;
  const seen = { sync: 0, async: [] };
  cp.execFileSync = () => { seen.sync += 1; throw new Error("execFileSync called"); };
  cp.execFile = (file, args, opts, cb) => {
    seen.async.push({ file, args, opts });
    setImmediate(() => onExecFile(cb));
    return { stdin: { end() {} } };
  };
  t.after(() => { cp.execFile = saved.execFile; cp.execFileSync = saved.execFileSync; });
  return seen;
}

test("startCore never calls execFileSync and still applies a due staged version", async (t) => {
  const l = installed(tmp(t));
  const seen = patchChildProcess(t, (cb) => {
    setMarker(l.home, { version: "0.3.0", previous: "0.2.0", pending_confirm: true });
    const err = new Error("Command failed");
    err.code = Launcher.EXIT_SWITCHED; // execFile's exit code field
    cb(err, "apply-staged: switched 0.2.0 to 0.3.0\n", "");
  });
  const r = recorder(0);
  let exits = 0;
  const lines = [];
  const p = Launcher.startCore(l.h, 8960, r.spawn, Object.assign({}, ENV),
                               { fs: fs, exit: () => { exits += 1; }, log: (m) => lines.push(m) });
  // the call returns at once: nothing relaunched or exited before the installer answers
  assert.equal(typeof p.then, "function");
  assert.equal(exits, 0);
  assert.equal(r.calls.length, 0);
  assert.equal(await p, 0);
  assert.equal(seen.sync, 0, "execFileSync never runs");
  assert.equal(seen.async.length, 1);
  assert.deepEqual(seen.async[0].args, [path.join(l.payload, "boot.py"), "server.al.install",
                                        "apply-staged", "--if-due", "--home", l.home]);
  assert.equal(seen.async[0].opts.windowsHide, true);
  assert.ok(seen.async[0].opts.timeout > 0);
  // the due version applied: the client relaunches from it and this one exits
  assert.equal(exits, 1);
  assert.deepEqual(r.calls.map((c) => c.kind), ["spawn"]);
  assert.deepEqual(r.calls[0].args, [path.join(l.home, "app", "0.3.0", "app"), "--client"]);
  assert.ok(!r.calls.some(isRunPs1));
  assert.deepEqual(lines, ["update: apply-staged: switched 0.2.0 to 0.3.0"]);
  // a later (watch) restart with nothing staged: run.ps1 follows the async run
  const l2 = installed(tmp(t));
  const seen2 = patchChildProcess(t, (cb) => cb(null, "apply-staged: nothing staged\n", ""));
  const r2 = recorder(0);
  const env2 = Object.assign({}, ENV);
  for (let i = 0; i < 2; i++) {
    const pid = await Launcher.startCore(l2.h, 8960, r2.spawn, env2,
                                         { fs: fs, exit: () => assert.fail("no exit"), log: () => {} });
    assert.ok(pid > 0);
  }
  assert.equal(seen2.sync, 0);
  assert.equal(seen2.async.length, 2);
  assert.equal(r2.calls.filter(isRunPs1).length, 2);
  // an installer that cannot run (ENOENT, timeout: no exit code) never blocks the start
  const l3 = installed(tmp(t));
  const seen3 = patchChildProcess(t, (cb) => {
    const err = new Error("spawn ENOENT");
    err.code = "ENOENT";
    cb(err, "", "");
  });
  const r3 = recorder(0);
  assert.ok(await Launcher.startCore(l3.h, 0, r3.spawn, Object.assign({}, ENV),
                                     { fs: fs, exit: () => assert.fail("no exit"), log: () => {} }) > 0);
  assert.equal(seen3.sync, 0);
  assert.ok(r3.calls.some(isRunPs1));
});

test("applyNow's installer runs never call execFileSync", async (t) => {
  const l = installed(tmp(t));
  const seen = patchChildProcess(t, (cb) => {
    const err = new Error("Command failed");
    err.code = Launcher.EXIT_BUSY;
    cb(err, "apply-staged: a core of this home runs; not switched\n", "");
  });
  const r = recorder(0);
  let clock = 0;
  const word = await Launcher.applyNow(l.h, 8960, {
    spawn: r.spawn, fs: fs, env: Object.assign({}, ENV), log: () => {}, exit: () => assert.fail(),
    check: () => Promise.resolve(false), now: () => clock, waitMs: 1000, stepMs: 1,
    busyWaitMs: 3000, busyStepMs: 1000, sleep: (ms) => { clock += ms; return Promise.resolve(); }
  });
  assert.equal(word, "restarted");
  assert.equal(seen.sync, 0);
  // 4 busy asks, then the restart's own apply-staged --if-due
  assert.equal(seen.async.filter((c) => !c.args.includes("--if-due")).length, 4);
  assert.ok(r.calls.some(isRunPs1));
});

test("the payload root text (window.js's opts.repo) resolves to the install", async (t) => {
  const l = installed(tmp(t));
  const r = recorder(0);
  await Launcher.startCore(l.payload, 0, r.spawn, ENV, { exec: r.exec, fs: fs, log: () => {} });
  assert.equal(r.calls[0].kind, "exec");
  assert.ok(isRunPs1(r.calls[1]));
});

test("after a switch the client starts from the marker's version and this process exits", async (t) => {
  const l = installed(tmp(t));
  const r = recorder(Launcher.EXIT_SWITCHED, "apply-staged: switched 0.2.0 to 0.3.0\n",
                     () => setMarker(l.home, { version: "0.3.0", previous: "0.2.0",
                                               pending_confirm: true }));
  let exits = 0;
  const lines = [];
  const pid = await Launcher.startCore(l.h, 8960, r.spawn, ENV,
                                 { exec: r.exec, fs: fs, exit: () => { exits += 1; }, log: (m) => lines.push(m) });
  assert.equal(pid, 0);
  assert.equal(exits, 1);
  assert.equal(r.calls.length, 2);
  const re = r.calls[1];
  assert.equal(re.kind, "spawn");
  assert.equal(re.exe, path.join(l.home, "runtime", RUNTIME_EL, "electron.exe"));
  const newApp = path.join(l.home, "app", "0.3.0", "app");
  assert.deepEqual(re.args, [newApp, "--client"]);
  assert.equal(re.opts.cwd, newApp);
  assert.equal(re.opts.detached, true);
  assert.equal(re.opts.windowsHide, true);
  // REL-CONFIRM-CLIENT: the switch's relaunch is the new version's first
  // (counted) start
  assert.deepEqual(re.opts.env, Object.assign(Home.childEnv(ENV),
                                              { [Launcher.COUNTED_ENV]: "0.3.0" }));
  // the old version's run.ps1 never starts: the new core serves its own pages
  assert.ok(!r.calls.some(isRunPs1));
  assert.deepEqual(lines, ["update: apply-staged: switched 0.2.0 to 0.3.0"]);
});

test("a switch whose new runtime is missing goes on with this start", async (t) => {
  const l = installed(tmp(t));
  const r = recorder(Launcher.EXIT_SWITCHED, "",
                     () => setMarker(l.home, { version: "0.3.0", electron: "electron-99.0.0" }));
  let exits = 0;
  await Launcher.startCore(l.h, 0, r.spawn, ENV, { exec: r.exec, fs: fs, exit: () => { exits += 1; }, log: () => {} });
  assert.equal(exits, 0);
  assert.ok(r.calls.some(isRunPs1));
  // a marker naming a path instead of a folder is refused
  setMarker(l.home, { version: "..\\x", electron: RUNTIME_EL });
  assert.equal(Launcher.relaunch(l.h, r.spawn, ENV, fs), 0);
});

test("while pending_confirm is true each start bumps the attempt first; confirm starts after startCore", async (t) => {
  // the client of the pending version itself (started some other way than
  // through the previous client: no counted mark)
  const l = installed(tmp(t), { version: "0.3.0", previous: "0.2.0", pending_confirm: true },
                      "0.3.0");
  const r = recorder(0, "apply-staged: start 1 of 0.3.0 counted\n");
  await Launcher.startCore(l.h, 8960, r.spawn, ENV, { exec: r.exec, fs: fs, log: () => {},
                                                exit: () => assert.fail("no exit") });
  assert.deepEqual(r.calls.map((c) => c.kind), ["exec", "spawn", "spawn"]);
  // the installer (which bumps start_attempts while pending) runs first
  assert.ok(r.calls[0].args.includes("apply-staged"));
  assert.ok(isRunPs1(r.calls[1]));
  const confirm = r.calls[2];
  assert.equal(confirm.exe, path.join(l.home, "runtime", RUNTIME_PY, "pythonw.exe"));
  assert.deepEqual(confirm.args, [path.join(l.payload, "boot.py"), "server.al.install",
                                  "confirm", "--wait", "--home", l.home]);
  assert.equal(confirm.opts.detached, true);
  assert.equal(confirm.opts.windowsHide, true);
  assert.equal(confirm.opts.stdio, "ignore");
  assert.deepEqual(confirm.opts.env, Home.childEnv(ENV));
});

test("a missing python or a failing installer never blocks the start", async (t) => {
  // the marker names no python runtime: no installer process at all
  const l = installed(tmp(t), { python: "", pending_confirm: true });
  assert.equal(l.h.pythonDir, null);
  const r = recorder(0);
  await Launcher.startCore(l.h, 0, r.spawn, ENV, { exec: r.exec, fs: fs, log: () => {} });
  assert.equal(r.calls.length, 1);
  assert.ok(isRunPs1(r.calls[0]));
  // an installer that fails, is busy, or cannot run at all (ENOENT, timeout)
  const l2 = installed(tmp(t));
  for (const code of [1, 2, 3, null]) {
    const f = recorder(code === null ? 1 : code);
    const exec = code === null
      ? (exe, args, opts) => { f.calls.push({ kind: "exec", exe, args, opts }); throw new Error("ENOENT"); }
      : f.exec;
    let exited = false;
    const pid = await Launcher.startCore(l2.h, 0, f.spawn, ENV,
                                   { exec: exec, fs: fs, exit: () => { exited = true; }, log: () => {} });
    assert.equal(exited, false);
    assert.ok(f.calls.some(isRunPs1), "run.ps1 starts after installer code " + code);
    assert.ok(pid > 0);
  }
  assert.deepEqual(Launcher.applyStaged(l2.h, () => { throw new Error("ENOENT"); }, ENV),
                   { code: null, line: "" });
  // a confirm helper that cannot start is ignored
  setMarker(l2.home, { pending_confirm: true });
  assert.equal(Launcher.startConfirm(l2.h, () => { throw new Error("no pythonw"); }, ENV, fs), 0);
});

/* REL-CONFIRM-CLIENT (research 0066 F11b / G5): the shortcuts stay on the
   previous version until the confirm, so a start of a pending version is
   a start of the previous client, which counts it and hands over. */
const PENDING = { version: "0.3.0", previous: "0.2.0", pending_confirm: true, start_attempts: 1 };

test("ownVersion is the payload folder of an install, null in a checkout", async (t) => {
  const l = installed(tmp(t));
  assert.equal(Launcher.ownVersion(l.h, ENV), "0.2.0");
  assert.equal(Launcher.ownVersion("R", ENV), null);
});

test("a start of a pending version through the previous client is counted, then handed over", async (t) => {
  const l = installed(tmp(t), PENDING);
  const r = recorder(0, "apply-staged: start 2 of 0.3.0 before its confirm\n");
  let exits = 0;
  const env = Object.assign({}, ENV);
  const pid = await Launcher.startCore(l.h, 8960, r.spawn, env,
                                 { exec: r.exec, fs: fs, exit: () => { exits += 1; }, log: () => {} });
  assert.equal(pid, 0);
  assert.equal(exits, 1);
  assert.deepEqual(r.calls.map((c) => c.kind), ["exec", "spawn"]);
  assert.ok(r.calls[0].args.includes("apply-staged") && r.calls[0].args.includes("--if-due"));
  const re = r.calls[1];
  assert.deepEqual(re.args, [path.join(l.home, "app", "0.3.0", "app"), "--client"]);
  assert.equal(re.opts.env[Launcher.COUNTED_ENV], "0.3.0");
  // the previous version's run.ps1 never starts against the new marker
  assert.ok(!r.calls.some(isRunPs1));
});

test("a busy or failed installer still hands over, but the start is not marked counted", async (t) => {
  const l = installed(tmp(t), PENDING);
  for (const code of [3, 1]) {
    const r = recorder(code);
    let exits = 0;
    await Launcher.startCore(l.h, 0, r.spawn, Object.assign({}, ENV),
                       { exec: r.exec, fs: fs, exit: () => { exits += 1; }, log: () => {} });
    assert.equal(exits, 1);
    assert.equal(r.calls[1].opts.env[Launcher.COUNTED_ENV], undefined);
  }
});

test("the relaunched client does not count its start again; later starts do", async (t) => {
  const l = installed(tmp(t), PENDING, "0.3.0");
  const env = Object.assign({}, ENV, { [Launcher.COUNTED_ENV]: "0.3.0" });
  const r = recorder(0);
  await Launcher.startCore(l.h, 8960, r.spawn, env, { exec: r.exec, fs: fs, log: () => {},
                                                exit: () => assert.fail("no exit") });
  assert.ok(!r.calls.some((c) => c.kind === "exec"), "the counted start ran apply-staged");
  assert.ok(isRunPs1(r.calls[0]));
  assert.ok(r.calls.some((c) => c.args.includes("confirm")));
  // read once and removed: no child inherits it
  assert.equal(env[Launcher.COUNTED_ENV], undefined);
  // a counted mark for another version counts as usual
  const env2 = Object.assign({}, ENV, { [Launcher.COUNTED_ENV]: "0.9.0" });
  const r2 = recorder(0);
  await Launcher.startCore(l.h, 8960, r2.spawn, env2, { exec: r2.exec, fs: fs, log: () => {} });
  assert.equal(r2.calls[0].kind, "exec");
});

test("the third start rolls back and goes on in the previous client", async (t) => {
  const l = installed(tmp(t), Object.assign({}, PENDING, { start_attempts: 2 }));
  const r = recorder(Launcher.EXIT_SWITCHED, "apply-staged: rolled back\n",
                     () => setMarker(l.home, { version: "0.2.0", previous: null,
                                               pending_confirm: false, start_attempts: 0 }));
  let exits = 0;
  const pid = await Launcher.startCore(l.h, 8960, r.spawn, Object.assign({}, ENV),
                                 { exec: r.exec, fs: fs, exit: () => { exits += 1; }, log: () => {} });
  assert.equal(exits, 0);
  assert.ok(pid > 0);
  assert.deepEqual(r.calls.map((c) => c.kind), ["exec", "spawn"]);
  assert.ok(isRunPs1(r.calls[1]));
});

test("handOverAtReady: with a core already up the ready hook counts and hands over once", async (t) => {
  const l = installed(tmp(t), PENDING);
  const r = recorder(0);
  const env = Object.assign({}, ENV);
  let exits = 0;
  const out = Launcher.handOverAtReady(l.payload, { env: env, fs: fs, exec: r.exec, spawn: r.spawn,
                                                    exit: () => { exits += 1; } });
  assert.equal(out, true);
  assert.equal(exits, 1);
  assert.deepEqual(r.calls.map((c) => c.kind), ["exec", "spawn"]);
  assert.equal(r.calls[1].opts.env[Launcher.COUNTED_ENV], "0.3.0");
  // a relaunch that cannot start: the start is counted once, never twice
  const l2 = installed(tmp(t), Object.assign({}, PENDING, { electron: "electron-99.0.0" }));
  const r2 = recorder(0);
  const env2 = Object.assign({}, ENV);
  assert.equal(Launcher.handOverAtReady(l2.payload, { env: env2, fs: fs, exec: r2.exec,
                                                      spawn: r2.spawn, exit: () => assert.fail() }),
               false);
  await Launcher.startCore(l2.h, 0, r2.spawn, env2, { exec: r2.exec, fs: fs, log: () => {},
                                                exit: () => assert.fail() });
  assert.equal(r2.calls.filter((c) => c.kind === "exec").length, 1);
  assert.ok(r2.calls.some(isRunPs1));
});

test("handOverAtReady: nothing when the marker names this client, in a checkout, or after startCore", async (t) => {
  const l = installed(tmp(t));
  const r = recorder(0);
  const no = { fs: fs, exec: r.exec, spawn: r.spawn, exit: () => assert.fail("no exit") };
  assert.equal(Launcher.handOverAtReady(l.payload, Object.assign({ env: Object.assign({}, ENV) }, no)),
               false);
  assert.equal(Launcher.handOverAtReady(path.resolve(__dirname, "..", ".."),
                                        Object.assign({ env: Object.assign({}, ENV) }, no)), false);
  const l2 = installed(tmp(t), PENDING);
  const env = Object.assign({}, ENV);
  const r2 = recorder(0);
  // startCore ran first and its relaunch failed (no electron): ready adds nothing
  setMarker(l2.home, { electron: "electron-99.0.0" });
  await Launcher.startCore(l2.h, 0, r2.spawn, env, { exec: r2.exec, fs: fs, log: () => {} });
  assert.equal(Launcher.handOverAtReady(l2.payload, Object.assign({}, no,
    { env: env, exec: r2.exec, spawn: r2.spawn })), false);
  assert.equal(r2.calls.filter((c) => c.kind === "exec").length, 1);
  assert.equal(r.calls.length, 0);
});

test("45-client-alive: ready writes the heartbeat, quit removes only its own", async (t) => {
  const Alive = require("../parts/45-client-alive.js");
  const l = installed(tmp(t));
  const data = path.join(l.home, "data");
  const ctx = { clientMode: true, selftest: false, repo: l.payload, runtimeDir: data,
                env: Object.assign({}, ENV), log: () => {}, app: { getVersion: () => "9.9.9" } };
  const stub = { handOverAtReady: () => false, ownVersion: Launcher.ownVersion };
  Alive.ready(ctx, { launcher: stub, pid: 4242, now: () => Date.UTC(2026, 10, 29, 12, 0, 0) });
  const file = path.join(data, Alive.ALIVE_FILE);
  assert.deepEqual(JSON.parse(fs.readFileSync(file, "ascii")),
                   { schema: 1, version: "0.2.0", pid: 4242, at: "2026-11-29T12:00:00Z" });
  Alive.quit(ctx, { pid: 1 });                       // another process's beat stays
  assert.ok(fs.existsSync(file));
  Alive.quit(ctx, { pid: 4242 });
  assert.ok(!fs.existsSync(file));
  // a hand-over writes nothing; a self-test or an overlay-only start does nothing
  Alive.ready(ctx, { launcher: { handOverAtReady: () => true, ownVersion: () => "0.2.0" } });
  assert.ok(!fs.existsSync(file));
  for (const extra of [{ selftest: true }, { clientMode: false }]) {
    Alive.ready(Object.assign({}, ctx, extra), {
      launcher: { handOverAtReady: () => assert.fail("no step"), ownVersion: () => "0.2.0" } });
  }
  assert.ok(!fs.existsSync(file));
  // a checkout names the app's own version
  const co = Object.assign({}, ctx, { repo: path.resolve(__dirname, "..", "..") });
  Alive.ready(co, { launcher: stub, pid: 7 });
  assert.equal(JSON.parse(fs.readFileSync(file, "ascii")).version, "9.9.9");
});

/* REL-UPDATE-APPLY-NOW: one 'Update now' click finishes the update. The
   core writes <data>/apply_now.request after the click's staging run; the
   client takes it, stops the core through stop.request, waits for it to be
   gone and runs apply-staged (no --if-due), then relaunches or restarts. */
function applyOpts(r, events, extra) {
  return Object.assign({
    exec: r.exec, spawn: r.spawn, fs: fs, env: ENV, log: () => {},
    exit: () => events.push("exit"), sleep: () => Promise.resolve(), waitMs: 1000, stepMs: 1,
    busyWaitMs: 0
  }, extra || {});
}

/* REL-APPLY-NOW-SUPERVISOR (operator report 2026-12-01): the core is gone
   but the keepalive supervisor sees stop.request only on its next 5 s poll,
   so apply-staged first answers EXIT_BUSY. applyNow asks again until it is
   free; before the fix the first busy answer restarted the core through
   run.ps1, which removed stop.request, the supervisor stayed and no Update
   now click ever applied. */
test("applyNow: a supervisor still leaving (busy) is waited for, then the switch runs", async (t) => {
  const l = installed(tmp(t));
  const events = [];
  let busy = 2; // the supervisor leaves after two more answers
  const calls = [];
  const exec = (exe, args, opts) => {
    calls.push({ kind: "exec", exe, args, opts });
    const err = new Error("exit");
    if (busy > 0) {
      busy -= 1;
      events.push("apply:busy");
      err.status = Launcher.EXIT_BUSY;
      err.stdout = "apply-staged: a core of this home runs; not switched\n";
      throw err;
    }
    events.push("apply:switched");
    setMarker(l.home, { version: "0.3.0", previous: "0.2.0", pending_confirm: true });
    err.status = Launcher.EXIT_SWITCHED;
    err.stdout = "apply-staged: switched 0.2.0 to 0.3.0\n";
    throw err;
  };
  const spawn = (exe, args, opts) => {
    calls.push({ kind: "spawn", exe, args, opts });
    return { pid: 100 + calls.length, unref() {}, on() {} };
  };
  let clock = 0;
  const word = await Launcher.applyNow(l.h, 8960, applyOpts({ exec, spawn }, events, {
    check: () => Promise.resolve(false), now: () => clock, busyWaitMs: 15000, busyStepMs: 1000,
    sleep: (ms) => { events.push("sleep:" + ms); clock += ms; return Promise.resolve(); }
  }));
  assert.equal(word, "switched");
  assert.deepEqual(events, ["apply:busy", "sleep:1000", "apply:busy", "sleep:1000",
                            "apply:switched", "exit"]);
  assert.ok(!calls.some(isRunPs1), "no restart of the old core");
  assert.equal(calls[calls.length - 1].args[0], path.join(l.home, "app", "0.3.0", "app"));
});

test("applyNow: a supervisor that never leaves ends in one restart within the busy wait", async (t) => {
  const l = installed(tmp(t));
  const events = [];
  const r = recorder(Launcher.EXIT_BUSY, "apply-staged: a core of this home runs; not switched\n");
  let clock = 0;
  const word = await Launcher.applyNow(l.h, 8960, applyOpts(r, events, {
    check: () => Promise.resolve(false), now: () => clock, busyWaitMs: 15000, busyStepMs: 1000,
    sleep: (ms) => { clock += ms; return Promise.resolve(); }
  }));
  assert.equal(word, "restarted");
  assert.equal(r.calls.filter((c) => c.kind === "exec" && !c.args.includes("--if-due")).length, 16);
  assert.equal(r.calls.filter(isRunPs1).length, 1);
  assert.ok(!events.includes("exit"));
});

test("applyNow: stop.request first, apply-staged only once the core is gone, then relaunch", async (t) => {
  const l = installed(tmp(t));
  fs.mkdirSync(l.h.dataDir, { recursive: true });
  const stopFile = path.join(l.h.dataDir, "stop.request");
  const events = [];
  let up = 2; // the core answers twice more after the stop request
  const r = recorder(Launcher.EXIT_SWITCHED, "apply-staged: switched 0.2.0 to 0.3.0\n", () => {
    events.push("apply:" + fs.existsSync(stopFile));
    setMarker(l.home, { version: "0.3.0", previous: "0.2.0", pending_confirm: true });
  });
  const check = () => {
    events.push("check:" + fs.existsSync(stopFile));
    up -= 1;
    return Promise.resolve(up >= 0);
  };
  const word = await Launcher.applyNow(l.h, 8960, applyOpts(r, events, { check: check }));
  assert.equal(word, "switched");
  assert.deepEqual(events, ["check:true", "check:true", "check:true", "apply:true", "exit"]);
  const apply = r.calls[0];
  assert.equal(apply.kind, "exec");
  assert.deepEqual(apply.args, [path.join(l.payload, "boot.py"), "server.al.install",
                                "apply-staged", "--home", l.home]);
  assert.equal(apply.opts.windowsHide, true);
  // relaunched from the new version; the old run.ps1 never starts
  assert.equal(r.calls[1].kind, "spawn");
  assert.equal(r.calls[1].args[0], path.join(l.home, "app", "0.3.0", "app"));
  assert.ok(!r.calls.some(isRunPs1));
});

test("applyNow: nothing switched (busy or failed) restarts the core through run.ps1", async (t) => {
  const l = installed(tmp(t));
  for (const code of [0, 2, 3]) {
    const events = [];
    const r = recorder(code, "apply-staged: a core of this home runs; not switched\n");
    const word = await Launcher.applyNow(l.h, 8960, applyOpts(r, events, {
      check: () => Promise.resolve(false)
    }));
    assert.equal(word, "restarted");
    assert.ok(!r.calls[0].args.includes("--if-due"));
    assert.ok(r.calls.some(isRunPs1), "run.ps1 after code " + code);
    assert.ok(!events.includes("exit"));
  }
});

test("applyNow: a core that never goes away still ends in a restart, never a hang", async (t) => {
  const l = installed(tmp(t));
  const events = [];
  const r = recorder(3, "");
  let clock = 0;
  const word = await Launcher.applyNow(l.h, 0, applyOpts(r, events, {
    check: () => Promise.resolve(true), now: () => clock,
    sleep: () => { clock += 500; return Promise.resolve(); }
  }));
  assert.equal(word, "busy");
  assert.ok(r.calls.some(isRunPs1));
  assert.ok(!events.includes("exit"));
});

/* REL-APPLY-LOOP-BOUND: the core counts its idle asks in
   <data>/apply_asked.json; applyNow writes the word it ended with
   (restarted / busy / rolled-back) into that record, only when the record
   names the version it was asked to apply, before the core restarts. */
test("applyNow: the end word goes into the core's ask record", async (t) => {
  const l = installed(tmp(t));
  fs.mkdirSync(l.h.dataDir, { recursive: true });
  const file = path.join(l.h.dataDir, Launcher.APPLY_ASKED_FILE);
  const rec = { version: "0.3.0", count: 2, first_at: 1000, last_at: 1600 };
  const cases = [
    [{ check: () => Promise.resolve(false) }, 0, "restarted"],
    [{ check: () => Promise.resolve(true), waitMs: 0 }, 0, "busy"]
  ];
  for (const [extra, code, want] of cases) {
    fs.writeFileSync(file, JSON.stringify(rec));
    const events = [];
    const r = recorder(code, "apply-staged: nothing staged\n", () => {
      events.push("apply:" + JSON.parse(fs.readFileSync(file, "ascii")).result);
    });
    const word = await Launcher.applyNow(l.h, 8960, applyOpts(r, events, Object.assign({
      version: "0.3.0", now: () => 1700000
    }, extra)));
    assert.equal(word, want);
    const doc = JSON.parse(fs.readFileSync(file, "ascii"));
    assert.deepEqual(doc, Object.assign({}, rec, { result: want, result_at: 1700 }));
    if (want === "restarted") {  // the apply ran first, the word came after it
      assert.equal(events[0], "apply:undefined");
    }
  }
  // another version's record, or no version given, stays untouched
  for (const version of ["0.3.1", undefined]) {
    fs.writeFileSync(file, JSON.stringify(rec));
    const r = recorder(0, "");
    await Launcher.applyNow(l.h, 8960, applyOpts(r, [], {
      version: version, check: () => Promise.resolve(false) }));
    assert.deepEqual(JSON.parse(fs.readFileSync(file, "ascii")), rec);
  }
  // no record: none is made
  fs.unlinkSync(file);
  await Launcher.applyNow(l.h, 8960, applyOpts(recorder(0, ""), [], {
    version: "0.3.0", check: () => Promise.resolve(false) }));
  assert.ok(!fs.existsSync(file));
});

test("writeApplyEnd: only the fixed words, only into a small record of that version", async (t) => {
  const l = installed(tmp(t));
  fs.mkdirSync(l.h.dataDir, { recursive: true });
  const file = path.join(l.h.dataDir, Launcher.APPLY_ASKED_FILE);
  fs.writeFileSync(file, JSON.stringify({ version: "0.3.0", count: 1, first_at: 5, last_at: 5 }));
  assert.equal(Launcher.writeApplyEnd(l.h.dataDir, "0.3.0", "rolled-back", fs, 9000), true);
  assert.deepEqual(JSON.parse(fs.readFileSync(file, "ascii")),
                   { version: "0.3.0", count: 1, first_at: 5, last_at: 5,
                     result: "rolled-back", result_at: 9000 });
  // only the fixed words are written; a foreign or too large file is left alone
  assert.equal(Launcher.writeApplyEnd(l.h.dataDir, "0.3.0", "switched", fs, 9000), false);
  fs.writeFileSync(file, "[1]");
  assert.equal(Launcher.writeApplyEnd(l.h.dataDir, "0.3.0", "busy", fs, 9000), false);
  assert.equal(fs.readFileSync(file, "ascii"), "[1]");
  fs.writeFileSync(file, JSON.stringify({ version: "0.3.0", count: 1, pad: "x".repeat(5000) }));
  assert.equal(Launcher.writeApplyEnd(l.h.dataDir, "0.3.0", "busy", fs, 9000), false);
});

test("applyNow: a checkout does nothing", async (t) => {
  const r = recorder(0);
  const events = [];
  const word = await Launcher.applyNow("R", 8961, applyOpts(r, events, {
    check: () => { events.push("check"); return Promise.resolve(false); }
  }));
  assert.equal(word, "checkout");
  assert.deepEqual(r.calls, []);
  assert.deepEqual(events, []);
});

test("takeApplyRequest: a valid request is taken once; anything else is dropped", async (t) => {
  const dir = tmp(t);
  const file = path.join(dir, Launcher.APPLY_REQUEST_FILE);
  assert.equal(Launcher.APPLY_REQUEST_FILE, "apply_now.request");
  assert.equal(Launcher.takeApplyRequest(dir, fs), null);
  fs.writeFileSync(file, JSON.stringify({ version: "0.3.0" }));
  assert.equal(Launcher.takeApplyRequest(dir, fs), "0.3.0");
  assert.equal(fs.existsSync(file), false);
  assert.equal(Launcher.takeApplyRequest(dir, fs), null);
  for (const bad of ["{", "[]", JSON.stringify({ version: "..\\x" }), JSON.stringify({}),
                     JSON.stringify({ version: "x".repeat(5000) })]) {
    fs.writeFileSync(file, bad);
    assert.equal(Launcher.takeApplyRequest(dir, fs), null, bad.slice(0, 20));
    assert.equal(fs.existsSync(file), false);
  }
});

test("child_process stays in launcher.js only", () => {
  const src = fs.readFileSync(path.join(__dirname, "..", "client", "launcher.js"), "utf8");
  assert.match(src, /require\("child_process"\)/);
  for (const name of ["window.js", "home.js"]) {
    const other = fs.readFileSync(path.join(__dirname, "..", "client", name), "utf8");
    assert.ok(!/require\("child_process"\)/.test(other), name);
  }
});

/* REL-46-P2 (research 0066 F13b): a logon tray-only start (--client
   --tray, decision 0011) that relaunches for a pending or switched version
   stays tray-only: the relaunch forwards --tray. */
test("trayStart needs --client and --tray together", () => {
  assert.equal(Launcher.TRAY_FLAG, "--tray");
  assert.equal(Launcher.trayStart(["electron.exe", "app", "--client", "--tray"]), true);
  assert.equal(Launcher.trayStart(["electron.exe", "app", "--CLIENT", "--Tray"]), true);
  assert.equal(Launcher.trayStart(["electron.exe", "app", "--client"]), false);
  assert.equal(Launcher.trayStart(["electron.exe", "app", "--tray"]), false);
  assert.equal(Launcher.trayStart(["--client", "--tray=1"]), false);
  assert.equal(Launcher.trayStart("--client --tray"), false);
  assert.equal(Launcher.trayStart(undefined), false);
});

test("a tray-only start with a pending version relaunches tray-only", async (t) => {
  const tray = ["electron.exe", "app", "--client", "--tray"];
  // the previous client starts while the marker names the pending 0.3.0
  const l = installed(tmp(t), { version: "0.3.0", previous: "0.2.0", pending_confirm: true },
                      "0.2.0");
  const r = recorder(0, "apply-staged: start 1 of 0.3.0 counted\n");
  let exits = 0;
  await Launcher.startCore(l.h, 8960, r.spawn, Object.assign({}, ENV),
                     { exec: r.exec, fs: fs, log: () => {}, argv: tray, exit: () => { exits += 1; } });
  assert.equal(exits, 1);
  const re = r.calls.find((c) => c.kind === "spawn");
  assert.deepEqual(re.args, [path.join(l.home, "app", "0.3.0", "app"), "--client", "--tray"]);
  assert.ok(!r.calls.some(isRunPs1));
  // the ready hook's hand-over forwards it too
  const l2 = installed(tmp(t), { version: "0.3.0", previous: "0.2.0", pending_confirm: true },
                       "0.2.0");
  const r2 = recorder(0, "");
  assert.equal(Launcher.handOverAtReady(l2.payload, { env: Object.assign({}, ENV), fs: fs,
    exec: r2.exec, spawn: r2.spawn, argv: tray, log: () => {}, exit: () => {} }), true);
  assert.deepEqual(r2.calls.find((c) => c.kind === "spawn").args.slice(1), ["--client", "--tray"]);
  // a plain client start never gains --tray
  const r3 = recorder(0);
  Launcher.relaunch(l.h, r3.spawn, ENV, fs, false, ["electron.exe", "app", "--client"]);
  assert.deepEqual(r3.calls[0].args.slice(1), ["--client"]);
});

test("applyNow from a tray-only client relaunches tray-only", async (t) => {
  const l = installed(tmp(t));
  const events = [];
  const r = recorder(Launcher.EXIT_SWITCHED, "",
                     () => setMarker(l.home, { version: "0.3.0", previous: "0.2.0",
                                               pending_confirm: true }));
  const word = await Launcher.applyNow(l.h, 8960, applyOpts(r, events, {
    check: () => Promise.resolve(false), argv: ["electron.exe", "app", "--client", "--tray"]
  }));
  assert.equal(word, "switched");
  assert.deepEqual(r.calls[1].args.slice(1), ["--client", "--tray"]);
});

/* REL-46-P2 (research 0066 F13a): the marker moved to a pending version
   but the relaunch did not start: the switch is rolled back at once, so
   the old client never runs its run.ps1 under the new version's marker. */
test("a switch whose relaunch fails is rolled back before run.ps1", async (t) => {
  const l = installed(tmp(t));
  let n = 0;
  const r = recorder(Launcher.EXIT_SWITCHED, "rollback: 0.3.0 to 0.2.0\n", () => {
    n += 1;
    if (n === 1) {
      setMarker(l.home, { version: "0.3.0", previous: "0.2.0", pending_confirm: true,
                          electron: "electron-99.0.0" });
    } else {
      setMarker(l.home, { version: "0.2.0", previous: null, pending_confirm: false,
                          electron: RUNTIME_EL });
    }
  });
  const lines = [];
  let exits = 0;
  await Launcher.startCore(l.h, 8960, r.spawn, ENV, { exec: r.exec, fs: fs, log: (m) => lines.push(m),
                                                exit: () => { exits += 1; } });
  assert.equal(exits, 0);
  const execs = r.calls.filter((c) => c.kind === "exec");
  assert.equal(execs.length, 2);
  assert.deepEqual(execs[1].args, [path.join(l.payload, "boot.py"), "server.al.install",
                                   "rollback", "--home", l.home]);
  assert.equal(execs[1].opts.windowsHide, true);
  // the rollback runs before run.ps1
  const iRoll = r.calls.indexOf(execs[1]);
  const iRun = r.calls.findIndex(isRunPs1);
  assert.ok(iRoll >= 0 && iRun > iRoll);
  assert.ok(lines.includes("update: rollback: 0.3.0 to 0.2.0"));
});

test("no rollback when nothing switched, a rollback moved the marker, or the marker is this client's", async (t) => {
  // not pending (a rollback's exit 10 whose relaunch failed): no second rollback
  const l = installed(tmp(t));
  const r = recorder(Launcher.EXIT_SWITCHED, "",
                     () => setMarker(l.home, { version: "0.3.0", electron: "electron-99.0.0" }));
  await Launcher.startCore(l.h, 0, r.spawn, ENV, { exec: r.exec, fs: fs, log: () => {}, exit: () => {} });
  assert.equal(r.calls.filter((c) => c.kind === "exec").length, 1);
  // exit 0: nothing to undo
  assert.equal(await Launcher.rollbackStuck(l.h, r.exec, ENV, fs, { code: 0, line: "" }), null);
  assert.equal(await Launcher.rollbackStuck(l.h, r.exec, ENV, fs, null), null);
  // the pending marker names this client's own version
  const l2 = installed(tmp(t), { version: "0.3.0", previous: "0.2.0", pending_confirm: true },
                      "0.3.0");
  const r2 = recorder(0);
  assert.equal(await Launcher.rollbackStuck(l2.h, r2.exec, ENV, fs,
                                      { code: Launcher.EXIT_SWITCHED, line: "" }), null);
  assert.equal(r2.calls.length, 0);
  // a checkout
  assert.equal(await Launcher.rollbackStuck("R", r2.exec, ENV, fs,
                                      { code: Launcher.EXIT_SWITCHED, line: "" }), null);
});

test("applyNow: a switch whose relaunch fails rolls back and restarts", async (t) => {
  const l = installed(tmp(t));
  const events = [];
  let n = 0;
  const r = recorder(Launcher.EXIT_SWITCHED, "", () => {
    n += 1;
    if (n === 1) {
      setMarker(l.home, { version: "0.3.0", previous: "0.2.0", pending_confirm: true,
                          electron: "electron-99.0.0" });
    } else if (n === 2) {
      setMarker(l.home, { version: "0.2.0", previous: null, pending_confirm: false,
                          electron: RUNTIME_EL });
    }
  });
  const word = await Launcher.applyNow(l.h, 8960, applyOpts(r, events, {
    check: () => Promise.resolve(false)
  }));
  assert.equal(word, "rolled-back");
  const execs = r.calls.filter((c) => c.kind === "exec");
  assert.ok(execs[1].args.includes("rollback"));
  assert.ok(r.calls.some(isRunPs1));
  assert.ok(!events.includes("exit"));
});

/* AUDIT-61-SPAWN-ERROR (audit 2026-12-03 P3-1): a spawn that fails after
   it returns (EACCES / ENOENT come as an "error" event on the child) must
   not become an uncaughtException that crashguard counts toward a
   relaunch loop; startCore's run.ps1 child logs one line instead.
   CLIENT-QUIT-STOP-SCRIPT: stopAll waits for its stop.ps1 -Detach run
   (spawnSync), so its failure is in the result; a spawn that throws was
   dropped without a line. */
test("a spawn error and a thrown spawn of run.ps1 or stop.ps1 each leave one log line", async () => {
  const EventEmitter = require("node:events");
  const kids = [];
  const fake = () => {
    const c = new EventEmitter();
    c.pid = 5;
    c.unref = () => {};
    kids.push(c);
    return c;
  };
  const lines = [];
  const log = (m) => { lines.push(m); };
  assert.equal(await Launcher.startCore("R", 8961, fake, ENV, { log: log }), 5);
  assert.equal(kids.length, 1);
  const err = Object.assign(new Error("spawn EACCES"), { code: "EACCES" });
  assert.doesNotThrow(() => kids[0].emit("error", err));
  assert.equal(await Launcher.startCore("R", 0, () => { throw err; }, ENV, { log: log }), 0);
  assert.deepEqual(lines.splice(0), ["run.ps1 did not start (EACCES)", "run.ps1 did not start (EACCES)"]);
  const stop = (spawnSync) => Launcher.stopAll("R", spawnSync, ENV, { fs: fs, log: log });
  assert.equal(stop(() => ({ pid: 0, status: null, error: err })), 0);
  assert.deepEqual(lines.splice(0), ["stop.ps1 did not start (EACCES)"]);
  assert.equal(stop(() => { throw new Error("no code"); }), 0);
  assert.deepEqual(lines.splice(0), ["stop.ps1 did not start (error)"]);
  // -Detach ran but could not start the real stop.ps1
  assert.equal(stop(() => ({ pid: 9, status: 1 })), 0);
  assert.deepEqual(lines.splice(0), ["stop.ps1 did not start (EXIT_1)"]);
  assert.equal(stop(() => ({ pid: 9, status: 0 })), 9);
  assert.deepEqual(lines, [], "a start leaves no line");
});

test("a real spawn of a missing PowerShell raises no uncaught error", async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "al-spawn-"));
  const env = { SystemRoot: path.join(tmp, "missing"), PATH: "p" };
  const lines = [];
  const log = (m) => { lines.push(m); };
  const uncaught = [];
  const spy = (e) => { uncaught.push(e); };
  process.on("uncaughtException", spy);
  try {
    await Launcher.startCore(tmp, 0, undefined, env, { log: log });
    Launcher.stopAll(tmp, undefined, env, { fs: fs, log: log });
    const end = Date.now() + 5000;
    while (lines.length < 2 && Date.now() < end) {
      await new Promise((r) => setTimeout(r, 20));
    }
  } finally {
    process.removeListener("uncaughtException", spy);
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  assert.deepEqual(uncaught, []);
  assert.equal(lines.length, 2, JSON.stringify(lines));
  assert.ok(lines.every((m) => /ENOENT/.test(m)), JSON.stringify(lines));
});
