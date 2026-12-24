"use strict";
/* UTIL-FILTER-MERGE (decision 0033): the dashboard half of the merge. */
const test = require("node:test");
const assert = require("node:assert/strict");
const web = require("./_web.js");
const m = web.load("filtermerge.js");

function env(reply) {
  const out = { told: [], saved: [], calls: [] };
  out.env = {
    token: "t0k",
    tell: (t) => out.told.push(t),
    save: (blob, name) => out.saved.push([blob, name]),
    fetch: (url, opts) => { out.calls.push([url, opts]); return reply(); }
  };
  return out;
}

function file(name, size, bytes) {
  return { name, size, arrayBuffer: () => Promise.resolve(bytes || new ArrayBuffer(4)) };
}

function response(status, body, disposition) {
  return Promise.resolve({
    ok: status === 200, status,
    headers: { get: (k) => (k === "Content-Disposition" ? disposition : null) },
    json: () => (body === undefined ? Promise.reject(new Error("no json")) : Promise.resolve(body)),
    blob: () => Promise.resolve("BLOB")
  });
}

test("a picked file is posted raw with the token, saved under the core's name", async () => {
  const buf = new ArrayBuffer(8);
  const e = env(() => response(200, undefined, 'attachment; filename="My Filter-ashlight.filter"'));
  await m.run(file("My Filter.filter", 8, buf), e.env);
  assert.equal(e.calls.length, 1);
  const [url, opts] = e.calls[0];
  assert.equal(url, "/api/filter-merge?name=My%20Filter.filter");
  assert.equal(opts.method, "POST");
  assert.equal(opts.body, buf);
  assert.deepEqual(opts.headers, { "X-AL-Token": "t0k", "Content-Type": "application/octet-stream" });
  assert.deepEqual(e.saved, [["BLOB", "My Filter-ashlight.filter"]]);
  assert.equal(e.told.at(-1), m.savedText("My Filter-ashlight.filter"));
  assert.match(e.told.at(-1), /unchanged/);
  /* no unverified claim about the game's own options (TC-FILTER-ONE-CONTROL) */
  assert.doesNotMatch(e.told.at(-1), /options/);
});

test("over 2 MB is refused in the browser, nothing sent", async () => {
  const e = env(() => { throw new Error("must not fetch"); });
  await m.run(file("big.filter", m.MAX_BYTES + 1), e.env);
  assert.equal(e.calls.length, 0);
  assert.equal(e.told.at(-1), m.TOO_BIG);
});

test("no file picked does nothing", async () => {
  const e = env(() => { throw new Error("must not fetch"); });
  await m.run(null, e.env);
  assert.deepEqual(e.told, []);
});

test("a refusal shows the core's plain words, else a retry line", async () => {
  const words = "That file is not a text file. Pick your own .filter file.";
  let e = env(() => response(400, { error: words, reason: "not_text" }));
  await m.run(file("x.png", 4), e.env);
  assert.equal(e.told.at(-1), words);
  assert.deepEqual(e.saved, []);
  e = env(() => response(500, undefined));
  await m.run(file("x.filter", 4), e.env);
  assert.equal(e.told.at(-1), m.FAILED);
  e = env(() => response(413, { error: "x" }));
  await m.run(file("x.filter", 4), e.env);
  assert.equal(e.told.at(-1), m.TOO_BIG);
});

test("a dead core says so", async () => {
  const e = env(() => Promise.reject(new TypeError("Failed to fetch")));
  await m.run(file("x.filter", 4), e.env);
  assert.equal(e.told.at(-1), m.OFFLINE);
});

test("one primary filter control: the file pick; the download is a link", () => {
  /* TC-FILTER-ONE-CONTROL (F-158) */
  const html = web.source("index.html", "ascii");
  // PLAY-TD-19D-ITEMS-GRID (review BG-10): the filter page is a plain div
  const start = html.indexOf('<div id="filter-more"');
  assert.ok(start >= 0);
  const fold = html.slice(start, html.indexOf("</section>", start));
  const controls = fold.match(/<(button|input|select|textarea)\b[^>]*>/g) || [];
  const primary = controls.filter((c) => !/class="link"/.test(c));
  assert.deepEqual(primary, ['<input id="filter-merge-file" type="file" accept=".filter,text/plain">']);
  const dl = controls.filter((c) => /id="filter-download"/.test(c));
  assert.equal(dl.length, 1);
  assert.match(dl[0], /type="button"/);
  assert.match(dl[0], /class="link"/);
  assert.doesNotMatch(fold, /class="secondary"/);
  /* the download sits in a small line, the merge is said once */
  assert.match(fold, /<p class="muted small">[^<]*<button id="filter-download"/);
  assert.equal((fold.match(/Pick your filter file/g) || []).length, 1);
  assert.match(fold, /dated blocks at the top/);
});

test("the core's filter check sentence follows the saved line (UTIL-FILTER-CHECK)", async () => {
  const said = "AshLight checked your filter and changed nothing in it: 1 line it can't read (line 6).";
  const e = env(() => Promise.resolve({
    ok: true, status: 200,
    headers: { get: (k) => (k === "Content-Disposition" ? 'attachment; filename="a-ashlight.filter"'
      : k === m.CHECK_HEADER ? JSON.stringify({ said: said, grammar: [6] }) : null) },
    blob: () => Promise.resolve("BLOB")
  }));
  await m.run(file("a.filter", 4), e.env);
  assert.equal(e.told.at(-1), m.savedText("a-ashlight.filter") + " " + said);
  /* no header, bad JSON, markup or a newline: the saved line alone */
  assert.equal(m.checkText(null), "");
  assert.equal(m.checkText("{nope"), "");
  assert.equal(m.checkText(JSON.stringify({ said: "a\nb" })), "");
  assert.equal(m.checkText(JSON.stringify({ said: 5 })), "");
  assert.equal(m.checkText(JSON.stringify({ said: "x".repeat(1501) })), "");
  assert.equal(m.checkText(JSON.stringify({ said: "Caf" + String.fromCharCode(0xe9) })), "");
  const plain = env(() => response(200, undefined, 'attachment; filename="b-ashlight.filter"'));
  await m.run(file("b.filter", 4), plain.env);
  assert.equal(plain.told.at(-1), m.savedText("b-ashlight.filter"));
});

test("a long answer pages between words and drops none (FILTER-MERGE-PAGE-FIT)", () => {
  assert.deepEqual(m.pages("", "compact"), []);
  const short = m.savedText("My Filter-ashlight.filter") +
    " AshLight checked your filter and found nothing to report.";
  assert.deepEqual(m.pages(short, "compact"), [short]);
  const long = short + " word".repeat(150);
  for (const size of ["compact", "full"]) {
    const got = m.pages(long, size);
    assert.ok(got.length > 1, size);
    assert.equal(got.join(" "), long, size);
  }
  assert.ok(m.pages(long, "compact").length > m.pages(long, "full").length);
  /* a word wider than a line still leaves room for its rows */
  const wide = m.pages("W".repeat(70) + " " + "a ".repeat(200).trim(), "compact");
  assert.ok(wide[0].length < m.pages("a ".repeat(200).trim(), "compact")[0].length + 70);
});

test("file name: only the core's safe name, else a fallback", () => {
  assert.equal(m.fileName('attachment; filename="a b-ashlight.filter"'), "a b-ashlight.filter");
  assert.equal(m.fileName('attachment; filename="../x"'), "filter-ashlight.filter");
  assert.equal(m.fileName(null), "filter-ashlight.filter");
});
