"use strict";
// Vitrina: qidiruv/saralash, savat (localStorage) va buyurtma berish.

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const CART_KEY = "nexttech.cart.v1";
const MAX_QTY = 20;

/* ---------- qidiruv, toifa, saralash ---------- */
(function catalog() {
  const grid = $("[data-grid]");
  if (!grid) return;
  const cards = $$("[data-card]", grid);
  const search = $("[data-search]");
  const sort = $("[data-sort]");
  const sortWrap = $("[data-sort-wrap]");
  const sortTrigger = $("[data-sort-trigger]");
  const sortMenu = $("[data-sort-menu]");
  const sortCurrent = $("[data-sort-current]");
  const sortOptions = $$("[data-sort-option]", sortWrap || document);
  const empty = $("[data-empty]");

  function closeSort() {
    if (!sortMenu || !sortTrigger) return;
    sortMenu.hidden = true;
    sortTrigger.setAttribute("aria-expanded", "false");
    sortWrap?.classList.remove("is-open");
  }
  sortTrigger?.addEventListener("click", () => {
    const opening = sortMenu.hidden;
    sortMenu.hidden = !opening;
    sortTrigger.setAttribute("aria-expanded", String(opening));
    sortWrap.classList.toggle("is-open", opening);
  });
  sortOptions.forEach((option) => option.addEventListener("click", () => {
    if (sort) sort.value = option.dataset.sortOption;
    if (sortCurrent) sortCurrent.textContent = $("span", option).textContent;
    sortOptions.forEach((item) => item.setAttribute("aria-selected", String(item === option)));
    closeSort();
    apply();
  }));
  document.addEventListener("click", (event) => {
    if (sortWrap && !sortWrap.contains(event.target)) closeSort();
  });
  sortTrigger?.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeSort();
  });
  const counter = $("[data-result-count]");
  const chips = $$(".chips .chip-btn[data-cat]");
  let category = "";
  const norm = (s) => s.toLowerCase().replace(/[‘’ʻʼ'`´]/g, "");

  function apply() {
    const words = norm(search?.value.trim() || "").split(/\s+/).filter(Boolean);
    let shown = 0;
    cards.forEach((card) => {
      const text = norm(card.dataset.text);
      const ok = (!category || card.dataset.cat === category) && words.every((w) => text.includes(w));
      card.hidden = !ok;
      if (ok) shown++;
    });
    const order = {
      new: (a, b) => a.dataset.order - b.dataset.order,
      cheap: (a, b) => a.dataset.price - b.dataset.price,
      expensive: (a, b) => b.dataset.price - a.dataset.price,
      name: (a, b) => a.dataset.name.localeCompare(b.dataset.name, "uz"),
    }[sort?.value || "new"];
    [...cards].sort(order).forEach((c) => grid.append(c));
    if (empty) empty.hidden = shown !== 0 || cards.length === 0;
    if (counter) counter.textContent = `${shown} ta mahsulot`;
  }

  search?.addEventListener("input", apply);
  sort?.addEventListener("change", apply);
  chips.forEach((chip) => chip.addEventListener("click", () => {
    category = chip.dataset.cat;
    chips.forEach((c) => { const on = c === chip; c.classList.toggle("is-on", on); c.setAttribute("aria-pressed", String(on)); });
    apply();
  }));
  $("[data-reset]")?.addEventListener("click", () => {
    if (search) search.value = "";
    if (sort) sort.value = "new";
    if (sortCurrent) sortCurrent.textContent = "Yangilari avval";
    sortOptions.forEach((item) => item.setAttribute("aria-selected", String(item.dataset.sortOption === "new")));
    closeSort();
    chips[0]?.click();
    apply();
  });
})();

/* ---------- savat ---------- */
const cart = (() => {
  let items = [];
  const read = () => {
    try {
      const raw = JSON.parse(localStorage.getItem(CART_KEY) || "[]");
      items = Array.isArray(raw) ? raw
        .map((i) => ({ id: Number(i.id), qty: Math.min(MAX_QTY, Math.max(1, Math.floor(Number(i.qty)))) }))
        .filter((i) => Number.isInteger(i.id) && i.id > 0 && Number.isFinite(i.qty)) : [];
    } catch (e) { items = []; }
  };
  const write = () => { try { localStorage.setItem(CART_KEY, JSON.stringify(items)); } catch (e) { /* xotira to'la yoki maxfiy rejim */ } };
  read();
  return {
    get items() { return items; },
    count: () => items.reduce((n, i) => n + i.qty, 0),
    reload: read,
    add(id, qty = 1) {
      const line = items.find((i) => i.id === id);
      if (line) line.qty = Math.min(MAX_QTY, line.qty + qty); else items.push({ id, qty: Math.min(MAX_QTY, qty) });
      write();
    },
    set(id, qty) {
      const line = items.find((i) => i.id === id);
      if (!line) return;
      line.qty = Math.min(MAX_QTY, Math.max(1, qty));
      write();
    },
    remove(id) { items = items.filter((i) => i.id !== id); write(); },
    clear() { items = []; write(); },
  };
})();

const dlg = $("#cart");
const money = (cents) => {
  const t = (cents / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return "$" + (t.endsWith(".00") ? t.slice(0, -3) : t);
};
const csrf = () => $('meta[name="csrf-token"]')?.content || "";
let catalogData = new Map();

function updateBadge(bump) {
  const n = cart.count();
  $$("[data-cart-count]").forEach((b) => {
    b.textContent = n;
    b.hidden = n === 0;
    if (bump) { b.classList.remove("bump"); void b.offsetWidth; b.classList.add("bump"); }
  });
}

function view(name) {
  $$("[data-cart-view]", dlg).forEach((v) => { v.hidden = v.dataset.cartView !== name; });
}

function warn(text) {
  const el = $("[data-cart-warn]", dlg);
  el.textContent = text || "";
  el.hidden = !text;
}

async function renderCart() {
  const filled = $("[data-cart-filled]", dlg);
  const emptyBox = $("[data-cart-empty]", dlg);
  if (!cart.items.length) { filled.hidden = true; emptyBox.hidden = false; return; }
  let fresh = null;
  try {
    const res = await fetch(`/api/products?ids=${cart.items.map((i) => i.id).join(",")}`, { headers: { Accept: "application/json" } });
    if (res.ok) fresh = (await res.json()).products;
  } catch (e) { /* tarmoq yo'q: oxirgi ma'lumot bilan davom etamiz */ }
  if (fresh) {
    catalogData = new Map(fresh.map((p) => [p.id, p]));
    const gone = cart.items.filter((i) => !catalogData.has(i.id));
    gone.forEach((i) => cart.remove(i.id));
    warn(gone.length ? "Katalogdan olingan mahsulotlar savatdan chiqarildi." : "");
  }
  const lines = cart.items.filter((i) => catalogData.has(i.id));
  if (!lines.length) { filled.hidden = true; emptyBox.hidden = false; updateBadge(); return; }
  emptyBox.hidden = true; filled.hidden = false;

  const list = $("[data-cart-lines]", dlg);
  const tpl = $("#cart-line-tpl");
  list.replaceChildren();
  let total = 0;
  lines.forEach((line) => {
    const p = catalogData.get(line.id);
    total += p.cents * line.qty;
    const li = tpl.content.firstElementChild.cloneNode(true);
    $$("[data-line-link]", li).forEach((a) => { a.href = p.url; });
    $(".line-img img", li).src = p.image;
    $(".line-name", li).textContent = p.name;
    $(".line-price", li).textContent = p.price;
    $(".qty-val", li).textContent = line.qty;
    $(".line-sum", li).textContent = money(p.cents * line.qty);
    $("[data-dec]", li).setAttribute("aria-label", `${p.name}: kamaytirish`);
    $("[data-inc]", li).setAttribute("aria-label", `${p.name}: ko‘paytirish`);
    $("[data-remove]", li).setAttribute("aria-label", `${p.name}ni savatdan olib tashlash`);
    $("[data-dec]", li).disabled = line.qty <= 1;
    $("[data-inc]", li).disabled = line.qty >= MAX_QTY;
    $("[data-dec]", li).addEventListener("click", () => { cart.set(line.id, line.qty - 1); update(); });
    $("[data-inc]", li).addEventListener("click", () => { cart.set(line.id, line.qty + 1); update(); });
    $("[data-remove]", li).addEventListener("click", () => { cart.remove(line.id); update(); });
    list.append(li);
  });
  $("[data-cart-total]", dlg).textContent = money(total);
}

function update(bump) { updateBadge(bump); if (dlg?.open) renderCart(); }

function openCart() {
  if (!dlg) return;
  view("items");
  $("[data-checkout-error]", dlg).hidden = true;
  if (!dlg.open) dlg.showModal();
  renderCart();
}

$$("[data-cart-open]").forEach((b) => b.addEventListener("click", openCart));

// "Savatga" tugmalari (katalog kartalari va mahsulot sahifasi)
$$("[data-add]").forEach((btn) => btn.addEventListener("click", () => {
  const id = Number(btn.dataset.add);
  const picker = btn.hasAttribute("data-qty-source") ? Number($("[data-qval]")?.textContent || 1) : 1;
  cart.add(id, picker);
  updateBadge(true);
  if (btn.hasAttribute("data-checkout-now")) { openCart(); return; }
  const label = $(".label", btn) || btn;
  const original = label.dataset.orig || label.textContent;
  label.dataset.orig = original;
  label.textContent = "Qo‘shildi";
  btn.classList.add("done");
  clearTimeout(btn._t);
  btn._t = setTimeout(() => { label.textContent = original; btn.classList.remove("done"); }, 1400);
}));

// Mahsulot sahifasidagi son tanlagich
(function qtyPicker() {
  const val = $("[data-qval]");
  if (!val) return;
  const set = (n) => { val.textContent = Math.min(MAX_QTY, Math.max(1, n)); };
  $("[data-qdec]")?.addEventListener("click", () => set(Number(val.textContent) - 1));
  $("[data-qinc]")?.addEventListener("click", () => set(Number(val.textContent) + 1));
})();

// Buyurtma berish
const form = $("[data-checkout]");
form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const err = $("[data-checkout-error]", form);
  const submit = $("[data-checkout-submit]", form);
  err.hidden = true;
  if (!form.reportValidity()) return;
  const fd = Object.fromEntries(new FormData(form));
  submit.disabled = true;
  submit.textContent = "Yuborilmoqda…";
  try {
    const res = await fetch("/api/checkout", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRFToken": csrf() },
      body: JSON.stringify({
        customer: fd.customer, phone: fd.phone, address: fd.address, note: fd.note, website: fd.website,
        items: cart.items.map(({ id, qty }) => ({ id, qty })),
      }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (data.missing) { data.missing.forEach((id) => cart.remove(id)); updateBadge(); renderCart(); }
      throw new Error(data.error || "Buyurtma yuborilmadi. Qayta urinib ko‘ring.");
    }
    cart.clear();
    form.reset();
    updateBadge();
    $("[data-done-number]", dlg).textContent = `№${data.order}`;
    $("[data-done-total]", dlg).textContent = data.total;
    view("done");
  } catch (e) {
    err.textContent = e.message;
    err.hidden = false;
  } finally {
    submit.disabled = false;
    submit.textContent = "Buyurtma berish";
  }
});

// Boshqa oynada savat o'zgarsa, shu oynada ham yangilanadi.
window.addEventListener("storage", (e) => { if (e.key === CART_KEY) { cart.reload(); update(); } });
updateBadge();
