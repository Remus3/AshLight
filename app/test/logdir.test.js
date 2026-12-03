"use strict";
/* REL-CLIENT-LOG-INSTALLED: overlay.log's folder comes from the one client
   resolver (app/client/home.js logDir). A Start Menu start of an installed
   copy has no AL_SIDECAR_ROOT, so its log lands in <home>/logs (decision
   0059: the home holds all of its state); a checkout keeps the sidecar
   Logs folder. Temp folders only; nothing starts. */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const Home = require("../client/home.js");

const APP = path.resolve(__dirname, "..");

function tmp(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "al-logpath-"));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return root;
}

test("an installed home with no AL_SIDECAR_ROOT logs under <home>/logs", (t) => {
  const home = path.join(tmp(t), "AshLight");
  const appDir = path.join(home, "app", "0.3.0", "app");
  fs.mkdirSync(appDir, { recursive: true });
  fs.writeFileSync(path.join(home, Home.MARKER_NAME), "{}");
  const h = Home.resolve(appDir, {}, fs);
  assert.equal(h.mode, "installed");
  assert.equal(Home.logDir(h, {}), path.join(home, "logs"));
  assert.equal(Home.LOGS_DIR, "logs");
  // AL_HOME names the home the same way
  const other = path.join(tmp(t), "Home");
  assert.equal(Home.logDir(Home.resolve(APP, { AL_HOME: other }, fs), {}), path.join(other, "logs"));
});

test("a checkout resolves the sidecar Logs folder, and none without a sidecar", (t) => {
  const side = path.join(tmp(t), "sc");
  const co = Home.resolve(APP, {}, fs);
  assert.equal(co.mode, "checkout");
  assert.equal(Home.logDir(co, { AL_SIDECAR_ROOT: side }), path.join(side, "Logs"));
  assert.equal(Home.logDir(co, { AL_SIDECAR_ROOT: '"' + side + '"' }), path.join(side, "Logs"));
  // unchanged: a checkout with no sidecar known opens no file (stderr only)
  assert.equal(Home.logDir(co, {}), null);
  assert.equal(Home.logDir(co, { AL_SIDECAR_ROOT: "  " }), null);
});

test("an explicit sidecar root still wins in an install, as in paths.py", (t) => {
  const base = tmp(t);
  const home = path.join(base, "Home");
  const side = path.join(base, "sc");
  const h = Home.resolve(APP, { AL_HOME: home }, fs);
  assert.equal(Home.logDir(h, { AL_SIDECAR_ROOT: side }), path.join(side, "Logs"));
});

test("main.js opens the log through Home.logDir only", () => {
  const main = fs.readFileSync(path.join(APP, "main.js"), "utf8");
  assert.match(main, /const dir = Home\.logDir\(HOME, process\.env\);\s*if \(dir\) \{ log\.open\(dir\); \}/);
  assert.ok(!/log\.open\(path\.join\(root, "Logs"\)\)/.test(main));
});
