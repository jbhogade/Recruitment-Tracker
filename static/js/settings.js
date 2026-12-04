// ==========================================================================
// File : static/js/settings.js
// What : Settings page only.
//        "Use the default theme in this browser": forgets the theme this
//        browser remembered, so the default theme from the settings is used.
// ==========================================================================

//-------------- Start Code for Reset theme button -----------------
(function () {
  "use strict";

  var button = document.querySelector("[data-reset-theme]");
  if (!button) { return; }

  button.hidden = false;                       // shown only when JavaScript works
  button.addEventListener("click", function () {
    try { localStorage.removeItem("rt_theme"); } catch (e) { /* storage blocked: nothing to forget */ }
    window.location.reload();                  // the page then starts with the default theme
  });
})();
//-------------- End of the code ------------------------------
