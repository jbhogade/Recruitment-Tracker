// ==========================================================================
// File : static/js/masters.js
// What : Departments & Positions page only.
//        - "Manage" opens / closes the rename / merge / delete row of one name
//          (without JavaScript the rows simply stay open, so nothing is lost)
//        - asks "are you sure?" before merge and delete
//        - search box above each list (hides names that do not contain the typed text)
//        - Sort / Show choices apply as soon as they change
// ==========================================================================

//-------------- Start Code for Manage rows and confirmations -----------------
(function () {
  "use strict";

  // ---- Manage rows: closed until the button is pressed ----
  document.querySelectorAll("[data-master-toggle]").forEach(function (button) {
    var row = document.getElementById(button.getAttribute("aria-controls"));
    if (!row) { return; }

    button.hidden = false;                // the button is shown only when JavaScript works
    row.hidden = true;

    function setOpen(open) {
      row.hidden = !open;
      button.setAttribute("aria-expanded", open ? "true" : "false");
      button.textContent = open ? "Close" : "Manage";
      var first = row.querySelector("input[name=new]");          // a protected name has no rename box
      if (open && first) { first.focus(); }
    }

    button.addEventListener("click", function () { setOpen(row.hidden); });
    row.addEventListener("keydown", function (event) {
      if (event.key === "Escape") { setOpen(false); button.focus(); }
    });
  });

  // ---- Merge and delete: ask first ----
  document.addEventListener("submit", function (event) {
    var question = event.target.getAttribute && event.target.getAttribute("data-confirm");
    if (question && !window.confirm(question)) { event.preventDefault(); }
  });

  // ---- Search box above each list ----
  document.querySelectorAll("[data-master-search-box]").forEach(function (box) { box.hidden = false; });
  document.querySelectorAll("[data-master-search]").forEach(function (input) {
    input.addEventListener("input", function () {
      var needle = input.value.trim().toLowerCase();
      var body = input.closest("section").querySelector("tbody");
      body.querySelectorAll("tr:not([data-master-manage])[data-master-row]").forEach(function (row) {
        var show = !needle || row.querySelector("th").textContent.toLowerCase().indexOf(needle) !== -1;
        row.hidden = !show;
        var manage = row.nextElementSibling;                     // its Manage row follows it
        if (manage && manage.hasAttribute("data-master-manage")) { manage.hidden = !show || manage.hidden; }
      });
    });
  });

  // ---- Sort / Show: apply when changed ----
  var controls = document.getElementById("m-controls");
  if (controls) {
    controls.querySelectorAll("select[data-autosubmit]").forEach(function (select) {
      select.addEventListener("change", function () { if (controls.requestSubmit) { controls.requestSubmit(); } else { controls.submit(); }   /* older browsers */ });
    });
  }
})();
//-------------- End of the code ------------------------------
