// Made by scripts/build-html-book.py from scripts/html-book-template.html. Do not edit.
(function () {
  function oldCopy(text) {
    var t = document.createElement("textarea"), ok = false;
    t.value = text; t.style.position = "fixed"; t.style.opacity = "0";
    document.body.appendChild(t); t.select();
    try { ok = document.execCommand("copy"); } catch (e) {}
    t.remove();
    return ok;
  }
  document.querySelectorAll("[data-copy]").forEach(function (b) {
    b.addEventListener("click", function () {
      var src = document.getElementById(b.dataset.copy), text = src.textContent;
      function say(ok) {
        b.textContent = ok ? "Copied" : "Selected";
        if (!ok) { var r = document.createRange(); r.selectNodeContents(src); var s = getSelection(); s.removeAllRanges(); s.addRange(r); }
        setTimeout(function () { b.textContent = "Copy"; }, 1800);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { say(true); }, function () { say(oldCopy(text)); });
      else say(oldCopy(text));
    });
  });
  // Inline math wider than its line scrolls on its own instead of pushing the page sideways.
  function fit() {
    document.querySelectorAll(".m mjx-container").forEach(function (m) {
      m.classList.remove("wide");
      var box = m.closest("p,li,td,th,figcaption,h1,h2,h3");
      if (box && m.getBoundingClientRect().width > box.clientWidth) m.classList.add("wide");
    });
  }
  // Deep links: copy the address of a heading, equation, figure, table or box.
  var said = document.getElementById("said"), hush;
  function say(t) { said.textContent = t; clearTimeout(hush); hush = setTimeout(function () { said.textContent = ""; }, 1800); }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a.lk");
    if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    var hash = a.getAttribute("href"), url = location.href.split("#")[0] + hash;
    function done() { history.replaceState(null, "", hash); say("Link copied"); }
    function follow() { if (oldCopy(url)) done(); else location.hash = hash; }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, follow);
    else follow();
  });
  // Arriving with a hash: open the block that holds it, scroll there, mark it for a moment.
  function arrive() {
    var t = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!t) return;
    for (var d = t.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
    t.scrollIntoView({behavior: "instant"});
    t.classList.remove("hit"); void t.offsetWidth; t.classList.add("hit");
    setTimeout(function () { t.classList.remove("hit"); }, 2700);
  }
  // Left and right arrow keys turn the page, unless the keys already mean something where the focus is.
  document.addEventListener("keydown", function (e) {
    var side = { ArrowLeft: "prev", ArrowRight: "next" }[e.key], t = e.target;
    if (!side || e.defaultPrevented || e.repeat || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    if (t.isContentEditable || (t.closest && t.closest("input,textarea,select,mjx-container,[role=menu],[role=dialog]"))) return;
    if (t !== document.body && t !== document.documentElement && t.scrollWidth > t.clientWidth && /auto|scroll/.test(getComputedStyle(t).overflowX)) return;
    if (window.visualViewport && visualViewport.scale > 1.01) return;
    var a = document.querySelector('.nx a[rel="' + side + '"]');
    if (a) { e.preventDefault(); location.href = a.href; }
  });
  addEventListener("hashchange", arrive);
  if (window.MathJax) window.MathJax.startup = { pageReady: function () { return MathJax.startup.defaultPageReady().then(function () { fit(); arrive(); }); } };
  arrive();
  var wait; addEventListener("resize", function () { clearTimeout(wait); wait = setTimeout(fit, 150); });
})();
