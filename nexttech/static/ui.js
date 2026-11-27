"use strict";
// Umumiy interfeys: mavzu, oynalar, admin tasdiqlashlari.

const themeBtn = document.querySelector("[data-theme-toggle]");
const root = document.documentElement;
function syncThemeBtn() {
  themeBtn?.setAttribute("aria-pressed", String(root.dataset.theme === "light"));
  themeBtn?.setAttribute("aria-label", root.dataset.theme === "light" ? "Qorong‘i mavzuga o‘tish" : "Yorug‘ mavzuga o‘tish");
  document.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.removeAttribute("media"));
  const color = root.dataset.theme === "light" ? "#e8ebf1" : "#07080c";
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", color);
}
themeBtn?.addEventListener("click", () => {
  root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
  try { localStorage.setItem("nexttech.theme", root.dataset.theme); } catch (e) { /* maxfiy rejim */ }
  syncThemeBtn();
});
syncThemeBtn();

// Oynalar: [data-dialog-open="id"], [data-dialog-close], fon bosilganda yopiladi.
window.openDialog = (id) => {
  const d = document.getElementById(id);
  if (d && !d.open) d.showModal();
  return d;
};
document.addEventListener("click", (event) => {
  const opener = event.target.closest("[data-dialog-open]");
  if (opener) { openDialog(opener.dataset.dialogOpen); return; }
  if (event.target.closest("[data-dialog-close]")) { event.target.closest("dialog")?.close(); return; }
  if (event.target instanceof HTMLDialogElement && event.target.open) {
    const r = event.target.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) event.target.close();
  }
});

// Admin: o'chirishni tasdiqlash va rasm hajmini tekshirish.
document.querySelectorAll("form.delete").forEach((f) => {
  f.addEventListener("submit", (e) => {
    if (!window.confirm("Mahsulot katalogdan o‘chirilsinmi? Buyurtmalar tarixi saqlanadi.")) e.preventDefault();
  });
});
document.querySelectorAll('input[type="file"]').forEach((input) => {
  input.addEventListener("change", () => {
    if (input.files[0]?.size > 9 * 1024 * 1024) {
      input.value = "";
      window.alert("9 MB dan kichikroq rasm tanlang.");
    }
  });
});
