// Search by name (or #number), filter by type, and count card clicks. The page works without this script.
(function () {
  "use strict";
  var form = document.querySelector(".find");
  var input = document.getElementById("q");
  var items = Array.prototype.slice.call(document.querySelectorAll(".item"));
  var none = document.querySelector(".none");
  var chips = document.querySelector(".chips");
  var category = "";

  function fold(s) {
    return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  }

  function apply() {
    var raw = input.value.trim().replace(/^(#|n[ºo°]?)\s*/i, "");
    var number = /^\d+$/.test(raw) ? raw : null;
    var words = fold(raw);
    var shown = 0;
    var exact = null;
    items.forEach(function (li) {
      var okCategory = !category || li.dataset.category === category;
      var okQuery = !raw || (number ? li.dataset.n.indexOf(number) === 0 : fold(li.dataset.q).indexOf(words) !== -1);
      var visible = okCategory && okQuery;
      li.hidden = !visible;
      li.classList.toggle("hit", Boolean(number) && li.dataset.n === number);
      if (visible) shown++;
      if (number && li.dataset.n === number) exact = li;
    });
    if (none) none.hidden = shown > 0 || items.length === 0;
    return exact;
  }

  if (form && input) {
    input.addEventListener("input", apply);
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var exact = apply();
      if (exact) {
        exact.scrollIntoView({ block: "center", behavior: "smooth" });
        exact.querySelector("a").focus({ preventScroll: true });
      }
    });
  }

  // Counts a click on a card: only the card's number goes to this same site (Caddy logs it, without the IP).
  var list = document.querySelector(".list");
  if (list && navigator.sendBeacon) {
    list.addEventListener("click", function (e) {
      var li = e.target.closest(".item");
      if (li && e.target.closest("a")) navigator.sendBeacon("/c/" + li.dataset.n);
    });
  }

  if (chips) {
    chips.hidden = false;
    chips.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b) return;
      category = b.dataset.category;
      chips.querySelectorAll("button").forEach(function (x) {
        x.setAttribute("aria-pressed", String(x === b));
      });
      apply();
    });
  }
})();
