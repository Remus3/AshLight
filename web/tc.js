/* AshLight dashboard: pure view helpers for the build view (TC-VIEW), the
   item check (TC-EVAL-UI) and the graphics advisor (GFX-ADVISOR). UMD:
   CommonJS for node --test (app/test/tc_view.test.js), window.ALTc for the
   page. No DOM, no timers, no network. Item, gem and stat words come from
   the core; these helpers only pick, order and label them. */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALTc = api;
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /* PoB PlayerStat names shown as key stats, in this order. Others stay in
     Path of Building (the view is a summary, not a calculator). A fourth
     entry (TC-CALC-WHY, decision 0104) names the PoB breakdown the figure
     opens: "dps" or "ehp". */
  var KEY_STATS = [
    ["Life", "Life", ""], ["EnergyShield", "Energy shield", ""], ["Mana", "Mana", ""],
    ["Spirit", "Spirit", ""], ["TotalDPS", "Total DPS", "", "dps"],
    ["TotalEHP", "Effective health", "", "ehp"],
    ["CombinedDPS", "Combined DPS", "", "dps"], ["Armour", "Armour", ""],
    ["Evasion", "Evasion", ""], ["FireResist", "Fire resistance", "%"],
    ["ColdResist", "Cold resistance", "%"], ["LightningResist", "Lightning resistance", "%"],
    ["ChaosResist", "Chaos resistance", "%"], ["EffectiveMovementSpeedMod", "Movement speed", "x"]
  ];
  var GEAR_ORDER = ["Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots",
                    "Amulet", "Ring 1", "Ring 2", "Belt", "Flask 1", "Flask 2",
                    "Charm 1", "Charm 2", "Charm 3"];

  function num(n) {
    if (typeof n !== "number" || !isFinite(n)) { return null; }
    var r = Math.abs(n) >= 100 ? Math.round(n) : Math.round(n * 10) / 10;
    var parts = String(Math.abs(r)).split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return (r < 0 ? "-" : "") + parts.join(".");
  }

  /* Link-out only (decision 0009): poe2db and the PoE2 wiki pages by name.
     LINK_HOSTS names the hosts links() emits (OVL-LINKS-DOWNLOADS: the
     companion's config/link_hosts.json must hold them), plus github.com:
     REL-UPDATE-NOTICE-UI shows the snapshot's update.releases_url, which
     the core builds from config/public_repo.json (web/updates.js checks
     its host against this list). */
  var LINK_HOSTS = ["github.com", "poe2db.tw", "www.poe2wiki.net"];
  function links(name) {
    if (!name || typeof name !== "string") { return []; }
    var slug = encodeURIComponent(name.trim().replace(/ /g, "_"));
    return [{ label: "poe2db", href: "https://poe2db.tw/us/" + slug },
            { label: "wiki", href: "https://www.poe2wiki.net/wiki/" + slug }];
  }

  /* AUDIT-TREE-URL: a pasted build's tree URL is a link only on a known
     passive-tree host (or its subdomain): https, no user info, no port. */
  var TREE_HOSTS = ["pathofexile.com", "pathofexile2.com", "poe2db.tw", "maxroll.gg"];
  function safeTreeUrl(u) {
    if (typeof u !== "string") { return ""; }
    var m = /^https:\/\/([a-z0-9.-]+)(\/[^\s]*)?$/i.exec(u);
    if (!m) { return ""; }
    var host = m[1].toLowerCase();
    var ok = TREE_HOSTS.some(function (h) {
      return host === h || host.slice(-(h.length + 1)) === "." + h;
    });
    return ok ? u : "";
  }

  function plural(n, one, many) { return n + " " + (n === 1 ? one : many); }

  /* doc: GET /api/build; live: the state snapshot (or null). */
  function buildView(doc, live) {
    var b = doc && doc.loaded ? doc.build : null;
    if (!b) {
      return { loaded: false,
               empty: "No build yet. Paste a Path of Building code or character JSON below. " +
                      "It loads as soon as you paste, and it stays loaded when AshLight restarts." };
    }
    var cls = b.class_name || "Class unknown";
    var title = b.ascendancy ? cls + " - " + b.ascendancy : cls;
    var planned = (b.level === null || b.level === undefined) ? "level unknown" : "level " + b.level;
    var you = "";
    if (live && live.level !== null && live.level !== undefined) {
      you = "You are level " + live.level + (live.zone ? " in " + live.zone : "") + ".";
    } else if (live && live.zone) {
      you = "You are in " + live.zone + ".";
    }
    var stats = [];
    KEY_STATS.forEach(function (k) {
      var v = (b.stats || {})[k[0]];
      var t = num(v);
      if (t === null) { return; }
      var row = { label: k[1], value: k[2] === "x" ? t + "x" : t + k[2] };
      if (k[3]) { row.why = k[3]; }
      stats.push(row);
    });
    var gear = [];
    var slots = Object.keys(b.gear || {});
    slots.sort(function (x, y) {
      var a = GEAR_ORDER.indexOf(x), c = GEAR_ORDER.indexOf(y);
      return (a < 0 ? 99 : a) - (c < 0 ? 99 : c) || (x < y ? -1 : 1);
    });
    slots.forEach(function (slot) {
      var it = b.gear[slot] || {};
      var unique = String(it.rarity || "").toUpperCase() === "UNIQUE";
      gear.push({ slot: slot, name: it.name || it.base || "Unnamed item",
                  base: it.name && it.base ? it.base : "",
                  rarity: it.rarity ? it.rarity.charAt(0) + it.rarity.slice(1).toLowerCase() : "",
                  text: typeof it.text === "string" ? it.text : "",
                  links: unique ? links(it.name) : [] });
    });
    var skills = (b.skills || []).map(function (g, i) {
      var gems = (g.gems || []).map(function (m) {
        var bits = [];
        if (m.level !== null && m.level !== undefined) { bits.push("level " + m.level); }
        if (m.quality) { bits.push(m.quality + "% quality"); }
        if (m.enabled === false) { bits.push("off"); }
        return { name: m.name || "Unnamed gem", detail: bits.join(", "),
                 enabled: m.enabled !== false, links: links(m.name).slice(0, 1) };
      });
      var label = g.label || (gems.length ? gems[0].name : "Skill " + (i + 1));
      var main = b.main_skill_index === i + 1;
      return { label: label, main: main, enabled: g.enabled !== false,
               slot: g.slot || "", gems: gems };
    });
    var tree = null;
    if (b.tree) {
      var n = b.tree.node_count || 0;
      tree = { line: (b.tree.title || "Passive tree") + ": " + plural(n, "point", "points") +
                     " allocated" + (b.tree.tree_version ? " (tree " + b.tree.tree_version + ")" : ""),
               /* TC-TREE-URL: the core's version 7 link for the official
                  viewer wins over the URL PoB saved (PoB writes the older
                  format); both pass safeTreeUrl. */
               url: safeTreeUrl(doc.tree_url) || safeTreeUrl(b.tree.url),
               jewels: Object.keys(b.tree.jewels || {}).length };
    }
    /* BUILD-NUMBERS-TRUTH: the core says why a followed tree has no numbers;
       without that, the page's own "no stats saved" sentence stands */
    var statsNote = typeof doc.stats_note === "string" ? doc.stats_note : "";
    return { loaded: true, title: title, statsNote: statsNote, levelLine: "Planned at " + planned + ".", you: you,
             stats: stats, gear: gear, skills: skills, tree: tree,
             notes: typeof b.notes === "string" ? b.notes.trim() : "",
             code: doc.code || "" };
  }

  /* TC-LINK-RECOVER (F-117, decision 0013): the one web-data opt-in
     sentence. The Settings card (web/index.html, #webdata-sentence) and the
     link-recovery confirm both show exactly the core's text, so a player turns on
     only what they have read in full. */
  /* REL-UPDATE-NOTICE-UI (decisions 0013, 0065; ruling Q-21): the sentence
     names the daily update check and the automatic apply; ticking the
     Settings box beside it acknowledges this wording (web/panels/webdata.js
     sends the wording version as "ack"). */
  /* UX-WEBDATA-SENTENCE-TRUE (review 2026-11-28 P1-2): the core picks the
     sentence by copy kind (server/al/text/webdata.py) and GET / POST
     /api/web-data publish it as "sentence"; the page holds no copy, so the
     two cannot drift. optInSentence gives that text, or "" when the answer
     has none (nothing is shown then, never a guessed list). */
  function optInSentence(doc) {
    var s = doc && doc.sentence;
    return typeof s === "string" && s.trim() ? s : "";
  }
  /* The offer names the switch it turns on (floor audit L3), not only the link. */
  var LINK_OFFER = "Turn on web data and load this link";
  var LINK_CONFIRM = "Turn on web data";
  var LINK_CANCEL = "Not now";

  /* The paste box's answer for a POST /api/build-code result. `offer` is
     the recovery button's label, or "" when there is nothing to offer. */
  function pasteResult(status, body) {
    if (status === 200 && body && body.loaded) {
      var b = body.build || {};
      return { ok: true, offer: "", text: "Loaded: " + (b.class_name || "a build") +
               (b.level ? ", level " + b.level : "") + "." };
    }
    if (status === 422 && body && body.web_data === false) {
      return { ok: false, offer: LINK_OFFER,
               text: "Build links need web data, which is off. Use the button below to " +
               "turn it on, or paste the build code instead." };
    }
    var res = pasteFailure(status, body);
    res.offer = "";
    return res;
  }

  function pasteFailure(status, body) {
    if (status === 422) {
      var hosts = body && Array.isArray(body.hosts) && body.hosts.length
        ? body.hosts.filter(function (h) { return typeof h === "string"; }).join(" and ")
        : "pobb.in and pastebin";
      return { ok: false, text: "AshLight can't open that link. It opens links from " + hosts +
               " only. Or paste the build code instead." };
    }
    if (status === 502) {
      return { ok: false, text: "The build link isn't loading. Check your connection and " +
               "paste it again, or paste the build code." };
    }
    if (status === 413) {
      return { ok: false, text: "That is too long for a build code. Copy just the code and " +
               "paste it again." };
    }
    if (status === 400) {
      return { ok: false, text: "AshLight can't read that as a build. Copy the whole code " +
               "from Path of Building and paste it again. Your last build stays loaded." };
    }
    return { ok: false, text: "Not loaded. Try again." };
  }

  /* TC-LINK-RECOVER: two clicks for a link refused because web data is
     off. `post(path, body)` resolves to { status, body } (the page's fetch;
     a fake in tests). open() is the first click: it only returns the
     opt-in sentence to show and posts nothing. confirm() is the second
     click on that sentence: it saves the opt-in, then posts the same code
     once. Each step runs at most once; a failed opt-in save may be
     confirmed again, and nothing is loaded without it. */
  /* getSentence() returns the core's opt-in sentence (optInSentence of the
     last web-data answer); while it gives none, open() shows nothing and
     stays on the offer step, so the page can read the setting and try
     again. */
  function linkRecover(code, post, getSentence) {
    var step = "offer"; // offer -> confirm -> busy -> done
    function failed(text) { return { saved: false, web: null, result: { ok: false, offer: "", text: text } }; }
    return {
      step: function () { return step; },
      open: function () {
        if (step !== "offer") { return null; }
        var said = typeof getSentence === "function" ? getSentence() : "";
        if (typeof said !== "string" || !said.trim()) { return null; }
        step = "confirm";
        return { sentence: said, confirm: LINK_CONFIRM, cancel: LINK_CANCEL };
      },
      cancel: function () {
        if (step === "confirm") { step = "offer"; }
      },
      confirm: function () {
        if (step !== "confirm") { return null; }
        step = "busy";
        return Promise.resolve().then(function () {
          return post("/api/web-data", { enabled: true });
        }).then(function (r) {
          if (!r || r.status !== 200 || !r.body || r.body.web_data !== true) {
            step = "confirm";
            return failed("Web data is still off: the setting was not saved. Try again, " +
                          "or paste the build code instead.");
          }
          var web = r.body;
          return Promise.resolve().then(function () {
            return post("/api/build-code", { code: code });
          }).then(function (b) {
            step = "done";
            var res = pasteResult(b ? b.status : 0, b ? b.body : null);
            res.offer = ""; // the load is repeated once, never offered again
            return { saved: true, web: web, body: b ? b.body : null, result: res };
          }, function () {
            step = "done";
            return { saved: true, web: web, body: null, result: { ok: false, offer: "",
              text: "Web data is on now, but the link did not load. Can't reach AshLight - " +
                    "is it running?" } };
          });
        }, function () {
          step = "confirm";
          return failed("Web data is still off: can't reach AshLight - is it running?");
        });
      }
    };
  }

  var VERDICT_STATE = { upgrade: "done", sidegrade: "idle", downgrade: "idle",
                        risky: "blocked", waystone: "idle" };
  /* the core's mark tones (server/al/theorycraft/cardparts TONES) and its
     notes cap (NOTES_MAX) */
  var TONES = ["upgrade", "sidegrade", "downgrade", "risky", "note"];
  var NOTES_MAX = 4;

  /* MATH-POTENTIAL-UI: the item's score now against its score at the worst
     and best rolls of its ranged mods; "" when there is no spread to tell. */
  function rollsText(p) {
    if (!p || typeof p !== "object") { return ""; }
    var s = p.score, lo = p.worst, hi = p.best;
    if (num(s) === null || num(lo) === null || num(hi) === null || !(hi > lo)) { return ""; }
    var pct = typeof p.pct === "number" && isFinite(p.pct) ? p.pct : (s - lo) / (hi - lo) * 100;
    pct = Math.round(Math.min(100, Math.max(0, pct)));
    if (pct >= 100) { return "Rolls: worth " + num(s) + " points now, the best these rolls can be."; }
    return "Rolls: worth " + num(s) + " points now, " + num(lo) + " at the worst and " +
      num(hi) + " at the best, so " + pct + "% of the way up.";
  }

  /* CL-3: one compared slot's stat row on the Last item card, in the
     dashboard's full register: "<slot>: <stat> (<points>)". The points sit
     in brackets as in the itemcheck copy sheet ("(+35 points)"), so they
     never read as part of the mod; no points -> the stat alone. */
  function statRowText(slot, s) {
    var text = String((s && s.text) || "");
    var points = String((s && s.points) || "").trim();
    return (slot || "Slot") + ": " + text + (points ? " (" + points + ")" : "");
  }

  /* ev: the snapshot's eval (or null). clock: (ts) -> "14:05". */
  function evalView(ev, clock) {
    if (!ev || !ev.text) { return null; }
    var t = ev.text;
    var verdict = ev.ok ? String(ev.verdict || "") : "note";
    var word = { upgrade: "Upgrade", sidegrade: "Sidegrade", downgrade: "Downgrade" }[verdict] ||
               "Not checked";
    /* UX-REGRESSION-SWEEP: a not-checked item (no build) scored nothing, so
       it has no "not counted" note either */
    var unweighted = (ev.ok ? ev.unweighted || [] : []).filter(function (k) { return typeof k === "string"; });
    var labels = unweighted.map(function (k) { return k.replace(/#/g, "N"); }).join("; ");
    /* TC-DELTA: with Path of Building scoring, only mods with no number
       stay uncounted, and a hand weight would not change that */
    var pob = !!(ev.calc && ev.calc.source === "pob");
    /* MATH-WEIGHTS: weights Path of Building measured earlier for this
       build; a stat it has not measured yet is not counted */
    var cached = !!(ev.calc && ev.calc.source === "pob_cached");
    /* UTIL-WAYSTONE: a waystone has no slot to compare; the core's text
       says which mods are risky for the loaded build */
    var ws = ev.waystone && typeof ev.waystone === "object" ? ev.waystone : null;
    if (ws) {
      var risky = Array.isArray(ws.risky) && ws.risky.length > 0;
      /* "waystone" (nothing risky) keeps the default pill style on purpose */
      verdict = risky ? "risky" : "waystone";
      word = ws.unidentified ? "Unidentified" : (risky ? "Risky" : "No risky mods");
      unweighted = [];
    }
    /* TC-CARD-PARTS-WEB: the core's word and tone (state.eval_card_text,
       its card parts included) win when given, so a new card part needs no
       web edit; the local words above stay for a core without them */
    if (typeof t.word === "string" && t.word.trim()) { word = t.word.trim(); }
    if (typeof t.tone === "string" && TONES.indexOf(t.tone) >= 0 && t.tone) { verdict = t.tone; }
    return {
      verdict: verdict, state: VERDICT_STATE[verdict] || "pending", word: word,
      sentence: t.sentence || "", item: t.item || "",
      /* TC-CARD-PARTS-WEB: the card parts' extra lines (a build caveat,
         F-043), plain strings only, at most NOTES_MAX, in the core's order */
      notes: (Array.isArray(t.notes) ? t.notes : []).filter(function (s) {
        return typeof s === "string" && s.trim() !== "";
      }).slice(0, NOTES_MAX),
      when: typeof ev.at === "number" && clock ? "Checked at " + clock(ev.at) : "",
      comparisons: ev.ok ? (t.comparisons || []) : [],
      /* TC-DELTA: Path of Building DPS / EHP, or why the stat weights scored it */
      calc: typeof t.calc === "string" ? t.calc : "",
      rolls: ev.ok ? rollsText(ev.potential) : "",
      /* UTIL-WAYSTONE-REWARD: the core's reward sentence, waystones only */
      rewards: ws && typeof t.rewards === "string" ? t.rewards : "",
      unweighted: !unweighted.length ? ""
        : pob ? "Not counted (the mod has no number): " + labels + "."
        : cached ? "Not counted (Path of Building has not measured these for this build yet): " +
          labels + "."
        : "Not counted (no weight yet): " + labels + ". Add a weight under Stat weights (Build and items tab) to count them."
    };
  }

  /* The default weight of a stat key (keys compare case-insensitively, as
     the core's weights store does), or null for a stat the player added. */
  function defaultOf(defs, key) {
    var low = String(key).toLowerCase();
    var hit = Object.keys(defs).filter(function (k) { return k.toLowerCase() === low; })[0];
    return hit !== undefined && typeof defs[hit] === "number" ? defs[hit] : null;
  }

  /* GET /api/weights -> editable rows, sorted by stat name. TC-WEIGHTS-
     DELTA-UI: each row carries its default (def, null for an added stat)
     and changed (the core's `changed` names it); a default the player
     blanked out is a row too, with an empty weight, so it can be reset. */
  function weightRows(doc) {
    var w = (doc && doc.weights) || {};
    var defs = (doc && doc.defaults && doc.defaults.weights) || {};
    var ch = (doc && doc.changed && doc.changed.weights) || {};
    var keys = Object.keys(w);
    Object.keys(ch).forEach(function (k) {
      if (ch[k] === null && !Object.prototype.hasOwnProperty.call(w, k) &&
          defaultOf(defs, k) !== null) { keys.push(k); }
    });
    return keys.sort(function (a, b) {
      var x = a.toLowerCase(), y = b.toLowerCase();
      return x < y ? -1 : (x > y ? 1 : 0);
    }).map(function (k) {
      var has = Object.prototype.hasOwnProperty.call(w, k);
      return { key: k, label: k.replace(/#/g, "N"), weight: has ? w[k] : "",
               def: defaultOf(defs, k),
               changed: Object.prototype.hasOwnProperty.call(ch, k) };
    });
  }

  /* The count line of the Stat weights page: weight rows and sidegrade
     parts that differ from the defaults. */
  function changedCount(doc) {
    var ch = (doc && doc.changed) || {};
    var n = Object.keys(ch.weights || {}).length + Object.keys(ch.sidegrade || {}).length;
    return n === 0 ? "Nothing changed from the defaults." : n + " changed from the defaults.";
  }

  /* One row back to its default: the form rows (key, value text) with that
     row's value set to the default, or dropped when the stat has none (an
     added stat). Every other row is kept as typed. */
  function resetRow(rows, defaults, key) {
    var d = defaultOf((defaults && defaults.weights) || {}, key);
    var out = [];
    rows.forEach(function (r) {
      if (r.key !== key) { out.push({ key: r.key, value: r.value }); return; }
      if (d !== null) { out.push({ key: r.key, value: String(d) }); }
    });
    return out;
  }

  /* A stat as the player types it ("+N% to Fire Resistance") to the core's
     key ("+#% to Fire Resistance"): a standalone N is the number. */
  function toKey(text) {
    return String(text || "").trim().replace(/(^|[^A-Za-z])N(?=[^A-Za-z]|$)/g, "$1#");
  }

  /* The weights document to PUT: rows (key, value text) plus the band. A
     blank or non-number weight drops that row. */
  function weightsDoc(rows, abs, pct) {
    var out = { weights: {}, sidegrade: {} };
    rows.forEach(function (r) {
      var k = toKey(r.key);
      var v = parseFloat(r.value);
      if (k && isFinite(v)) { out.weights[k] = v; }
    });
    var a = parseFloat(abs), p = parseFloat(pct);
    out.sidegrade.abs = isFinite(a) && a >= 0 ? a : 2;
    out.sidegrade.pct = isFinite(p) && p >= 0 ? p : 5;
    return out;
  }

  /* GET /api/gfx -> the advisor panel. */
  function gfxView(doc) {
    if (!doc) { return null; }
    var hw = doc.hardware || {};
    var lines = [];
    var cpu = hw.cpu || {};
    if (cpu.name) {
      var c = [];
      if (cpu.cores) { c.push(plural(cpu.cores, "core", "cores")); }
      if (cpu.threads) { c.push(plural(cpu.threads, "thread", "threads")); }
      lines.push({ label: "Processor", value: cpu.name + (c.length ? " (" + c.join(", ") + ")" : "") });
    }
    if (hw.gpu && hw.gpu.name) {
      lines.push({ label: "Graphics card", value: hw.gpu.name +
        (hw.gpu.vram_gb ? " (" + hw.gpu.vram_gb + " GB)" : " (video memory unknown)") });
    }
    if (hw.ram_gb) { lines.push({ label: "Memory", value: hw.ram_gb + " GB" }); }
    var d = hw.display;
    if (d && d.width) {
      lines.push({ label: "Screen", value: d.width + "x" + d.height +
        (d.refresh_hz ? " at " + d.refresh_hz + " Hz" : "") });
    }
    var adv = doc.advice || {};
    return { ok: !!doc.ok,
             error: doc.ok ? "" : (doc.error || "AshLight could not read this computer's hardware.") +
                    " These are safe middle settings.",
             hardware: lines, tierText: adv.tier_text || "",
             settings: adv.settings || [], warnings: adv.warnings || [] };
  }

  /* TC-BUILDFILE (decision 0034): what the .build download holds, from the
     core's `build_file` summary. `summary` is one plain line; `notes` names
     each part left out (the core's sentences, never guessed ids). */
  function buildFileView(doc) {
    var bf = doc && doc.loaded && doc.build_file;
    if (!bf || typeof bf.filename !== "string") {
      return { ready: false, filename: "", summary: "", notes: [] };
    }
    var parts = [];
    var n = function (k) { return typeof bf[k] === "number" ? bf[k] : 0; };
    if (n("passives")) { parts.push(plural(n("passives"), "passive", "passives")); }
    if (n("skills")) { parts.push(plural(n("skills"), "skill", "skills")); }
    if (n("slots")) { parts.push(plural(n("slots"), "gear slot", "gear slots")); }
    var notes = (Array.isArray(bf.notes) ? bf.notes : []).filter(function (s) {
      return typeof s === "string" && s;
    });
    return { ready: true, filename: bf.filename,
             summary: parts.length ? "Holds " + parts.join(", ") + "."
               : "Holds the build's name only.",
             notes: notes };
  }

  return { buildView: buildView, pasteResult: pasteResult, evalView: evalView,
           statRowText: statRowText,
           linkRecover: linkRecover, optInSentence: optInSentence,
           LINK_OFFER: LINK_OFFER, LINK_CONFIRM: LINK_CONFIRM, LINK_CANCEL: LINK_CANCEL,
           buildFileView: buildFileView,
           weightRows: weightRows, weightsDoc: weightsDoc, changedCount: changedCount,
           resetRow: resetRow, toKey: toKey, gfxView: gfxView,
           links: links, num: num, safeTreeUrl: safeTreeUrl,
           LINK_HOSTS: LINK_HOSTS.slice(), TREE_HOSTS: TREE_HOSTS.slice() };
}));
