"use strict";
/* B10-CLIENT-GROWTH: the smoke's companion-close part (app/parts/50-smoke-close.js). */
const test = require("node:test");
const assert = require("node:assert/strict");
const Close = require("../parts/50-smoke-close.js");

function fakeCtx(env, win, extra) {
  const logged = [];
  const ctx = Object.assign({ clientMode: true, selftest: false, env: env,
                              log: (m) => logged.push(m),
                              getClient: () => ({ window: () => win }) }, extra || {});
  return { ctx: ctx, logged: logged };
}

function fakeWin() {
  const w = { closed: 0, destroyed: false };
  w.isDestroyed = () => w.destroyed;
  w.close = () => { w.closed += 1; w.destroyed = true; };
  return w;
}

test("closeAfterS: only under the smoke, and only before its quit", () => {
  assert.equal(Close.closeAfterS({}), 0);
  assert.equal(Close.closeAfterS({ AL_OVERLAY_SMOKE_CLOSE_S: "5" }), 0);
  assert.equal(Close.closeAfterS({ AL_OVERLAY_SMOKE_S: "30" }), 0);
  assert.equal(Close.closeAfterS({ AL_OVERLAY_SMOKE_S: "30", AL_OVERLAY_SMOKE_CLOSE_S: "12" }), 12);
  assert.equal(Close.closeAfterS({ AL_OVERLAY_SMOKE_S: "10", AL_OVERLAY_SMOKE_CLOSE_S: "12" }), 0);
  assert.equal(Close.closeAfterS({ AL_OVERLAY_SMOKE_S: "30", AL_OVERLAY_SMOKE_CLOSE_S: "x" }), 0);
  assert.equal(Close.closeAfterS({ AL_OVERLAY_SMOKE_S: "30", AL_OVERLAY_SMOKE_CLOSE_S: "-1" }), 0);
  assert.equal(Close.closeAfterS(null), 0);
});

test("ready arms one timer that closes the companion as its X does", () => {
  const win = fakeWin();
  const f = fakeCtx({ AL_OVERLAY_SMOKE_S: "30", AL_OVERLAY_SMOKE_CLOSE_S: "12" }, win);
  const timers = [];
  Close.ready(f.ctx, { setTimeout: (fn, ms) => { timers.push({ fn, ms }); return {}; } });
  assert.equal(timers.length, 1);
  assert.equal(timers[0].ms, 12000);
  assert.equal(win.closed, 0);
  timers[0].fn();
  assert.equal(win.closed, 1);
  assert.deepEqual(f.logged, [Close.CLOSED_LINE]);
  assert.equal(Close.closeCompanion(f.ctx), false, "a closed window is not closed twice");
});

test("ready arms nothing in a normal start, the overlay-only smoke or the self-test", () => {
  const smoke = { AL_OVERLAY_SMOKE_S: "30", AL_OVERLAY_SMOKE_CLOSE_S: "12" };
  const cases = [
    fakeCtx({}, fakeWin()).ctx,
    fakeCtx(smoke, fakeWin(), { clientMode: false }).ctx,
    fakeCtx(smoke, fakeWin(), { selftest: true }).ctx,
    null
  ];
  for (const ctx of cases) {
    let armed = 0;
    assert.equal(Close.ready(ctx, { setTimeout: () => { armed += 1; return {}; } }), null);
    assert.equal(armed, 0);
  }
});

test("closeCompanion with no client or no window does nothing", () => {
  assert.equal(Close.closeCompanion({ getClient: () => null }), false);
  assert.equal(Close.closeCompanion({ getClient: () => ({ window: () => null }) }), false);
  assert.equal(Close.closeCompanion({}), false);
});
