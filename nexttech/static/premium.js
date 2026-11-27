// NEXTTECH Premium Features
// Wishlist, Recently Viewed, Quick View, Search Autocomplete, PWA Install

"use strict";

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const STORAGE = {
  WISHLIST: "nexttech.wishlist.v1",
  RECENT: "nexttech.recent.v1",
  VIEWS: "nexttech.views.v1",
};
const MAX_RECENT = 12;

// ==================== WISHLIST ====================
const wishlist = (() => {
  let items = new Set();
  const read = () => {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE.WISHLIST) || "[]");
      items = new Set(Array.isArray(raw) ? raw.map(Number).filter(Number.isInteger) : []);
    } catch { items = new Set(); }
  };
  const write = () => {
    try { localStorage.setItem(STORAGE.WISHLIST, JSON.stringify([...items])); } catch {}
  };
  read();
  return {
    has: (id) => items.has(id),
    toggle: (id) => {
      if (items.has(id)) items.delete(id);
      else items.add(id);
      write();
      return items.has(id);
    },
    add: (id) => { items.add(id); write(); },
    remove: (id) => { items.delete(id); write(); },
    get all() { return [...items]; },
    count: () => items.size,
  };
})();

// ==================== RECENTLY VIEWED ====================
const recent = (() => {
  let items = [];
  const read = () => {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE.RECENT) || "[]");
      items = Array.isArray(raw) ? raw.map(Number).filter(Number.isInteger) : [];
    } catch { items = []; }
  };
  const write = () => {
    try { localStorage.setItem(STORAGE.RECENT, JSON.stringify(items.slice(0, MAX_RECENT))); } catch {}
  };
  read();
  return {
    add: (id) => {
      items = items.filter((i) => i !== id);
      items.unshift(id);
      if (items.length > MAX_RECENT) items.pop();
      write();
    },
    get all() { return items; },
    clear: () => { items = []; write(); },
  };
})();

// ==================== VIEW TRACKING ====================
const views = (() => {
  let data = {};
  const read = () => {
    try { data = JSON.parse(localStorage.getItem(STORAGE.VIEWS) || "{}"); } catch { data = {}; }
  };
  const write = () => {
    try { localStorage.setItem(STORAGE.VIEWS, JSON.stringify(data)); } catch {}
  };
  read();
  return {
    increment: (id) => {
      data[id] = (data[id] || 0) + 1;
      write();
    },
    get: (id) => data[id] || 0,
    top: (n = 5) => Object.entries(data).sort((a, b) => b[1] - a[1]).slice(0, n).map(([id]) => Number(id)),
  };
})();

// ==================== QUICK VIEW MODAL ====================
const quickView = (() => {
  let dlg = null, tpl = null, currentId = null;
  let catalogCache = new Map();

  async function ensureCache() {
    if (catalogCache.size) return;
    try {
      const res = await fetch("/api/products", { headers: { Accept: "application/json" } });
      if (res.ok) {
        const data = await res.json();
        catalogCache = new Map(data.products.map((p) => [p.id, p]));
      }
    } catch {}
  }

  function init() {
    dlg = $("#quick-view");
    tpl = $("#qv-tpl");
    if (!dlg || !tpl) return;

    // Close handlers
    $$("[data-qv-close]", dlg).forEach((b) => b.addEventListener("click", close));
    dlg.addEventListener("click", (e) => { if (e.target === dlg) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && dlg.open) close(); });

    // Delegate quick view triggers
    document.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-quick-view]");
      if (btn) open(Number(btn.dataset.quickView));
    });

    // Quantity picker in quick view
    dlg.addEventListener("click", (e) => {
      const dec = e.target.closest("[data-qv-dec]");
      const inc = e.target.closest("[data-qv-inc]");
      const val = $("#qv-qty");
      if (!val) return;
      let n = Number(val.textContent);
      if (dec) n = Math.max(1, n - 1);
      if (inc) n = Math.min(20, n + 1);
      val.textContent = n;
    });

    // Add to cart from quick view
    dlg.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-qv-add]");
      if (!btn) return;
      const qty = Number($("#qv-qty")?.textContent || 1);
      if (window.cart) window.cart.add(currentId, qty);
      if (window.updateBadge) window.updateBadge(true);
      showToast("Savatga qo'shildi");
      close();
    });

    // Wishlist toggle in quick view
    dlg.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-qv-wish]");
      if (!btn) return;
      const added = wishlist.toggle(currentId);
      btn.classList.toggle("is-on", added);
      btn.setAttribute("aria-pressed", String(added));
      btn.querySelector(".wish-label")?.textContent = added ? "Qo'shildi" : "Sevimlilar";
      showToast(added ? "Sevimlilarga qo'shildi" : "Sevimlilardan o'chirildi");
    });
  }

  async function open(id) {
    currentId = id;
    await ensureCache();
    const p = catalogCache.get(id);
    if (!p) return;

    // Update recent
    recent.add(id);
    views.increment(id);

    // Fill template
    const clone = tpl.content.firstElementChild.cloneNode(true);
    $$("[data-qv-link]", clone).forEach((a) => { a.href = p.url; });
    $(".qv-img img", clone).src = p.image;
    $(".qv-img img", clone).alt = p.name;
    $(".qv-name", clone).textContent = p.name;
    $(".qv-price", clone).textContent = p.price;
    $(".qv-desc", clone).textContent = p.description;
    if (p.category) {
      $(".qv-cat", clone).textContent = p.category;
      $(".qv-cat", clone).hidden = false;
    } else {
      $(".qv-cat", clone).hidden = true;
    }

    // Wishlist state
    const wishBtn = $("[data-qv-wish]", clone);
    const isWish = wishlist.has(id);
    wishBtn.classList.toggle("is-on", isWish);
    wishBtn.setAttribute("aria-pressed", String(isWish));
    wishBtn.querySelector(".wish-label").textContent = isWish ? "Qo'shildi" : "Sevimlilar";

    // Quantity reset
    $("#qv-qty", clone).textContent = 1;

    // Replace content
    const content = $(".qv-content", dlg);
    content.replaceChildren(clone);

    // Show dialog
    dlg.showModal();
    document.body.style.overflow = "hidden";
  }

  function close() {
    if (!dlg || !dlg.open) return;
    dlg.close();
    document.body.style.overflow = "";
    currentId = null;
  }

  return { init, open, close };
})();

// ==================== SEARCH AUTOCOMPLETE ====================
const searchAutocomplete = (() => {
  let input = null, list = null, catalogCache = new Map(), debounceTimer = null;
  let selectedIndex = -1;

  async function ensureCache() {
    if (catalogCache.size) return;
    try {
      const res = await fetch("/api/products", { headers: { Accept: "application/json" } });
      if (res.ok) {
        const data = await res.json();
        catalogCache = new Map(data.products.map((p) => [p.id, p]));
      }
    } catch {}
  }

  function init() {
    input = $("[data-search]");
    list = $("[data-search-suggest]");
    if (!input || !list) return;

    input.addEventListener("input", () => {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => showSuggestions(input.value.trim()), 120);
    });
    input.addEventListener("focus", () => {
      if (input.value.trim()) showSuggestions(input.value.trim());
    });
    document.addEventListener("click", (e) => {
      if (!input.contains(e.target) && !list.contains(e.target)) hide();
    });
    input.addEventListener("keydown", (e) => {
      const items = $$("[role=option]", list);
      if (!items.length) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        selectedIndex = Math.min(selectedIndex + 1, items.length - 1);
        highlight(items);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        selectedIndex = Math.max(selectedIndex - 1, -1);
        highlight(items);
      } else if (e.key === "Enter" && selectedIndex >= 0) {
        e.preventDefault();
        items[selectedIndex].click();
      } else if (e.key === "Escape") {
        hide();
      }
    });
  }

  function showSuggestions(query) {
    if (!query || query.length < 2) { hide(); return; }
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    const matches = [...catalogCache.values()]
      .filter((p) => words.every((w) => (p.name + " " + p.description + " " + (p.category || "")).toLowerCase().includes(w)))
      .slice(0, 6);

    if (!matches.length) { hide(); return; }

    list.innerHTML = matches
      .map((p) => `<button type="button" role="option" data-pid="${p.id}"><img src="${p.image}" alt="" width="40" height="40" style="border-radius:8px;object-fit:contain"><span><strong>${escapeHtml(p.name)}</strong><small>${p.price}</small></span></button>`)
      .join("");

    $$("button", list).forEach((btn) => {
      btn.addEventListener("click", () => {
        input.value = "";
        hide();
        window.location.href = btn.dataset.pid ? `/product/${btn.dataset.pid}` : "#";
      });
    });

    list.hidden = false;
    selectedIndex = -1;
  }

  function highlight(items) {
    items.forEach((item, i) => item.setAttribute("aria-selected", String(i === selectedIndex)));
    if (selectedIndex >= 0) items[selectedIndex].scrollIntoView({ block: "nearest" });
  }

  function hide() {
    list.hidden = true;
    list.innerHTML = "";
    selectedIndex = -1;
  }

  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, (c) => ({ "&": "&", "<": "<", ">": ">", '"': """, "'": "'" }[c]));
  }

  return { init, ensureCache };
})();

// ==================== TOAST NOTIFICATIONS ====================
function showToast(message, type = "info") {
  let container = $("#toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "toast-container";
    container.style.cssText = "position:fixed;bottom:24px;right:24px;z-index:100;display:flex;flex-direction:column;gap:10px;pointer-events:none;";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.style.cssText = `
    pointer-events:auto;padding:14px 20px;border-radius:14px;font-weight:600;font-size:14px;
    box-shadow:0 16px 48px rgba(0,0,0,.35);backdrop-filter:blur(20px);animation:slideIn .3s cubic-bezier(.2,.85,.25,1);
    background:linear-gradient(145deg,rgba(255,255,255,.12),rgba(255,255,255,.04));border:1px solid rgba(255,255,255,.15);color:#f4f5f8;
  `;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.animation = "slideOut .25s ease forwards";
    setTimeout(() => toast.remove(), 250);
  }, 2800);
}

// ==================== PWA INSTALL PROMPT ====================
const pwaInstall = (() => {
  let deferredPrompt = null;
  let installed = false;

  function init() {
    // Check if already installed
    if (window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone) {
      installed = true;
      return;
    }

    window.addEventListener("beforeinstallprompt", (e) => {
      e.preventDefault();
      deferredPrompt = e;
      // Show install button after 30s or on specific pages
      setTimeout(() => showInstallButton(), 30000);
    });

    window.addEventListener("appinstalled", () => {
      installed = true;
      deferredPrompt = null;
      hideInstallButton();
    });

    // Register service worker
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }

  function showInstallButton() {
    if (installed || deferredPrompt === null || $("#pwa-install-btn")) return;
    const btn = document.createElement("button");
    btn.id = "pwa-install-btn";
    btn.className = "btn primary";
    btn.style.cssText = "position:fixed;bottom:90px;right:24px;z-index:90;box-shadow:0 12px 40px rgba(0,0,0,.3);";
    btn.innerHTML = `<svg class="ic" viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/></svg><span>O'rnatish</span>`;
    btn.addEventListener("click", async () => {
      if (!deferredPrompt) return;
      deferredPrompt.prompt();
      const { outcome } = await deferredPrompt.userChoice;
      if (outcome === "accepted") {
        installed = true;
        hideInstallButton();
      }
      deferredPrompt = null;
    });
    document.body.appendChild(btn);
  }

  function hideInstallButton() {
    const btn = $("#pwa-install-btn");
    if (btn) btn.remove();
  }

  return { init };
})();

// ==================== PRODUCT IMAGE GALLERY (for product page) ====================
const productGallery = (() => {
  let mainImg = null, thumbs = null, currentIndex = 0, images = [];

  function init() {
    mainImg = $(".detail-media .lens img");
    thumbs = $$(".gallery-thumb");
    if (!mainImg || !thumbs.length) return;

    images = thumbs.map((t) => t.dataset.full || t.querySelector("img")?.src).filter(Boolean);
    if (!images.length) images = [mainImg.src];

    thumbs.forEach((thumb, i) => {
      thumb.addEventListener("click", () => showImage(i));
      thumb.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showImage(i); }
      });
    });

    // Keyboard navigation
    document.addEventListener("keydown", (e) => {
      if (!mainImg) return;
      if (e.key === "ArrowLeft") showImage(currentIndex - 1);
      if (e.key === "ArrowRight") showImage(currentIndex + 1);
    });

    // Swipe support
    let startX = 0;
    mainImg.closest(".lens")?.addEventListener("touchstart", (e) => { startX = e.touches[0].clientX; }, { passive: true });
    mainImg.closest(".lens")?.addEventListener("touchend", (e) => {
      const dx = e.changedTouches[0].clientX - startX;
      if (Math.abs(dx) > 50) showImage(currentIndex + (dx > 0 ? -1 : 1));
    }, { passive: true });
  }

  function showImage(index) {
    if (index < 0) index = images.length - 1;
    if (index >= images.length) index = 0;
    currentIndex = index;
    mainImg.style.opacity = 0;
    setTimeout(() => {
      mainImg.src = images[index];
      mainImg.style.opacity = 1;
    }, 150);
    thumbs.forEach((t, i) => t.classList.toggle("active", i === index));
  }

  return { init };
})();

// ==================== THEME TOGGLE ENHANCEMENT ====================
const themeToggle = (() => {
  function init() {
    const btn = $("[data-theme-toggle]");
    if (!btn) return;

    // Sync with system
    const mediaQuery = window.matchMedia("(prefers-color-scheme: dark)");
    const updateAria = () => {
      const isDark = document.documentElement.dataset.theme === "dark" ||
        (!document.documentElement.dataset.theme && mediaQuery.matches);
      btn.setAttribute("aria-pressed", String(isDark));
    };
    updateAria();
    mediaQuery.addEventListener("change", updateAria);

    // Click handler (handled by ui.js, just enhance)
    btn.addEventListener("click", () => {
      updateAria();
      // Add ripple effect
      const ripple = document.createElement("span");
      ripple.style.cssText = "position:absolute;inset:0;border-radius:50%;background:currentColor;opacity:.3;animation:ripple .4s ease-out;pointer-events:none;";
      btn.appendChild(ripple);
      setTimeout(() => ripple.remove(), 400);
    });
  }

  return { init };
})();

// ==================== RIPPLE EFFECT FOR BUTTONS ====================
const rippleEffect = (() => {
  function init() {
    document.addEventListener("click", (e) => {
      const btn = e.target.closest(".btn, .icon-btn, .chip-btn, .contact-option");
      if (!btn) return;

      const rect = btn.getBoundingClientRect();
      const ripple = document.createElement("span");
      const size = Math.max(rect.width, rect.height);
      ripple.style.cssText = `
        position:absolute;width:${size}px;height:${size}px;border-radius:50%;
        left:${e.clientX - rect.left - size/2}px;top:${e.clientY - rect.top - size/2}px;
        background:currentColor;opacity:.25;animation:ripple .5s ease-out;pointer-events:none;
        transform:scale(0);
      `;
      btn.style.position = "relative";
      btn.style.overflow = "hidden";
      btn.appendChild(ripple);
      setTimeout(() => ripple.remove(), 500);
    });
  }
  return { init };
})();

// ==================== SMOOTH SCROLL ANCHOR OFFSET ====================
function initSmoothScroll() {
  document.querySelectorAll('a[href^="#"]').forEach((anchor) => {
    anchor.addEventListener("click", (e) => {
      const id = anchor.getAttribute("href").slice(1);
      const target = document.getElementById(id);
      if (target) {
        e.preventDefault();
        const nav = $(".nav");
        const offset = nav ? nav.offsetHeight + 16 : 0;
        const top = target.getBoundingClientRect().top + window.scrollY - offset;
        window.scrollTo({ top, behavior: "smooth" });
        target.focus({ preventScroll: true });
      }
    });
  });
}

// ==================== CART QUANTITY SYNC ACROSS PAGES ====================
function initCartSync() {
  // Listen for cart updates from other tabs
  window.addEventListener("storage", (e) => {
    if (e.key === "nexttech.cart.v1") {
      if (window.cart) window.cart.reload();
      if (window.updateBadge) window.updateBadge();
      if (window.renderCart && document.querySelector("dialog.cart[open]")) window.renderCart();
    }
  });
}

// ==================== INITIALIZATION ====================
document.addEventListener("DOMContentLoaded", () => {
  // Core features
  wishlist; // Initialize wishlist
  recent; // Initialize recent
  views; // Initialize views
  quickView.init();
  searchAutocomplete.init();
  searchAutocomplete.ensureCache();
  productGallery.init();
  themeToggle.init();
  rippleEffect.init();
  pwaInstall.init();
  initSmoothScroll();
  initCartSync();

  // Update wishlist UI on load
  $$("[data-wish]").forEach((btn) => {
    const id = Number(btn.dataset.wish);
    const isWish = wishlist.has(id);
    btn.classList.toggle("is-on", isWish);
    btn.setAttribute("aria-pressed", String(isWish));
    btn.querySelector(".wish-label")?.textContent = isWish ? "Qo'shildi" : "Sevimlilar";
  });

  // Wishlist toggle handlers
  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-wish]");
    if (!btn) return;
    const id = Number(btn.dataset.wish);
    const added = wishlist.toggle(id);
    btn.classList.toggle("is-on", added);
    btn.setAttribute("aria-pressed", String(added));
    btn.querySelector(".wish-label")?.textContent = added ? "Qo'shildi" : "Sevimlilar";
    showToast(added ? "Sevimlilarga qo'shildi" : "Sevimlilardan o'chirildi");
  });

  // Track product views on product page
  const productId = document.body.dataset.productId;
  if (productId) {
    recent.add(Number(productId));
    views.increment(Number(productId));
  }

  // Enhanced cart button feedback
  $$("[data-add]").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.classList.add("pulse");
      setTimeout(() => btn.classList.remove("pulse"), 300);
    });
  });

  console.log("NEXTTECH Premium loaded");
});

// Export for global access
window.wishlist = wishlist;
window.recent = recent;
window.views = views;
window.quickView = quickView;
window.showToast = showToast;