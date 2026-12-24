"use strict";
/* LIVE-FILES-FIX (LIVE-FILTER-FIX, LIVE-FILTER-MERGE-FIX,
   TC-BUILDFILE-LIVE-FIX): the one display-only file that names the game's
   folders, and the panels that show it. */
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const web = require("./_web.js");
const R = web.load("registry.js");
const G = web.load("gamefolders.js");
const HTML = web.source("index.html", "ascii");

test("the exact sentences", () => {
  assert.equal(G.FILTER, "Move it via the game's filter folder button. No button? " +
    "My Games\\Path of Exile 2 in your Documents folder. No subfolder or onlinefilters.");
  assert.equal(G.BUILD, "Move it yourself: open your Documents folder, then " +
    "My Games\\Path of Exile 2\\BuildPlanner. Or upload the file on Grinding Gear Games' website.");
});

test("no claim nobody has checked, no fixed Documents path", () => {
  for (const s of [G.FILTER, G.BUILD]) {
    assert.match(s, /^[\x20-\x7e]+$/);
    assert.match(s, /your Documents folder/);
    assert.doesNotMatch(s, /[A-Z]:\\|%|OneDrive|reload|refresh|options|settings|menu|will (show|load|appear)/i);
  }
  assert.doesNotMatch(G.BUILD, /button/);
});

function page(file, wantId) {
  const els = {};
  const $ = (id) => (els[id] = els[id] || { textContent: "", addEventListener() {} });
  const reg = R.create({ warn: (t) => { throw new Error(t); } });
  reg.host = { $, token: "t", setLine(n, t) { n.textContent = t; } };
  const sandbox = { ALApp: reg, ALGameFolders: G, ALTc: {} };
  sandbox.window = sandbox;
  vm.runInNewContext(web.source(file), sandbox, { filename: file });
  reg.start();
  return els[wantId].textContent;
}

test("the filter page and the Build file page show their folder with no click", () => {
  assert.equal(page("filter.js", "filter-where"), G.FILTER);
  assert.equal(page("build.js", "buildfile-where"), G.BUILD);
  const filter = HTML.slice(HTML.indexOf('id="filter-more"'), HTML.indexOf('id="evalbox"'));
  assert.match(filter, /<p id="filter-where" class="row-meta"><\/p>/);
  const build = HTML.slice(HTML.indexOf('id="buildfile-more"'), HTML.indexOf('id="build-code-out"'));
  assert.match(build, /<p id="buildfile-where" class="row-meta"><\/p>/);
  assert.ok(HTML.includes('<script src="/web/gamefolders.js" defer></script>'));
});

test("every answer after a save points at the folder on the page", () => {
  const all = web.source("filter.js") + web.source("build.js") + web.source("filtermerge.js") + HTML;
  const shown = all.replace(/\/\*[\s\S]*?\*\//g, "").replace(/<!--[\s\S]*?-->/g, "");
  assert.doesNotMatch(shown, /game's (filter|planner) folder|browser's downloads/);
  assert.equal(web.load("filtermerge.js").savedText("a.filter"), "Sent a.filter to your downloads. " +
    "Your own filter is unchanged. Move the new file to the folder named below.");
});

test("without gamefolders.js the panels still attach every listener", () => {
  for (const [file, ids] of [["filter.js", ["filter-download", "filter-merge-file"]],
    ["build.js", ["build-paste", "link-offer", "link-yes", "link-no", "build-copy", "buildfile-save"]]]) {
    const heard = [];
    const $ = (id) => ({ addEventListener() { heard.push(id); } });
    const reg = R.create({ warn: (t) => { throw new Error(t); } });
    reg.host = { $, token: "t", setLine() { throw new Error("no words to set"); } };
    const sandbox = { ALApp: reg, ALTc: {} };
    sandbox.window = sandbox;
    vm.runInNewContext(web.source(file), sandbox, { filename: file });
    reg.start();
    assert.deepEqual([...new Set(heard)], ids, file);
  }
});
