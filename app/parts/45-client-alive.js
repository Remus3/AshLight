"use strict";
/* REL-CONFIRM-CLIENT (research 0066 F11b / G5, decisions 0005 and 0065
   amendments 2026-11-29, decision 0053 parts seam): the client heartbeat.

   ready (after every part has loaded and the windows exist), in a client
   start only (never the self-test or the overlay-only smoke):
   1. In an installed copy whose marker names another version than this
      client's own folder, the launcher's update step runs here when
      startCore did not (a core already answered): apply-staged --if-due
      counts the start and the client relaunches from the marker
      (app/client/launcher.js handOverAtReady); this process then exits
      and writes nothing.
   2. Otherwise <runtime>/client.alive ({"schema", "version", "pid", "at"};
      <home>/data in an installed copy) is written. The installer's
      confirm needs it naming the active version, besides the core's own
      health answer (server/al/install/switch.py confirm), so a new
      version whose client never gets this far is never confirmed.
   quit removes the file only while it still names this process.

   Reads and writes only AshLight's own files; nothing is sent, no process
   or window of the game is looked at, no key is registered. */

const fs = require("fs");
const path = require("path");

const ALIVE_FILE = "client.alive";
const SCHEMA = 1;

function ownVersion(ctx, Launcher) {
  let v = null;
  try { v = Launcher.ownVersion(ctx.repo, ctx.env); } catch (e) { v = null; }
  if (!v && ctx.app && typeof ctx.app.getVersion === "function") {
    try { v = ctx.app.getVersion(); } catch (e) { v = null; }
  }
  return typeof v === "string" && v ? v : null;
}

function alivePath(ctx) {
  return ctx && typeof ctx.runtimeDir === "string" && ctx.runtimeDir
    ? path.join(ctx.runtimeDir, ALIVE_FILE) : null;
}

/* The heartbeat document, or null when no version is known. */
function beat(version, pid, now) {
  if (!version) { return null; }
  return { schema: SCHEMA, version: version, pid: pid,
           at: new Date(now).toISOString().replace(/\.\d{3}Z$/, "Z") };
}

function ready(ctx, deps) {
  const d = deps || {};
  if (!ctx || ctx.clientMode !== true || ctx.selftest) { return; }
  const Launcher = d.launcher || require("../client/launcher.js");
  const f = d.fs || fs;
  const exit = d.exit || (() => { if (ctx.app && ctx.app.exit) { ctx.app.exit(0); } });
  if (Launcher.handOverAtReady(ctx.repo, { env: ctx.env, fs: f, log: ctx.log, exit: exit,
                                           exec: d.exec, spawn: d.spawn })) {
    return;
  }
  const file = alivePath(ctx);
  const doc = beat(ownVersion(ctx, Launcher), d.pid || process.pid,
                   d.now ? d.now() : Date.now());
  if (!file || !doc) { return; }
  try {
    f.mkdirSync(path.dirname(file), { recursive: true });
    const tmp = file + ".tmp";
    f.writeFileSync(tmp, JSON.stringify(doc) + "\n", { encoding: "ascii" });
    f.renameSync(tmp, file);
  } catch (e) {
    if (typeof ctx.log === "function") { ctx.log("client heartbeat not written"); }
  }
}

function quit(ctx, deps) {
  const d = deps || {};
  const f = d.fs || fs;
  const file = alivePath(ctx);
  if (!file) { return; }
  try {
    const doc = JSON.parse(String(f.readFileSync(file, "ascii")));
    if (doc && doc.pid === (d.pid || process.pid)) { f.unlinkSync(file); }
  } catch (e) { /* missing or not ours: left alone */ }
}

module.exports = { ready, quit, ALIVE_FILE, beat };
