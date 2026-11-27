# NEXTTECH

Flask + Jinja + SQLite asosidagi do‘kon. Mijozlar uchun katalog, qidiruv, mahsulot sahifasi, savat va buyurtma;
egasi uchun admin panel.

## Ishga tushirish

**Windows:** `run_windows.bat` ni ikki marta bosing (Python 3.11+ kerak). Sayt: http://127.0.0.1:8000
**Linux / macOS:** `./run.sh`

### Admin parolini yaratish (bir marta)
Windows: `set_admin_windows.bat`. Boshqa tizimlarda: `.venv/bin/python -m flask --app app set-admin`.
Admin panel manzili: `/necttech` (parol kamida 8 belgi). Parolni keyinchalik panelning
**Sozlamalar → Parolni almashtirish** bo‘limidan ham almashtirish mumkin.

### Sozlamalar (`.env`)
`.env.example` dan nusxa olib `.env` deb nomlang. Hammasi ixtiyoriy:

| Kalit | Ma’nosi |
|---|---|
| `NEXTTECH_SECRET` | Sessiya kaliti. Berilmasa, `instance/.secret_key` ichida avtomatik yaratiladi. |
| `NEXTTECH_HTTPS=1` | HTTPS ortida: xavfsiz cookie va HSTS. |
| `NEXTTECH_PROXY=1` | nginx/Cloudflare ortida: haqiqiy IP bo‘yicha urinish cheklovlari. |
| `NEXTTECH_DATA` | Baza va rasmlar uchun doimiy papka. |

`.env` va `instance/.secret_key` maxfiy: ularni ZIP, GitHub yoki skrinshotga qo‘shmang.

## Mijoz nima qila oladi
- Katalogda qidirish, toifa bo‘yicha filtrlash, narx/nom bo‘yicha saralash.
- Mahsulot sahifasi (`/p/<id>`), savatga qo‘shish, sonini o‘zgartirish.
- Savat brauzerda saqlanadi; narx va mavjudlik har safar serverdan qayta tekshiriladi, jami summa serverda hisoblanadi.
- Ism, telefon (va ixtiyoriy manzil/izoh) bilan buyurtma berish.
- **Bog‘lanish** oynasi: Telegram, telefon, do‘kon manzili (xarita).
- Qorong‘i / yorug‘ mavzu (qurilma sozlamasiga mos, tanlov eslab qolinadi).

## Admin panel (`/necttech`)
- Buyurtmalar: holat bo‘yicha filtr, tarkibi, mijoz telefoni/manzili/izohi, holatni o‘zgartirish.
- Mahsulotlar: qo‘shish, tahrirlash (toifa, narx, rasm), yashirish, o‘chirish.
- Do‘kon sozlamalari: nom, shior, sarlavha, tavsif, yetkazib berish, manzil, telefon, Telegram, logotip.
- **Telegram** tugmasi faqat username kiritilganda ko‘rinadi (`@` belgisiz, masalan `nexttech_support`).

## Ma’lumotlar
Hammasi `instance/shop.sqlite3` va `instance/media/` da. Yangilanishda eski jadvallar saqlanadi, yangi ustunlar
(`category`, `address`, `note`) va `order_items` jadvali avtomatik qo‘shiladi. Zaxira uchun `instance/` papkasini nusxalang.
Hostingda doimiy disk kerak. Flask server-rendered loyiha bo‘lgani uchun Netlify kabi statik hostingga joylanmaydi.

## Brend videosi (ixtiyoriy)
MP4 faylni `static/brand-loop.mp4` deb joylashtiring: bosh sahifadagi oynada ovozsiz, takrorlanadigan holda ko‘rinadi.
Fayl bo‘lmasa, logotip ko‘rsatiladi.

## Testlar
`python -m unittest discover -s tests -v`

## Ishlab chiqarishga chiqarish
`python serve.py` (waitress). `HOST` va `PORT` muhit o‘zgaruvchilari bilan sozlanadi (standart 127.0.0.1:8000).
Internetga chiqarishda nginx/Caddy orqali HTTPS qo‘ying va `NEXTTECH_HTTPS=1`, `NEXTTECH_PROXY=1` ni yoqing.
