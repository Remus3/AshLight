"use strict";
/* TRADE-LINKS-OPT-IN (decision 0017 amendment 2026-12-24): the "Show trade
   links" row of Settings, Appearance and tools (web/panels/tradelinks.js).
   Fake page and core: nothing runs, nothing is sent. */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const web = require("./_web.js");

const L = web.load("tradelinks.js");
const HTML = web.source("index.html", "ascii");
const SHEET = fs.readFileSync(path.join(__dirname, "..", "..", "docs", "design", "copy",
  "price.md"), "ascii").replace(/\s+/g, " ");

function page() {
  const ids = {};
  const node = (tag) => {
    const n = { tag, children: [], attrs: {}, on: {}, checked: false, disabled: false,
      textContent: "", parentNode: null };
    Object.defineProperty(n, "id", { get() { return n._id || ""; },
      set(v) { n._id = v; ids[v] = n; } });
    n.appendChild = (c) => { n.children.push(c); c.parentNode = n; return c; };
    n.setAttribute = (k, v) => { n.attrs[k] = String(v); };
    n.getAttribute = (k) => (k in n.attrs ? n.attrs[k] : null);
    n.removeAttribute = (k) => { delete n.attrs[k]; };
    n.addEventListener = (ev, f) => { (n.on[ev] = n.on[ev] || []).push(f); };
    n.fire = (ev) => (n.on[ev] || []).forEach((f) => f({ target: n }));
    return n;
  };
  const doc = { getElementById: (id) => ids[id] || null, createElement: node,
    createTextNode: (t) => Object.assign(node("#text"), { textContent: t }) };
  const block = node("div");
  const theme = node("p");
  theme.id = "theme-row";
  block.appendChild(theme);
  ["tab-news", "settings-said"].forEach((id) => { node("p").id = id; });
  return { doc, ids, block };
}

function core(on) {
  const c = { on, calls: [], fail: false, connects: [] };
  c.onConnect = (fn) => { c.connects.push(fn); };
  c.api = (method, p, body) => {
    c.calls.push([method, p, body]);
    if (c.fail) { return Promise.reject(new Error("HTTP 500")); }
    if (method === "POST") { c.on = body.trade_links; }
    return Promise.resolve({ trade_links: c.on });
  };
  return c;
}

const settle = () => new Promise((r) => setImmediate(r));

test("the row joins the Theme block, off and disabled until the core answers", async () => {
  const { doc, ids, block } = page();
  const c = core(false);
  L.wire(doc, c, {});
  const box = ids["trade-links-on"];
  assert.equal(ids["trade-links-row"].parentNode, block);
  assert.equal(box.type, "checkbox");
  assert.deepEqual([box.checked, box.disabled, c.calls.length], [false, true, 0]);
  const label = box.parentNode;
  assert.equal(label.attrs.for, "trade-links-on");
  assert.equal(label.children[1].textContent.trim(), L.T.label);
  box.attrs["aria-describedby"].split(" ").forEach((id) => assert.ok(ids[id], id));
  c.connects.forEach((fn) => fn());
  await settle();
  assert.deepEqual([box.checked, box.disabled], [false, false]);
  assert.deepEqual(c.calls, [["GET", "/api/trade-links", undefined]]);
});

test("the page has the block the row joins, inside Appearance and tools", () => {
  const tools = HTML.slice(HTML.indexOf('<section id="toolsbox"'));
  const row = tools.indexOf('id="theme-row"');
  assert.ok(row > 0 && row < tools.indexOf("</section>"));
  assert.ok(tools.lastIndexOf('<div class="rail-block">', row) > 0);
});

test("one click saves it and says so; a second one takes it back", async () => {
  const { doc, ids } = page();
  const c = core(false);
  L.wire(doc, c, {});
  c.connects[0]();
  await settle();
  const box = ids["trade-links-on"];
  for (const [want, words] of [[true, L.T.on], [false, L.T.off]]) {
    box.checked = want;
    box.fire("change");
    await settle();
    assert.equal(c.on, want);
    assert.equal(ids["trade-links-said"].textContent, words);
  }
  assert.deepEqual(c.calls.slice(1).map((x) => x[2]), [{ trade_links: true }, { trade_links: false }]);
});

test("a failed first read is said; the next good one clears it", async () => {
  const { doc, ids } = page();
  const c = core(true);
  c.fail = true;
  L.wire(doc, c, {});
  c.connects[0]();
  await settle();
  const box = ids["trade-links-on"];
  const said = ids["trade-links-said"];
  assert.deepEqual([box.disabled, said.textContent], [true, "Not loaded yet."]);
  c.fail = false;
  c.connects[0]();
  await settle();
  assert.deepEqual([box.checked, box.disabled, said.textContent], [true, false, ""]);
});

test("a failed save goes back to the saved choice and is said aloud", async () => {
  const { doc, ids } = page();
  const c = core(true);
  L.wire(doc, c, {});
  c.connects[0]();
  await settle();
  c.fail = true;
  const box = ids["trade-links-on"];
  box.checked = false;
  box.fire("change");
  await settle();
  assert.equal(box.checked, true);
  assert.equal(ids["trade-links-said"].textContent, "Not saved. Try again.");
  assert.equal(ids["tab-news"].textContent, "Not saved. Try again.");
});

test("a late read never undoes a click; an import is read again", async () => {
  const { doc, ids } = page();
  const c = core(false);
  let seen = null;
  const view = { MutationObserver: function (fn) { seen = fn; this.observe = () => {}; } };
  L.wire(doc, c, view);
  const box = ids["trade-links-on"];
  c.connects[0]();
  box.checked = true;
  box.fire("change");
  await settle();
  assert.equal(box.checked, true);
  c.on = false; // an imported backup had it off
  ids["settings-said"].textContent = "Imported 1 setting.";
  seen();
  await settle();
  assert.equal(box.checked, false);
  assert.equal(ids["trade-links-said"].textContent, "");
});

test("an answer that is not a choice changes nothing", () => {
  for (const bad of [null, undefined, {}, { trade_links: "yes" }, { trade_links: 1 }]) {
    assert.equal(L.choiceOf(bad), null);
  }
});

test("the copy sheet holds every string of the row", () => {
  Object.values(L.T).forEach((s) => assert.ok(SHEET.includes(s), s));
});
