# What changed (v2 "Liquid Glass")

## Findings in the original code
- No cart, search, filtering or product page existed (only a one-product phone-order form), although the README described customer accounts and e-mail codes that were not in the code. README/.env.example cleaned up accordingly.
- `SECRET_KEY` fell back to the guessable string `nexttechadmin` when the env var was missing (Windows CMD does not read `.env`), which would let anyone forge an admin session. Now: `.env` is read by the app; without a secret a random one is generated and stored in `instance/.secret_key`.
- No Content-Security-Policy; no honeypot; the order confirmation flashed at the top of the page while the user was scrolled at the catalog.
- SQLite without WAL / foreign keys / indexes; orders could only hold one product.
- CSS was two layered stylesheets overriding each other (dead rules). Replaced by one token-based theme system.
- `brand-loop.mp4` was referenced but missing, so the hero video 404'd. Now shown only if the file exists; otherwise the logo is used.
- Admin: only `<details>` lists, every setting a textarea, no order items/address, no filter, no way to change the password.

## Implemented
- Search, category chips, sort, empty state (client-side, instant).
- Product page `/p/<id>` with quantity, related products, Open Graph tags.
- Cart (localStorage) in a glass sheet: live prices from `/api/products`, server-side totals, multi-item orders stored in `order_items`.
- Dark/light themes, no flash on load, `prefers-reduced-motion` / `prefers-reduced-transparency` respected.
- Admin dashboard: stats, order filter + pagination, order items, product category, password change.
- Own small CSRF + rate limiter + security headers replace Flask-WTF and Flask-Limiter (two fewer dependencies). Rate limits are in-process memory, which matches the previous `memory://` setup and a single waitress process.
- `serve.py` (waitress), `db.py` (schema + non-destructive migrations), `security.py`.

## Removed / changed on purpose
- The floating gold dust particles were replaced by a slow CSS ambient background.
- `/buy/<id>` (single-product form) is replaced by the cart checkout `/api/checkout`.
- The Telegram button is hidden until a username is set (before, it opened the generic t.me page).
- The cart needs JavaScript (checkout is a JSON request).

## v3 — markazlashtirilgan rasmlar va minimal premium dizayn
- Rasm joylashuvi: yuklashda rasmdagi haqiqiy buyum topiladi va tanlangan nisbatda (1:1, 4:5, 3:4, 16:9) markazga joylanadi. Rasm qayerda joylashganidan qat’i nazar natija markazda chiqadi. Mavjud rasmlar bir martalik qayta markazlanadi.
- Admin: mahsulot formasiga «Rasm nisbati» tanlovi qo‘shildi. Nisbat o‘zgartirilsa, mavjud rasm ham qayta joylanadi.
- Brend videosi uchun joy ham xuddi shu markazlangan kadr (1:1) ichida.
- Dizayn: neon ranglar, ko‘k/oltin porlashlar va yaltiroq animatsiya olib tashlandi. Fon — ikki sekin siljiydigan neytral yorug‘lik va nozik donadorlik. Harakat `prefers-reduced-motion` da to‘xtaydi.
- Inline `style=` ishlatilmadi (CSP talabi); nisbat `data-ratio` atributi orqali beriladi.
- Yangi testlar: `tests/test_framing.py`.
