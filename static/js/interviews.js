// ==========================================================================
// File : static/js/interviews.js
// What : Interviews page only.
//        1) "Update" button opens / closes the small update form of ONE interview
//           (without JavaScript the forms simply stay open, so nothing is lost).
//        2) Filter dropdowns apply as soon as they change.
// ==========================================================================

//-------------- Start Code for Update forms and auto-apply filters -----------------
(function () {
  "use strict";

  // ---- Update forms: hidden until the button is pressed ----
  document.querySelectorAll("[data-iv-toggle]").forEach(function (button) {
    var form = document.getElementById(button.getAttribute("aria-controls"));
    if (!form) { return; }

    button.hidden = false;                  // button shown only when JavaScript works
    form.hidden = true;

    function setOpen(open) {
      form.hidden = !open;
      button.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) { form.querySelector("input:not([type=hidden]), select").focus(); } else { button.focus(); }
    }

    button.addEventListener("click", function () { setOpen(form.hidden); });
    form.querySelector("[data-iv-cancel]").addEventListener("click", function () { setOpen(false); });
    form.addEventListener("keydown", function (event) {
      if (event.key === "Escape") { setOpen(false); }
    });
  });

  // ---- Filters: apply when a dropdown changes ----
  var filterForm = document.getElementById("filter-form");
  if (filterForm) {
    filterForm.querySelectorAll("select[data-autosubmit]").forEach(function (select) {
      select.addEventListener("change", function () { if (filterForm.requestSubmit) { filterForm.requestSubmit(); } else { filterForm.submit(); }   /* older browsers */ });
    });
    // Keep the address short: filters left on "All" are not sent.
    filterForm.addEventListener("submit", function () {
      filterForm.querySelectorAll("select").forEach(function (select) {
        if (select.value === "") { select.disabled = true; }
      });
    });
  }
})();
//-------------- End of the code ------------------------------
