"use strict";
/* B10-CLIENT-GROWTH (research 0077, decision 0002 amendment 2026-12-20,
   decision 0053 parts seam): the opt-in live overlay smoke's third shape,
   the client after its companion window was opened and closed.

   ready, in a client start under the bounded smoke only: when both
   AL_OVERLAY_SMOKE_S (the smoke's own quit, main.js) and
   AL_OVERLAY_SMOKE_CLOSE_S are set and the close comes first, one timer
   closes the companion window CLOSE_S seconds after the start, exactly as
   its X does (to the tray), so tests/test_overlay_smoke.py can measure
   B10 with the companion closed. A normal start (no smoke variable), the
   overlay-only smoke and the self-test arm nothing.

   Acts only on AshLight's own window; nothing is sent anywhere, no key is
   registered, no process or window of the game is looked at. */

const CLOSE_ENV = "AL_OVERLAY_SMOKE_CLOSE_S";
const SMOKE_ENV = "AL_OVERLAY_SMOKE_S";
const CLOSED_LINE = "smoke: companion closed";

/* Seconds after the start to close the companion, or 0 for none. */
function closeAfterS(env) {
  const e = env && typeof env === "object" ? env : {};
  const smoke = Number(e[SMOKE_ENV] || 0);
  const at = Number(e[CLOSE_ENV] || 0);
  if (!(isFinite(smoke) && smoke > 0 && isFinite(at) && at > 0 && at < smoke)) { return 0; }
  return at;
}

/* Close the companion as its X does; true when a window was closed. */
function closeCompanion(ctx) {
  const client = typeof ctx.getClient === "function" ? ctx.getClient() : null;
  const win = client && typeof client.window === "function" ? client.window() : null;
  if (!win || typeof win.isDestroyed !== "function" || win.isDestroyed()) { return false; }
  if (typeof ctx.log === "function") { ctx.log(CLOSED_LINE); }
  win.close();
  return true;
}

/* deps: {setTimeout} for tests. Returns the timer, or null when unarmed. */
function ready(ctx, deps) {
  const d = deps || {};
  if (!ctx || ctx.clientMode !== true || ctx.selftest) { return null; }
  const at = closeAfterS(ctx.env);
  if (!at) { return null; }
  const setT = d.setTimeout || setTimeout;
  const timer = setT(() => closeCompanion(ctx), at * 1000);
  if (timer && typeof timer.unref === "function") { timer.unref(); }
  return timer;
}

module.exports = { ready, closeAfterS, closeCompanion, CLOSE_ENV, SMOKE_ENV, CLOSED_LINE };
