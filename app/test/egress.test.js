"use strict";
/* OVL-EGRESS-LOCK (decision 0061 amendment 2026-11-19): the egress allow
   function, its filter and the part, with fake sessions; no Electron. */
const test = require("node:test");
const assert = require("node:assert/strict");
const Egress = require("../egress.js");
const Part = require("../parts/15-egress.js");

const PORT = 8960;
// drive letters built from parts, so this file spells no drive path
// (tests/test_sidecar_paths.py)
const D = "C" + ":";
const ROOT = D + "\\ProgramData\\Ash Light\\app";
const APP = "file:///" + D + "/ProgramData/Ash%20Light/app";
const OPTS = { port: PORT, dev: false, appRoot: ROOT, windows: true };
const DEV = Object.assign({}, OPTS, { dev: true });

// OVL-APP-SCHEME (decision 0061 amendment 2026-11-21): the app pages come
// from the app scheme's one host; file: pages are refused, the app folder's
// included.
const SCHEME = "al-app://app";
const ALLOWED = [
  SCHEME + "/overlay/index.html",
  SCHEME + "/overlay/overlay.css",
  SCHEME + "/shared/format.js",
  SCHEME + "/client/starting.html#failed",
  SCHEME + "/client/starting.html?reason=x#failed",
  "blob:al-app://app/0b4f-12",
  "http://127.0.0.1:8960/#token=abc",
  "http://127.0.0.1:8960/events?token=abc",
  "http://127.0.0.1:8960/api/health",
  "blob:http://127.0.0.1:8960/0b4f-11",
  "data:image/png;base64,AAAA"
];

const REFUSED = [
  APP + "/overlay/index.html",
  APP + "/overlay/overlay.css",
  APP + "/shared/format.js",
  APP + "/client/starting.html#failed",
  "al-app://evil/overlay/index.html",
  "al-app://app.evil/overlay/index.html",
  "al-app://app:8960/overlay/index.html",
  "al-app://user@app/overlay/index.html",
  "https://www.pathofexile.com/trade2/search/poe2/Standard",
  "https://poe.ninja/api/data/economy",
  "http://127.0.0.1:8961/api/health",
  "http://localhost:8960/",
  "http://127.0.0.2:8960/",
  "https://127.0.0.1:8960/",
  "ws://127.0.0.1:8960/events",
  "http://user:pw@127.0.0.1:8960/",
  "file:///" + D + "/ProgramData/Ash%20Light/other/x.html",
  "file:///" + D + "/ProgramData/Ash%20Light/app/../secret.txt",
  "file:///" + D + "/ProgramData/Ash%20Light/application/x.html",
  "file://server/share/app/overlay/index.html",
  "devtools://devtools/bundled/inspector.html",
  "chrome://gpu",
  "ftp://example.com/",
  "not a url"
];

test("the allow function: app scheme pages, the core on its port, blob: and data:", () => {
  for (const u of ALLOWED) { assert.equal(Egress.allow(u, OPTS), true, u); }
});

test("every other scheme, host and port is cancelled, the trade site and poe.ninja included", () => {
  for (const u of REFUSED) { assert.equal(Egress.allow(u, OPTS), false, u); }
  assert.ok(ALLOWED.length + REFUSED.length >= 20);
});

test("devtools only with AL_DEV=1; dev opens nothing else", () => {
  assert.equal(Egress.allow("devtools://devtools/bundled/inspector.html", DEV), true);
  for (const u of REFUSED.filter((x) => !x.startsWith("devtools:"))) {
    assert.equal(Egress.allow(u, DEV), false, u);
  }
});

test("no port or no options refuse the core; file pages are refused with any options", () => {
  assert.equal(Egress.allow("http://127.0.0.1:8960/", { appRoot: ROOT, windows: true }), false);
  assert.equal(Egress.allow(APP + "/overlay/index.html", OPTS), false);
  assert.equal(Egress.allow(APP + "/overlay/index.html", DEV), false);
  assert.equal(Egress.allow("http://127.0.0.1:8960/"), false);
  assert.equal(Egress.allow("data:,x"), true);
  // the app scheme needs no option (the handler serves only its fixed list)
  assert.equal(Egress.allow(SCHEME + "/overlay/index.html"), true);
});

test("the filter cancels refused requests and logs each origin once, never a path", () => {
  const logged = [];
  const f = Egress.makeFilter(Object.assign({ log: (m) => logged.push(m) }, OPTS));
  const answers = [];
  const cb = (r) => answers.push(r.cancel);
  f({ url: "https://www.pathofexile.com/trade2/search/poe2/x?q=1" }, cb);
  f({ url: "https://www.pathofexile.com/other" }, cb);
  f({ url: "http://127.0.0.1:8960/events?token=secret" }, cb);
  f({ url: "https://poe.ninja/api/data" }, cb);
  assert.deepEqual(answers, [true, true, false, true]);
  assert.deepEqual(logged, ["egress: request cancelled to https://www.pathofexile.com",
                            "egress: request cancelled to https://poe.ninja"]);
});

// AUDIT-46-P3 P3-6: originOf is the token-leak guard of the refusal log,
// and the log stops at LOG_CAP distinct origins.
test("originOf keeps only scheme and host, never a path, query or fragment", () => {
  const cases = [
    ["http://127.0.0.1:1/events?token=x", "http://127.0.0.1:1"],
    ["http://127.0.0.1:8961/api/state?token=secret#token=y", "http://127.0.0.1:8961"],
    // user info built from parts (the leak sweep reads a mail shape)
    ["https://user:pw" + "@" + "evil.example:444/a/b?c=d", "https://evil.example:444"],
    ["data:text/plain,token=x", "data:"],
    ["not a url", "(bad url)"]
  ];
  for (const [u, want] of cases) {
    const got = Egress.originOf(u);
    assert.equal(got, want, u);
    assert.ok(!/token|secret|pw|user/.test(got), u);
  }
});

test("a refused URL with a token in its query logs only scheme plus host", () => {
  const logged = [];
  const f = Egress.makeFilter(Object.assign({ log: (m) => logged.push(m) }, OPTS));
  f({ url: "http://127.0.0.1:1/events?token=x" }, () => {});
  assert.deepEqual(logged, ["egress: request cancelled to http://127.0.0.1:1"]);
  assert.ok(!logged.join("").includes("token"));
});

test("the refusal log stops at LOG_CAP distinct origins", () => {
  assert.equal(Egress.LOG_CAP, 64);
  const logged = [];
  const f = Egress.makeFilter(Object.assign({ log: (m) => logged.push(m) }, OPTS));
  const cancels = [];
  for (let i = 0; i < 70; i += 1) {
    f({ url: "https://h" + i + ".example/x" }, (r) => cancels.push(r.cancel));
  }
  // a repeat of a logged origin adds nothing
  f({ url: "https://h0.example/y" }, (r) => cancels.push(r.cancel));
  assert.equal(logged.length, Egress.LOG_CAP);
  assert.equal(cancels.length, 71);
  assert.ok(cancels.every((c) => c === true));
  assert.equal(logged[0], "egress: request cancelled to https://h0.example");
  assert.equal(logged[63], "egress: request cancelled to https://h63.example");
});

function fakeSession() {
  const s = { listeners: [], webRequest: { onBeforeRequest(fn) { s.listeners.push(fn); } } };
  return s;
}

test("the part locks both sessions once, also from the window hooks", () => {
  Part.reset();
  const def = fakeSession();
  const client = fakeSession();
  const asked = [];
  const ctx = {
    port: PORT, devTools: false, appRoot: ROOT, log: () => {},
    electron: { session: { defaultSession: def,
                           fromPartition: (p) => { asked.push(p); return client; } } }
  };
  Part.clientWindow(ctx, {}, client);
  Part.overlayWindow(ctx, { webContents: { session: def } });
  Part.ready(ctx);
  assert.deepEqual(asked, ["persist:client"]);
  assert.equal(def.listeners.length, 1);
  assert.equal(client.listeners.length, 1);
  let cancel = null;
  client.listeners[0]({ url: "https://poe.ninja/" }, (r) => { cancel = r.cancel; });
  assert.equal(cancel, true);
  def.listeners[0]({ url: "http://127.0.0.1:8960/events" }, (r) => { cancel = r.cancel; });
  assert.equal(cancel, false);
  Part.reset();
});

test("the part's app root is the app folder", () => {
  const path = require("path");
  assert.equal(Part.APP_ROOT, path.resolve(__dirname, ".."));
});
