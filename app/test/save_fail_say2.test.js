/* SAVE-FAIL-SAY-2: the failed-save lines of Stop reading, the log record
   switch and the overlay layout are also said through ALTabs.say. */
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const web = require("./_web.js");

const R = web.load("registry.js");
const DASH = web.load("status.js");

function node(id) {
  return {
    id, hidden: false, disabled: false, value: "", textContent: "", kids: [], listeners: {},
    options: [],
    setAttribute() {}, getAttribute() { return null; }, hasAttribute() { return false; },
    removeAttribute() {}, appendChild(c) { this.kids.push(c); return c; },
    replaceChildren() {}, focus() {}, select() {},
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
    fire(t) { (this.listeners[t] || []).forEach((f) => f({ type: t, preventDefault() {} })); }
  };
}

function page(file, say) {
  const els = {};
  const $ = (id) => { if (!els[id]) { els[id] = node(id); } return els[id]; };
  const host = {
    $, token: "t",
    api: () => Promise.reject(new Error("HTTP 500")),
    render() {}, getSnap: () => null, getLink: () => ({}), setText() {}, setPill() {},
    setLine() {}, onConnect() {}, onPush() {}, readLink: {}
  };
  const reg = R.create({ warn: (t) => { throw new Error(t); } });
  reg.host = host;
  const sandbox = {
    ALApp: reg, ALDash: DASH, console: { warn() {} },
    ALTabs: say ? { say } : undefined,
    document: { createElement: () => node("") }
  };
  sandbox.window = sandbox;
  vm.runInNewContext(web.source(file), sandbox, { filename: file });
  reg.start();
  return { $ };
}

const tick = () => new Promise((r) => setTimeout(r, 0));

test("a failed Stop reading says its line through ALTabs.say", async () => {
  const said = [];
  const p = page("panels/consent.js", (doc, text) => said.push(text));
  p.$("consent-no").fire("click");
  await tick();
  assert.equal(p.$("consent-said").textContent, "Your choice was not saved. Try again.");
  assert.deepEqual(said, ["Your choice was not saved. Try again."]);
});

test("a failed log record switch says its line through ALTabs.say", async () => {
  const said = [];
  const p = page("panels/consent.js", (doc, text) => said.push(text));
  p.$("ledger-allow").fire("click");
  await tick();
  assert.equal(p.$("ledger-said").textContent, "Your choice was not saved. Try again.");
  assert.deepEqual(said, ["Your choice was not saved. Try again."]);
});

test("a failed layout save says its line through ALTabs.say", async () => {
  const said = [];
  const p = page("panels/layout.js", (doc, text) => said.push(text));
  p.$("layout-form").fire("change");
  await tick();
  assert.equal(p.$("layout-status").textContent, "Not saved. Try again.");
  assert.deepEqual(said, ["Not saved. Try again."]);
});

test("without tabs the failed lines are still written", async () => {
  const p = page("panels/layout.js", null);
  p.$("layout-form").fire("change");
  await tick();
  assert.equal(p.$("layout-status").textContent, "Not saved. Try again.");
});
