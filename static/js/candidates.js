// ==========================================================================
// File : static/js/candidates.js
// What : Candidates page only.
//        1) Applies a filter as soon as a dropdown changes
//           (without JavaScript the "Apply" button still works).
//        2) Closes the Export / Template menus on outside click or Escape.
//        3) Actions menu at the end of every row: View details, Edit, Documents,
//           quick Interview Status / Final Status change, Delete.
// ==========================================================================

//-------------- Start Code for Auto-apply dropdown filters -----------------
(function () {
  "use strict";

  var form = document.getElementById("filter-form");
  if (!form) { return; }

  // Export / Template menus: only one open at a time, close on outside click or Escape.
  var menus = document.querySelectorAll("details.menu");
  menus.forEach(function (menu) {
    menu.addEventListener("toggle", function () {
      if (menu.open) { menus.forEach(function (other) { if (other !== menu) { other.open = false; } }); }
    });
  });
  document.addEventListener("click", function (event) {
    menus.forEach(function (menu) { if (!menu.contains(event.target)) { menu.open = false; } });
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") { menus.forEach(function (menu) { menu.open = false; }); }
  });

  // Every dropdown marked data-autosubmit sends the form when changed.
  form.querySelectorAll("select[data-autosubmit], input[type=date][data-autosubmit]").forEach(function (select) {
    select.addEventListener("change", function () { if (form.requestSubmit) { form.requestSubmit(); } else { form.submit(); }   /* older browsers */ });
  });

  // Keep the web address short: filters left on "All", an empty search and the default rows per page are not sent.
  form.addEventListener("submit", function () {
    form.querySelectorAll("select, input[type='search'], input[type='date']").forEach(function (field) {
      if (field.value === "" || field.value === field.getAttribute("data-default")) { field.disabled = true; }
    });
  });
})();
//-------------- End of the code ------------------------------


//-------------- Start Code for Actions menu on every row -----------------
(function () {
  "use strict";

  var menu = document.getElementById("row-menu");
  var statusForm = document.getElementById("row-status-form");
  var buttons = document.querySelectorAll("[data-row-actions]");
  if (!menu || !statusForm || !buttons.length) { return; }

  var SENTINEL = "987654321";          // stands for the Sr. No. in the addresses written by the page
  var current = null;                  // button of the row whose menu is open
  var openedAt = 0;                    // when it opened (a scroll that is still finishing must not close it)

  // JavaScript works: show the Actions buttons and hide the plain Edit / Delete links.
  buttons.forEach(function (button) {
    button.hidden = false;
    var fallback = button.parentNode.querySelector(".act-fallback");
    if (fallback) { fallback.hidden = true; }
  });

  function items() { return Array.prototype.slice.call(menu.querySelectorAll("a[href], button:not([disabled])")); }

  // Put the menu next to the button, inside the screen and never on top of the button itself:
  // below it if it fits, else above it, else beside it (to the left).
  function place(button) {
    var box = button.getBoundingClientRect();
    var width = menu.offsetWidth, height = menu.offsetHeight, gap = 4, margin = 8;
    var below = window.innerHeight - box.bottom - margin - gap, above = box.top - margin - gap;
    var left = Math.min(Math.max(box.right - width, margin), window.innerWidth - width - margin);
    var top;
    if (height <= below) { top = box.bottom + gap; }
    else if (height <= above) { top = box.top - height - gap; }
    else {                                                   // tall menu on a small screen: open to the left of the button
      left = Math.max(box.left - width - gap, margin);
      top = Math.min(Math.max(box.top + box.height / 2 - height / 2, margin), Math.max(window.innerHeight - height - margin, margin));
    }
    menu.style.left = left + "px";
    menu.style.top = top + "px";
  }

  function open(button) {
    var sr = button.getAttribute("data-sr");
    current = button;

    menu.querySelector("[data-menu-title]").textContent = button.getAttribute("data-name");
    var docs = parseInt(button.getAttribute("data-docs"), 10) || 0;
    menu.querySelector("[data-menu-docs]").textContent = docs ? "(" + docs + ")" : "";

    menu.querySelectorAll("[data-url]").forEach(function (link) {
      link.setAttribute("href", link.getAttribute("data-url").replace(SENTINEL, sr));
    });
    menu.querySelectorAll("[data-field]").forEach(function (choice) {     // tick the statuses the candidate has now
      var now = button.getAttribute(choice.getAttribute("data-field") === "interview_status" ? "data-interview" : "data-final");
      choice.setAttribute("aria-checked", choice.getAttribute("data-value") === now ? "true" : "false");
    });

    menu.hidden = false;
    openedAt = Date.now();
    button.setAttribute("aria-expanded", "true");
    place(button);
    items()[0].focus();
  }

  function close(giveFocusBack) {
    if (!current) { return; }
    menu.hidden = true;
    current.setAttribute("aria-expanded", "false");
    if (giveFocusBack) { current.focus(); }
    current = null;
  }

  buttons.forEach(function (button) {
    button.addEventListener("click", function (event) {
      event.stopPropagation();
      if (current === button) { close(true); } else { close(false); open(button); }
    });
  });

  // Choosing a status: send it (a normal form post, with the security token) and come back to this same list.
  menu.querySelectorAll("[data-field]").forEach(function (choice) {
    choice.addEventListener("click", function () {
      if (choice.getAttribute("aria-checked") === "true") { close(true); return; }   // already this status
      statusForm.action = statusForm.getAttribute("data-url").replace(SENTINEL, current.getAttribute("data-sr"));
      statusForm.elements.field.value = choice.getAttribute("data-field");
      statusForm.elements.value.value = choice.getAttribute("data-value");
      statusForm.submit();
    });
  });

  // Keyboard: arrows move, Escape closes. Outside click, scrolling and resizing also close the menu.
  menu.addEventListener("keydown", function (event) {
    var list = items(), position = list.indexOf(document.activeElement);
    if (event.key === "ArrowDown") { event.preventDefault(); list[(position + 1) % list.length].focus(); }
    else if (event.key === "ArrowUp") { event.preventDefault(); list[(position - 1 + list.length) % list.length].focus(); }
    else if (event.key === "Home") { event.preventDefault(); list[0].focus(); }
    else if (event.key === "End") { event.preventDefault(); list[list.length - 1].focus(); }
    else if (event.key === "Escape") { event.preventDefault(); close(true); }
    else if (event.key === "Tab") { close(false); }
  });
  document.addEventListener("click", function (event) { if (current && !menu.contains(event.target)) { close(false); } });
  window.addEventListener("resize", function () { close(false); });
  window.addEventListener("scroll", function (event) {
    if (!menu.contains(event.target) && Date.now() - openedAt > 250) { close(false); }
  }, true);
})();
//-------------- End of the code ------------------------------


//-------------- Start Code for Bulk actions (tick rows, select all on the page) -----------------
(function () {
  "use strict";

  var form = document.querySelector("[data-bulk-form]");
  if (!form) { return; }
  var all = form.querySelector("[data-bulk-all]");
  var boxes = Array.prototype.slice.call(form.querySelectorAll("[data-bulk-check]"));
  var count = form.querySelector("[data-bulk-count]");
  if (!boxes.length) { return; }

  // JavaScript works: show the "select all rows on this page" box in the heading.
  if (all) { all.hidden = false; }

  function refresh() {
    var ticked = boxes.filter(function (box) { return box.checked; });
    if (count) {
      count.textContent = ticked.length
        ? ticked.length + " selected"
        : "Tick rows to change them together";
    }
    if (all) {
      all.checked = ticked.length === boxes.length;
      all.indeterminate = ticked.length > 0 && ticked.length < boxes.length;
    }
  }

  boxes.forEach(function (box) { box.addEventListener("change", refresh); });
  if (all) {
    all.addEventListener("change", function () {
      boxes.forEach(function (box) { box.checked = all.checked; });
      refresh();
    });
  }

  // Choosing a status / delete with no row ticked: explain instead of sending an empty form.
  form.addEventListener("submit", function (event) {
    var ticked = boxes.filter(function (box) { return box.checked; });
    if (ticked.length) { return; }
    event.preventDefault();
    if (count) { count.textContent = "Tick at least one row first."; }
  });

  refresh();
})();
//-------------- End of the code ------------------------------
