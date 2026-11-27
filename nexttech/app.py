"""NEXTTECH do'koni — Flask + Jinja + SQLite."""
import os
import uuid
import warnings
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps
from pathlib import Path
from urllib.parse import urlencode

import click
from flask import (
    Flask, abort, flash, g, jsonify, redirect, render_template,
    request, send_from_directory, session, url_for,
)
from PIL import Image, ImageChops, ImageOps, UnidentifiedImageError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

import db as database
import security
from db import DEFAULTS

ROOT = Path(__file__).resolve().parent
security.load_dotenv(ROOT / ".env")
DATA = Path(os.environ.get("NEXTTECH_DATA", str(ROOT / "instance"))).resolve()
MEDIA = DATA / "media"
MEDIA.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "shop.sqlite3"

app = Flask(__name__)
app.config.update(
    SECRET_KEY=security.secret_key(DATA),
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("NEXTTECH_HTTPS") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
    JSON_AS_ASCII=False,
)
if os.environ.get("NEXTTECH_PROXY") == "1":  # nginx/Cloudflare ortida ishlaganda haqiqiy IP uchun
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
Image.MAX_IMAGE_PIXELS = 24_000_000
limiter = security.RateLimiter()

STATUSES = ("Yangi", "Tasdiqlandi", "Yetkazildi", "Bekor qilindi")
STATIC_IMAGES = {"logo.jpg", "lark-m2.jpg"}
SEED = (
    "LARK M2",
    "Juda kichik o‘lcham, kuchli signal va professional ovoz sifati. "
    "Mobilograf va blogerlar orasida mashhur model.",
    10000, "lark-m2.jpg",
)
MAX_LINES, MAX_QTY, PAGE_SIZE = 30, 20, 40


def db():
    return database.get(DB_PATH)


app.teardown_appcontext(database.close)

with app.app_context():
    database.init(db(), SEED)


@app.cli.command("set-admin")
@click.password_option(prompt="Yangi admin paroli")
def set_admin(password):
    """Birinchi admin parolini yarating yoki mavjudini almashtiring."""
    if len(password) < 8:
        raise click.ClickException("Kamida 8 belgili parol kiriting.")
    db().execute("INSERT OR REPLACE INTO admins VALUES (1,?)", (generate_password_hash(password),))
    db().commit()
    click.echo("Admin paroli saqlandi.")


# ---------- yordamchilar ----------
def settings():
    if "settings" not in g:
        g.settings = dict(db().execute("SELECT key,value FROM settings").fetchall())
    return g.settings


def image_url(name):
    if name in STATIC_IMAGES:
        return url_for("static", filename=name)
    return url_for("media", filename=name)


def static_v(filename):
    """Statik fayl manzili + o'zgarish vaqti: yangilanganda brauzer keshi eskirmaydi."""
    path = ROOT / "static" / filename
    version = int(path.stat().st_mtime) if path.exists() else 0
    return url_for("static", filename=filename, v=version)


def tel(value):
    return "+" + "".join(c for c in value if c in "0123456789")


@app.template_filter("money")
def money(cents):
    text = f"{cents / 100:,.2f}"
    return "$" + (text[:-3] if text.endswith(".00") else text)


@app.template_filter("local")
def local_time(value):
    """Bazada UTC saqlanadi; O'zbekiston vaqti (UTC+5) bilan ko'rsatiladi."""
    try:
        return (datetime.strptime(value, "%Y-%m-%d %H:%M:%S") + timedelta(hours=5)).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return value


@app.get("/media/<filename>")
def media(filename):
    return send_from_directory(MEDIA, filename, max_age=31536000)


@app.context_processor
def context():
    s = settings()
    return dict(
        s=s, image_url=image_url, static_v=static_v, tel=tel, statuses=STATUSES,
        csrf_token=security.csrf_token, is_admin=bool(session.get("admin")),
        has_video=(ROOT / "static" / "brand-loop.mp4").exists(),
        maps="https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": s["address"]}),
    )


@app.before_request
def csrf_guard():
    security.check_csrf()


app.after_request(security.apply_headers)


def protected(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin"), code=303)
        return view(*args, **kwargs)
    return wrapped


def field(key, minimum=1, maximum=200, label=None):
    value = request.form.get(key, "").strip()
    if not minimum <= len(value) <= maximum:
        abort(400, f"«{label or key}» maydonini tekshiring.")
    return value


def clean_phone(value, label="Telefon raqami"):
    value = (value or "").strip()
    digits = tel(value)[1:]
    if not 7 <= len(value) <= 25 or any(c not in "+0123456789 ()-" for c in value) \
            or not 7 <= len(digits) <= 15:
        abort(400, f"{label}ni tekshiring. Masalan: +998 90 123 45 67")
    return value


def price():
    try:
        v = Decimal(request.form.get("price", ""))
        if not v.is_finite() or not Decimal("0.01") <= v <= 10000000 or v != v.quantize(Decimal("0.01")):
            raise ValueError
        return int(v * 100)
    except (InvalidOperation, ValueError):
        abort(400, "Narxni dollarda kiriting. Masalan: 100.50")


RATIOS = {"1:1": (1, 1), "4:5": (4, 5), "3:4": (3, 4), "16:9": (16, 9)}
FRAME_LONG = 1400     # kanvasning uzun tomoni (px)
FRAME_FILL = 0.92     # tarkib kanvasning shu ulushini egallaydi, qolgan bo‘shliq ikki tomonga teng


def _flatten(img):
    """Rasmni RGB ga keltiradi; shaffof joylar oq fonga qo‘yiladi."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        base = Image.new("RGB", rgba.size, (255, 255, 255))
        base.paste(rgba, mask=rgba.getchannel("A"))
        return base
    return img.convert("RGB")


def frame_image(img, ratio):
    """Rasmdagi haqiqiy buyumni (fonni emas) topib, tanlangan nisbatda MARKAZGA joylaydi.

    Buyum rasmning qayerida bo‘lishidan qat’i nazar, natija doim markazda chiqadi.
    """
    rgb = _flatten(ImageOps.exif_transpose(img))
    w, h = rgb.size
    corners = [rgb.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    bg = tuple((sorted(c[i] for c in corners)[1] + sorted(c[i] for c in corners)[2]) // 2
               for i in range(3))
    mask = (ImageChops.difference(rgb, Image.new("RGB", rgb.size, bg))
            .convert("L").point(lambda v: 255 if v > 28 else 0))
    content = rgb.crop(mask.getbbox() or (0, 0, w, h))
    # Kanvas rangi = buyum atrofidagi haqiqiy fon rangi: shunda rasm chegarasi ko‘rinmaydi.
    cw0, ch0 = content.size
    edge = []
    for x in range(0, cw0, max(1, cw0 // 60)):
        edge += [content.getpixel((x, 0)), content.getpixel((x, ch0 - 1))]
    for y in range(0, ch0, max(1, ch0 // 60)):
        edge += [content.getpixel((0, y)), content.getpixel((cw0 - 1, y))]
    if edge:
        bg = tuple(sorted(c[i] for c in edge)[len(edge) // 2] for i in range(3))

    rw, rh = RATIOS[ratio]
    if rw >= rh:
        cw_, ch_ = FRAME_LONG, round(FRAME_LONG * rh / rw)
    else:
        ch_, cw_ = FRAME_LONG, round(FRAME_LONG * rw / rh)
    cw, ch = content.size
    scale = min(cw_ * FRAME_FILL / cw, ch_ * FRAME_FILL / ch, 2.2)
    nw, nh = max(1, round(cw * scale)), max(1, round(ch * scale))
    content = content.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (cw_, ch_), bg)
    canvas.paste(content, ((cw_ - nw) // 2, (ch_ - nh) // 2))
    return canvas


def save_frame(canvas):
    name = uuid.uuid4().hex + ".webp"
    canvas.save(MEDIA / name, "WEBP", quality=90, method=4)
    return name


def upload(key, fallback=None, ratio="3:4"):
    file = request.files.get(key)
    if not file or not file.filename:
        if fallback:
            return fallback
        abort(400, "Rasm tanlang.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(file.stream, formats=["JPEG", "PNG", "WEBP"]) as src:
                return save_frame(frame_image(src, ratio))
    except (UnidentifiedImageError, OSError, ValueError,
            Image.DecompressionBombError, Image.DecompressionBombWarning):
        abort(400, "JPG, PNG yoki WebP rasm tanlang (24 megapikselgacha).")


def reframe(name, ratio):
    """Mavjud rasmni boshqa nisbatga markazlab qayta joylaydi. Yangi fayl nomini qaytaradi."""
    path = MEDIA / name if (MEDIA / name).exists() else ROOT / "static" / name
    try:
        with Image.open(path) as src:
            return save_frame(frame_image(src, ratio))
    except (OSError, ValueError):
        return name


def discard_old(name):
    if name.endswith(".webp") and len(name) == 37:
        (MEDIA / name).unlink(missing_ok=True)


def reframe_all():
    """Bir martalik: barcha mavjud rasmlarni markazlab qayta ishlaydi."""
    con = db()
    if con.execute("SELECT 1 FROM settings WHERE key='framed_v2'").fetchone():
        return
    for row in con.execute("SELECT id, image, ratio FROM products").fetchall():
        new = reframe(row["image"], row["ratio"])
        if new != row["image"]:
            con.execute("UPDATE products SET image=? WHERE id=?", (new, row["id"]))
            discard_old(row["image"])
    logo = settings()["logo"]
    new_logo = reframe(logo, "1:1")
    if new_logo != logo:
        con.execute("UPDATE settings SET value=? WHERE key='logo'", (new_logo,))
        discard_old(logo)
    con.execute("INSERT INTO settings VALUES ('framed_v2','1')")
    con.commit()



def product_json(p):
    return {"id": p["id"], "name": p["name"], "cents": p["cents"], "price": money(p["cents"]),
            "image": image_url(p["image"]), "url": url_for("product", pid=p["id"])}


# ---------- vitrina ----------
@app.get("/")
def home():
    rows = db().execute("SELECT * FROM products WHERE visible=1 ORDER BY id DESC").fetchall()
    categories = sorted({r["category"] for r in rows if r["category"]}, key=str.lower)
    return render_template("shop.html", products=rows, categories=categories)


@app.get("/p/<int:pid>")
def product(pid):
    p = db().execute("SELECT * FROM products WHERE id=? AND visible=1", (pid,)).fetchone()
    if p is None:
        abort(404, "Mahsulot katalogda topilmadi.")
    related = db().execute(
        "SELECT * FROM products WHERE visible=1 AND id!=? ORDER BY (category=?) DESC, id DESC LIMIT 4",
        (pid, p["category"]),
    ).fetchall()
    return render_template("product.html", p=p, related=related)


@app.get("/api/products")
def api_products():
    """Savat uchun joriy narx va mavjudlik (brauzerdagi eski narxlarga ishonilmaydi)."""
    try:
        ids = [int(x) for x in request.args.get("ids", "").split(",") if x][:MAX_LINES]
    except ValueError:
        return jsonify(error="Noto‘g‘ri so‘rov."), 400
    if not ids:
        return jsonify(products=[])
    marks = ",".join("?" * len(ids))
    rows = db().execute(f"SELECT * FROM products WHERE visible=1 AND id IN ({marks})", ids).fetchall()
    return jsonify(products=[product_json(r) for r in rows])


@app.post("/api/checkout")
@limiter.limit(8)
def checkout():
    data = request.get_json(silent=True) or {}
    if data.get("website"):  # bot tuzog'i: odam ko'rmaydigan maydon
        return jsonify(error="So‘rov rad etildi."), 400
    customer = str(data.get("customer", "")).strip()
    if not 2 <= len(customer) <= 80:
        abort(400, "Ismingizni kiriting (kamida 2 belgi).")
    phone = clean_phone(str(data.get("phone", "")))
    address = str(data.get("address", "")).strip()[:300]
    note = str(data.get("note", "")).strip()[:500]

    lines = {}
    raw = data.get("items")
    if not isinstance(raw, list) or not 0 < len(raw) <= MAX_LINES:
        abort(400, "Savat bo‘sh.")
    for item in raw:
        try:
            pid, qty = int(item["id"]), int(item["qty"])
        except (KeyError, TypeError, ValueError):
            abort(400, "Savat ma’lumoti noto‘g‘ri.")
        if not 1 <= qty <= MAX_QTY:
            abort(400, f"Bir mahsulotdan 1 dan {MAX_QTY} tagacha buyurtma qilish mumkin.")
        lines[pid] = lines.get(pid, 0) + qty
    marks = ",".join("?" * len(lines))
    found = {r["id"]: r for r in db().execute(
        f"SELECT * FROM products WHERE visible=1 AND id IN ({marks})", list(lines))}
    missing = [pid for pid in lines if pid not in found]
    if missing:
        return jsonify(error="Ba’zi mahsulotlar katalogdan olingan. Savatni yangilab qayta urinib ko‘ring.",
                       missing=missing), 409

    total = sum(found[pid]["cents"] * qty for pid, qty in lines.items())
    summary = ", ".join(f"{found[pid]['name']} ×{qty}" for pid, qty in lines.items())[:300]
    con = db()
    with con:  # bitta tranzaksiya: buyurtma va qatorlar birga saqlanadi yoki umuman saqlanmaydi
        cur = con.execute(
            "INSERT INTO orders(product,cents,customer,phone,address,note) VALUES (?,?,?,?,?,?)",
            (summary, total, customer, phone, address, note),
        )
        con.executemany(
            "INSERT INTO order_items(order_id,product_id,name,cents,qty) VALUES (?,?,?,?,?)",
            [(cur.lastrowid, pid, found[pid]["name"], found[pid]["cents"], qty) for pid, qty in lines.items()],
        )
    return jsonify(ok=True, order=cur.lastrowid, total=money(total)), 201


# ---------- admin ----------
@app.get("/necttech")
def admin():
    if not session.get("admin"):
        return render_template("login.html")
    con = db()
    status = request.args.get("status", "")
    page = max(request.args.get("page", 1, type=int), 1)
    where, args = ("WHERE status=?", [status]) if status in STATUSES else ("", [])
    total_orders = con.execute(f"SELECT COUNT(*) FROM orders {where}", args).fetchone()[0]
    orders = con.execute(
        f"SELECT * FROM orders {where} ORDER BY id DESC LIMIT ? OFFSET ?",
        args + [PAGE_SIZE, (page - 1) * PAGE_SIZE],
    ).fetchall()
    items = {}
    if orders:
        marks = ",".join("?" * len(orders))
        for it in con.execute(f"SELECT * FROM order_items WHERE order_id IN ({marks}) ORDER BY id",
                              [o["id"] for o in orders]):
            items.setdefault(it["order_id"], []).append(it)
    stats = con.execute("""SELECT COUNT(*) AS orders,
        COALESCE(SUM(status='Yangi'),0) AS new,
        COALESCE(SUM(CASE WHEN status='Yetkazildi' THEN cents END),0) AS revenue FROM orders""").fetchone()
    counts = dict(con.execute("SELECT status, COUNT(*) FROM orders GROUP BY status").fetchall())
    return render_template(
        "admin.html",
        products=con.execute("SELECT * FROM products ORDER BY id DESC").fetchall(),
        orders=orders, items=items, stats=stats, counts=counts, status=status, page=page,
        pages=max((total_orders + PAGE_SIZE - 1) // PAGE_SIZE, 1), total_orders=total_orders,
    )


@app.post("/necttech/login")
@limiter.limit(5)
def login():
    row = db().execute("SELECT hash FROM admins WHERE id=1").fetchone()
    if not row or not check_password_hash(row["hash"], request.form.get("password", "")):
        flash("Parol noto‘g‘ri yoki admin hali sozlanmagan.")
        return redirect(url_for("admin"), code=303)
    session.clear()
    session.permanent = True
    session["admin"] = True
    return redirect(url_for("admin"), code=303)


@app.post("/necttech/logout")
def logout():
    session.clear()
    return redirect(url_for("home"), code=303)


@app.post("/necttech/password")
@protected
@limiter.limit(5)
def change_password():
    row = db().execute("SELECT hash FROM admins WHERE id=1").fetchone()
    new = request.form.get("new", "")
    if not row or not check_password_hash(row["hash"], request.form.get("current", "")):
        abort(400, "Joriy parol noto‘g‘ri.")
    if len(new) < 8 or new != request.form.get("confirm", ""):
        abort(400, "Yangi parol kamida 8 belgi bo‘lsin va ikkala maydonda bir xil kiritilsin.")
    db().execute("UPDATE admins SET hash=? WHERE id=1", (generate_password_hash(new),))
    db().commit()
    flash("Admin paroli almashtirildi.")
    return redirect(url_for("admin") + "#settings", code=303)


with app.app_context():
    reframe_all()


@app.post("/necttech/product", defaults={"pid": None})
@app.post("/necttech/product/<int:pid>")
@protected
def save_product(pid):
    old = None
    if pid is not None:
        old = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if old is None:
            abort(404, "Mahsulot topilmadi.")
    name = field("name", 1, 100, "Mahsulot nomi")
    desc = field("description", 1, 1800, "Tavsif")
    category = field("category", 0, 40, "Toifa")
    cents, visible = price(), int(request.form.get("visible") == "on")
    ratio = request.form.get("ratio", "3:4")
    if ratio not in RATIOS:
        abort(400, "Rasm nisbatini ro‘yxatdan tanlang.")
    if request.files.get("image") and request.files["image"].filename:
        image = upload("image", ratio=ratio)
    elif old:
        image = old["image"] if old["ratio"] == ratio else reframe(old["image"], ratio)
    else:
        image = upload("image")
    args = (name, desc, cents, image, visible, category, ratio)
    if old:
        db().execute("UPDATE products SET name=?,description=?,cents=?,image=?,visible=?,category=?,ratio=? WHERE id=?",
                     args + (pid,))
    else:
        db().execute("INSERT INTO products(name,description,cents,image,visible,category,ratio) VALUES (?,?,?,?,?,?,?)", args)
    db().commit()
    if old and image != old["image"]:
        discard_old(old["image"])
    flash("Mahsulot saqlandi.")
    return redirect(url_for("admin") + "#products", code=303)


@app.post("/necttech/delete/<int:pid>")
@protected
def delete_product(pid):
    p = db().execute("SELECT image FROM products WHERE id=?", (pid,)).fetchone()
    if p is None:
        abort(404, "Mahsulot topilmadi.")
    db().execute("DELETE FROM products WHERE id=?", (pid,))
    db().commit()
    discard_old(p["image"])
    flash("Mahsulot o‘chirildi. Oldingi buyurtmalar tarixi saqlandi.")
    return redirect(url_for("admin") + "#products", code=303)


@app.post("/necttech/order/<int:oid>")
@protected
def order_status(oid):
    status = request.form.get("status")
    if status not in STATUSES:
        abort(400, "Noto‘g‘ri holat.")
    if not db().execute("UPDATE orders SET status=? WHERE id=?", (status, oid)).rowcount:
        abort(404, "Buyurtma topilmadi.")
    db().commit()
    flash(f"Buyurtma №{oid}: holat «{status}».")
    return redirect(request.form.get("next") if (request.form.get("next") or "").startswith("/necttech")
                    else url_for("admin") + "#orders", code=303)


@app.post("/necttech/settings")
@protected
def save_settings():
    old_logo = settings()["logo"]
    labels = {"brand": "Do‘kon nomi", "headline": "Bosh sarlavha", "about": "Do‘kon haqida",
              "delivery": "Yetkazib berish", "address": "Manzil", "tagline": "Shior"}
    values = {k: field(k, 1, 1200 if k == "about" else 200, lbl) for k, lbl in labels.items()}
    values["phone"] = clean_phone(request.form.get("phone"))
    telegram = request.form.get("telegram", "").strip().lstrip("@")
    if telegram and (len(telegram) > 32 or not all(ch.isascii() and (ch.isalnum() or ch == "_") for ch in telegram)):
        abort(400, "Telegram username faqat lotin harf, raqam va _ dan iborat bo‘lsin.")
    values["telegram"] = telegram
    values["logo"] = upload("logo", old_logo, ratio="1:1")
    db().executemany("UPDATE settings SET value=? WHERE key=?", [(v, k) for k, v in values.items()])
    db().commit()
    if values["logo"] != old_logo:
        discard_old(old_logo)
    flash("Do‘kon ma’lumotlari yangilandi.")
    return redirect(url_for("admin") + "#settings", code=303)


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(405)
@app.errorhandler(413)
@app.errorhandler(429)
@app.errorhandler(500)
def friendly_error(error):
    code = getattr(error, "code", 500) or 500
    text = {
        413: "Fayl juda katta. 9 MB dan kichikroq rasm tanlang.",
        429: "Juda ko‘p urinish. Bir daqiqadan keyin qayta urinib ko‘ring.",
        405: "Bu amal qo‘llab-quvvatlanmaydi.",
        500: "Serverda xatolik yuz berdi. Birozdan keyin qayta urinib ko‘ring.",
    }.get(code, getattr(error, "description", "So‘rov bajarilmadi."))
    if request.path.startswith("/api/"):
        return jsonify(error=text), code
    return render_template("error.html", message=text, code=code), code
