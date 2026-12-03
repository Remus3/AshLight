/* UTIL-SAVED-SEARCHES (decision 0036 amendment 2026-12-02): the saved
   searches block of Settings > Appearance and tools (web/savedsearch.js)
   and its settings backup option (web/settingsio.js). The list reads once
   when wired; Save and Remove post to /api/saved-searches with the token;
   a string is copied only inside its Copy click; a link is an https anchor
   opened only by its click; nothing runs by itself. */
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const web = require("./_web.js");
const V = web.load("savedsearch.js");
const S = web.load("settingsio.js");
const SRC = web.source("savedsearch.js");
const CODE = SRC.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
const HTML = web.source("index.html");
const REPO = path.resolve(__dirname, "..", "..");
const STORE = fs.readFileSync(path.join(REPO, "server", "al", "savedsearches.py"), "utf8");
const SHEET = fs.readFileSync(path.join(REPO, "docs", "design", "copy", "savedsearch.md"), "utf8")
  .split(/\s+/).join(" ");

const FOCUSED = [];

function node(tag, id) {
  return {
    tag, id: id || "", hidden: false, disabled: false, value: "", checked: false,
    textContent: "", className: "", type: "", href: "", target: "", rel: "",
    attrs: {}, listeners: {}, children: [],
    focus() { FOCUSED.push(this); },
    get firstChild() { return this.children[0] || null; },
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { this.children.splice(this.children.indexOf(c), 1); return c; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    addEventListener(t, f) { this.listeners[t] = f; }
  };
}

const IDS = ["saved-list", "saved-said", "saved-add", "saved-kind", "saved-label",
  "saved-text", "saved-prev", "saved-next", "saved-count", "saved-pager"];

function fakeDoc() {
  const nodes = {};
  IDS.forEach((id) => { nodes[id] = node("x", id); });
  nodes["saved-kind"].value = "search";
  return { nodes, getElementById: (id) => nodes[id] || null,
    createElement: (tag) => node(tag), getSelection: () => null };
}

function rowsOf(n) {
  const out = [];
  for (let i = 1; i <= n; i += 1) {
    out.push({ id: "s" + i, kind: "search", label: "n" + i, text: "t" + i });
  }
  return out;
}

function fakeFetch(answers) {
  const calls = [];
  const fn = (url, opts) => {
    calls.push({ url, opts });
    const a = answers.length > 1 ? answers.shift() : answers[0];
    return Promise.resolve({ ok: a.status === 200, status: a.status,
      json: () => Promise.resolve(a.body) });
  };
  fn.calls = calls;
  return fn;
}

async function setup(entries, more, nav) {
  const doc = fakeDoc();
  const fetch = fakeFetch([{ status: 200, body: { entries } }].concat(more || []));
  const said = [];
  const tabs = { say: (d, text) => said.push(text) };
  const st = V.wire(doc, { fetch, token: "t0k", nav: nav || null, tabs });
  await st.ready;
  return { doc, n: doc.nodes, fetch, st, said };
}

function rowNodes(n) { return n["saved-list"].children; }
function button(li, word) { return li.children.find((c) => c.tag === "button" && c.textContent === word); }

test("the list reads once with the token and pages 5 rows", async () => {
  const { n, fetch } = await setup(rowsOf(7));
  assert.equal(fetch.calls.length, 1);
  assert.equal(fetch.calls[0].url, "/api/saved-searches");
  assert.equal(fetch.calls[0].opts.headers["X-AL-Token"], "t0k");
  assert.equal(fetch.calls[0].opts.method, undefined);
  assert.equal(rowNodes(n).length, 5);
  assert.equal(n["saved-pager"].hidden, false);
  assert.equal(n["saved-count"].textContent, "Page 1 of 2");
  assert.equal(n["saved-prev"].getAttribute("aria-disabled"), "true");
  n["saved-next"].listeners.click();
  assert.equal(rowNodes(n).length, 2);
  assert.equal(n["saved-next"].getAttribute("aria-disabled"), "true");
  assert.equal(n["saved-next"].disabled, false, "an end button keeps its focus");
  n["saved-next"].listeners.click(); // ignored at the end
  assert.equal(n["saved-count"].textContent, "Page 2 of 2");
});

test("no entry shows the empty line and no pager", async () => {
  const { n } = await setup([]);
  assert.equal(rowNodes(n).length, 1);
  assert.equal(rowNodes(n)[0].textContent, V.EMPTY);
  assert.equal(n["saved-pager"].hidden, true);
});

test("a search row copies only inside its click; a link row is an https anchor", async () => {
  const written = [];
  const nav = { clipboard: { writeText: (t) => { written.push(t); return Promise.resolve(); } } };
  const link = "https://www.pathofexile.com/trade2/search/poe2/Standard?q=a";
  const { n } = await setup([{ id: "s1", kind: "search", label: "rings", text: "ring life" },
    { id: "s2", kind: "link", label: "trade", text: link },
    { id: "s3", kind: "link", label: "bad", text: "javascript:alert(1)" }], [], nav);
  assert.deepEqual(written, []);
  const [s, l, bad] = rowNodes(n);
  await button(s, "Copy").listeners.click();
  await Promise.resolve();
  assert.deepEqual(written, ["ring life"]);
  assert.equal(n["saved-said"].textContent, V.COPIED);
  const a = l.children.find((c) => c.tag === "a");
  assert.equal(a.href, link);
  assert.equal(a.target, "_blank");
  assert.equal(a.rel, "noopener noreferrer");
  assert.equal(bad.children.find((c) => c.tag === "a"), undefined);
});

test("copy falls back to a selection sentence", async () => {
  const { n } = await setup(rowsOf(1), [], { clipboard: null });
  button(rowNodes(n)[0], "Copy").listeners.click();
  assert.equal(n["saved-said"].textContent, V.NO_COPY);
});

test("save posts the form with the token, clears it and repaints", async () => {
  const after = { status: 200, body: { entries: rowsOf(1), saved: true } };
  const { n, fetch } = await setup([], [after]);
  n["saved-label"].value = " n1 ";
  n["saved-text"].value = "t1";
  assert.equal(await n["saved-add"].listeners.click(), true);
  const call = fetch.calls[1];
  assert.equal(call.opts.method, "POST");
  assert.equal(call.opts.headers["X-AL-Token"], "t0k");
  assert.equal(call.opts.headers["Content-Type"], "application/json");
  assert.deepEqual(JSON.parse(call.opts.body), { op: "add", kind: "search", label: "n1", text: "t1" });
  assert.equal(n["saved-label"].value, "");
  assert.equal(n["saved-said"].textContent, V.SAVED);
  assert.equal(rowNodes(n).length, 1);
});

test("save says the core's sentence on a refusal and keeps the form", async () => {
  const refused = { status: 400, body: { error: "Only https links ..." } };
  const { n, said } = await setup([], [refused]);
  n["saved-kind"].value = "link";
  n["saved-label"].value = "x";
  n["saved-text"].value = "https://example.org/";
  assert.equal(await n["saved-add"].listeners.click(), false);
  assert.equal(n["saved-said"].textContent, "Only https links ...");
  assert.deepEqual(said, ["Only https links ..."], "a refusal is also said on the polite line");
  assert.equal(n["saved-text"].value, "https://example.org/");
});

test("an empty name or text is said and nothing is sent", async () => {
  const { n, fetch } = await setup([]);
  await n["saved-add"].listeners.click();
  assert.equal(n["saved-said"].textContent, V.NEED_LABEL);
  n["saved-label"].value = "x";
  await n["saved-add"].listeners.click();
  assert.equal(n["saved-said"].textContent, V.NEED_TEXT);
  assert.equal(fetch.calls.length, 1);
});

test("remove posts the id; an unsaved write says so; a full list disables Save", async () => {
  const after = { status: 200, body: { entries: rowsOf(19), saved: false } };
  const { n, fetch } = await setup(rowsOf(20), [after]);
  assert.equal(n["saved-add"].getAttribute("aria-disabled"), "true");
  assert.equal(n["saved-add"].textContent, "Full (20)");
  assert.equal(await n["saved-add"].listeners.click(), false);
  assert.equal(fetch.calls.length, 1, "a full list sends nothing");
  await button(rowNodes(n)[0], "Remove").listeners.click();
  assert.deepEqual(JSON.parse(fetch.calls[1].opts.body), { op: "remove", id: "s1" });
  assert.equal(n["saved-said"].textContent, V.NOT_YET);
  assert.equal(n["saved-add"].getAttribute("aria-disabled"), null);
});

test("after a Remove the focus lands on the next Remove, else the text field", async () => {
  const one = { status: 200, body: { entries: rowsOf(2).slice(1), saved: true } };
  const none = { status: 200, body: { entries: [], saved: true } };
  const { n } = await setup(rowsOf(2), [one, none]);
  FOCUSED.length = 0;
  await button(rowNodes(n)[0], "Remove").listeners.click();
  assert.equal(FOCUSED.length, 1);
  assert.equal(FOCUSED[0], button(rowNodes(n)[0], "Remove"));
  assert.equal(rowNodes(n)[0].children[0].textContent, "n2: ");
  await button(rowNodes(n)[0], "Remove").listeners.click();
  assert.equal(FOCUSED[1], n["saved-text"]);
});

test("the bounds match the store", () => {
  for (const [js, py] of [["MAX", "MAX_ENTRIES"], ["MAX_LABEL", "MAX_LABEL"],
    ["MAX_SEARCH", "MAX_SEARCH"], ["MAX_LINK", "MAX_LINK"]]) {
    assert.equal(V[js], Number(new RegExp("^" + py + " = (\\d+)", "m").exec(STORE)[1]), js);
  }
  assert.equal(S.MAX_SEARCHES, V.MAX);
  assert.match(HTML, /<input id="saved-label" type="text" maxlength="40"/);
  assert.match(HTML, /<input id="saved-text" type="text" maxlength="2000"/);
});

test("no timer, no clipboard read, text only through textContent", () => {
  assert.doesNotMatch(CODE, /setTimeout|setInterval|readText|innerHTML|insertAdjacentHTML/);
  assert.ok(HTML.indexOf('src="/web/savedsearch.js"') > HTML.indexOf('src="/web/settingsio.js"'));
  const tools = HTML.indexOf('id="toolsbox"');
  assert.ok(tools >= 0 && HTML.indexOf('id="saved-box"') > tools);
});

test("the backup holds saved searches only while ticked", async () => {
  assert.equal(S.exportUrl(false, false), "/api/settings-export");
  assert.equal(S.exportUrl(false, true), "/api/settings-export?searches=1");
  assert.equal(S.exportUrl(true, true), "/api/settings-export?notes=1&searches=1");
  const box = /<input id="settings-searches"[^>]*>/.exec(HTML);
  assert.ok(box && /type="checkbox"/.test(box[0]) && !/checked/.test(box[0]));
  const nodes = { "settings-export": node("b"), "settings-import-file": node("i"),
    "settings-said": node("p"), "settings-searches": node("c") };
  const doc = { activeElement: null, getElementById: (id) => nodes[id] || null };
  const urls = [];
  S.wire(doc, { token: "t", save: () => {},
    fetch: (url) => { urls.push(url); return Promise.resolve({ ok: false, status: 500 }); } });
  await nodes["settings-export"].listeners.click();
  nodes["settings-searches"].checked = true;
  await nodes["settings-export"].listeners.click();
  assert.deepEqual(urls, ["/api/settings-export", "/api/settings-export?searches=1"]);
});

test("export and import sentences for the saved searches", () => {
  assert.equal(S.searchesText(false, 0), "");
  assert.equal(S.searchesText(true, 0), S.SEARCHES_IN);
  assert.equal(S.searchesText(true, 2), S.SEARCHES_IN +
    " 2 saved searches didn't fit in the backup and stayed only on this computer.");
  const base = { applied: [], ignored: [], weights_applied: false };
  assert.equal(S.importedText(Object.assign({ searches_added: 2, searches_full: 1 }, base)),
    "No settings in that file were changed. Added 2 saved searches. Left out 1 saved " +
    "search: AshLight keeps at most 20.");
  assert.equal(S.importedText(Object.assign({ searches_added: 0, searches_full: 0 }, base)),
    "No settings in that file were changed. Your saved searches were already here.");
});

test("the copy sheet holds every dashboard string of the block", () => {
  const help = /<p id="saved-help"[^>]*>([\s\S]*?)<\/p>/.exec(HTML)[1].split(/\s+/).join(" ").trim();
  for (const s of [V.EMPTY, V.SAVED, V.REMOVED, V.NOT_YET, V.FAILED, V.COPIED, V.NO_COPY,
    V.NEED_LABEL, V.NEED_TEXT, help, S.SEARCHES_IN.trim(), "Saved searches",
    "Include my saved searches"]) {
    assert.ok(SHEET.includes(s), s);
  }
});
