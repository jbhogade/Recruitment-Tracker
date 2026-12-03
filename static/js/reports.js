// ==========================================================================
// File : static/js/reports.js
// What : Reports page only.
//        - the "From" and "To" date boxes are shown only when the period is "Custom dates"
//        - period and filter choices apply as soon as they change
//        - Print button (the page has its own print layout)
//        - closes the Export menu on outside click or Escape
// ==========================================================================

//-------------- Start Code for Reports page behaviour -----------------
(function () {
  "use strict";

  var form = document.getElementById("report-form");
  if (!form) { return; }

  var period = document.getElementById("r-period");
  var customBoxes = form.querySelectorAll("[data-custom-dates]");

  // Show the date boxes only for "Custom dates".
  function showDates() {
    customBoxes.forEach(function (box) { box.hidden = period.value !== "custom"; });
  }
  showDates();

  // Apply a choice as soon as it changes (custom dates are applied with the "Show report" button).
  form.querySelectorAll("select[data-autosubmit]").forEach(function (select) {
    select.addEventListener("change", function () {
      showDates();
      if (select !== period || period.value !== "custom") { if (form.requestSubmit) { form.requestSubmit(); } else { form.submit(); }   /* older browsers */ }
    });
  });

  // Keep the web address short: choices left on "All" are not sent.
  form.addEventListener("submit", function () {
    form.querySelectorAll("select, input[type='date']").forEach(function (field) {
      if (field.value === "" || (field.name === "period" && field.value === "all")) { field.disabled = true; }
      if (field.type === "date" && period.value !== "custom") { field.disabled = true; }
    });
  });

  // Print button
  document.querySelectorAll("[data-print]").forEach(function (button) {
    button.hidden = false;
    button.addEventListener("click", function () { window.print(); });
  });

  // Export menu: close on outside click / Escape
  var menus = document.querySelectorAll("details.menu");
  document.addEventListener("click", function (event) {
    menus.forEach(function (menu) { if (!menu.contains(event.target)) { menu.open = false; } });
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") { menus.forEach(function (menu) { menu.open = false; }); }
  });
})();
//-------------- End of the code ------------------------------
