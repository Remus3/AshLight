/* AshLight dashboard: where the player puts a file AshLight made for the
   game (LIVE-FILES-FIX; decisions 0031, 0033, 0034). Words only: AshLight
   never opens, reads or writes these folders and never offers one to a save
   dialog. This is the one source file that may name them
   (tests/test_audit_buildfile.py holds it to plain text). The panels show
   the sentences with setLine.
   Sources: research 0022 section 1 (the filter folder, the game's own
   folder button, no subfolder, not onlinefilters), 0018 section 3 (the
   planner folder), 0039 GGG-GAME (the website upload). The Documents
   folder can be moved (ruling s83 R1), so no full path is shown. Keep FILTER
   to 3 lines at 1024x700 (about 135 characters): a 4th leaves the card. */
(function (root, factory) {
  "use strict";
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.ALGameFolders = api;
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  return {
    FILTER: "Move it via the game's filter folder button. " +
      "No button? My Games\\Path of Exile 2 in your Documents folder. " +
      "No subfolder or onlinefilters.",
    BUILD: "Move it yourself: open your Documents folder, then " +
      "My Games\\Path of Exile 2\\BuildPlanner. " +
      "Or upload the file on Grinding Gear Games' website."
  };
}));
