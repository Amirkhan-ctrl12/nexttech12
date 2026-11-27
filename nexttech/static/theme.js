// Mavzuni sahifa chizilishidan oldin o'rnatadi (miltillashsiz). Tashqi fayl: CSP ichki skriptga ruxsat bermaydi.
(function () {
  var saved = null;
  try { saved = localStorage.getItem("nexttech.theme"); } catch (e) {}
  var dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.theme = saved === "light" || saved === "dark" ? saved : (dark || !window.matchMedia ? "dark" : "light");
})();
