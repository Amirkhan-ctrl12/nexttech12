"""Ishga tushirish: python -m unittest discover -s tests -v   (Flask va Pillow yetarli)"""
import io
import os
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="nexttech-test-")
os.environ["NEXTTECH_DATA"] = TMP
os.environ.pop("NEXTTECH_SECRET", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as shop  # noqa: E402
import db as database  # noqa: E402
from PIL import Image  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

PASSWORD = "correct-horse-battery"


def png_bytes(size=(40, 30), color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    buf.seek(0)
    return buf


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with shop.app.app_context():
            shop.db().execute("INSERT OR REPLACE INTO admins VALUES (1,?)", (generate_password_hash(PASSWORD),))
            shop.db().commit()

    def setUp(self):
        shop.limiter.hits.clear()
        self.c = shop.app.test_client()

    def token(self, path="/"):
        html = self.c.get(path).get_data(as_text=True)
        return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)

    def order(self, items, **extra):
        body = {"customer": "Ali Valiyev", "phone": "+998 90 123 45 67", "items": items, **extra}
        return self.c.post("/api/checkout", json=body, headers={"X-CSRFToken": self.token()})

    def login(self):
        t = self.token("/necttech")
        r = self.c.post("/necttech/login", data={"password": PASSWORD, "csrf_token": t})
        self.assertEqual(r.status_code, 303)

    def admin_post(self, path, data, **kw):
        data = {**data, "csrf_token": self.token("/necttech")}
        return self.c.post(path, data=data, **kw)


class Storefront(Base):
    def test_home_and_security_headers(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("LARK M2", r.get_data(as_text=True))
        self.assertIn("script-src 'self'", r.headers["Content-Security-Policy"])
        self.assertEqual(r.headers["X-Frame-Options"], "DENY")

    def test_no_inline_script_or_style_attributes(self):
        html = self.c.get("/").get_data(as_text=True)
        self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html))
        self.assertIsNone(re.search(r'\sstyle="', html))

    def test_product_page_and_404(self):
        self.assertEqual(self.c.get("/p/1").status_code, 200)
        r = self.c.get("/p/9999")
        self.assertEqual(r.status_code, 404)
        self.assertIn("topilmadi", r.get_data(as_text=True))

    def test_api_products_returns_live_prices(self):
        data = self.c.get("/api/products?ids=1,9999").get_json()
        self.assertEqual([p["id"] for p in data["products"]], [1])
        self.assertEqual(data["products"][0]["cents"], 10000)
        self.assertEqual(self.c.get("/api/products?ids=abc").status_code, 400)


class Checkout(Base):
    def test_requires_csrf(self):
        r = self.c.post("/api/checkout", json={"items": [{"id": 1, "qty": 1}]})
        self.assertEqual(r.status_code, 400)

    def test_success_computes_total_on_server(self):
        r = self.order([{"id": 1, "qty": 2}], address="Xiva", note="Ertalab")
        self.assertEqual(r.status_code, 201, r.get_data(as_text=True))
        data = r.get_json()
        self.assertEqual(data["total"], "$200")
        with shop.app.app_context():
            o = shop.db().execute("SELECT * FROM orders WHERE id=?", (data["order"],)).fetchone()
            self.assertEqual((o["cents"], o["status"], o["address"]), (20000, "Yangi", "Xiva"))
            it = shop.db().execute("SELECT * FROM order_items WHERE order_id=?", (o["id"],)).fetchall()
            self.assertEqual([(i["name"], i["qty"], i["cents"]) for i in it], [("LARK M2", 2, 10000)])

    def test_merges_duplicate_lines(self):
        r = self.order([{"id": 1, "qty": 2}, {"id": 1, "qty": 3}])
        self.assertEqual(r.get_json()["total"], "$500")

    def test_validation(self):
        for items, extra in [
            ([], {}), ([{"id": 1, "qty": 0}], {}), ([{"id": 1, "qty": 99}], {}),
            ([{"id": "x", "qty": 1}], {}), ([{"id": 1, "qty": 1}], {"phone": "abc"}),
            ([{"id": 1, "qty": 1}], {"customer": "A"}),
        ]:
            r = self.order(items, **extra)
            self.assertEqual(r.status_code, 400, (items, extra))
            self.assertIn("error", r.get_json())

    def test_unknown_and_hidden_products_rejected(self):
        self.assertEqual(self.order([{"id": 4242, "qty": 1}]).status_code, 409)

    def test_honeypot(self):
        self.assertEqual(self.order([{"id": 1, "qty": 1}], website="http://spam").status_code, 400)

    def test_rate_limit(self):
        codes = [self.order([{"id": 1, "qty": 1}]).status_code for _ in range(10)]
        self.assertEqual(codes[:8], [201] * 8)
        self.assertEqual(codes[8:], [429, 429])


class Admin(Base):
    def test_requires_login(self):
        r = self.c.get("/necttech")
        self.assertIn("Admin paroli", r.get_data(as_text=True))
        r = self.c.post("/necttech/settings", data={"csrf_token": self.token()})
        self.assertEqual(r.status_code, 303)  # kirishga qaytariladi

    def test_wrong_password_and_login_rate_limit(self):
        t = self.token("/necttech")
        r = self.c.post("/necttech/login", data={"password": "nope", "csrf_token": t}, follow_redirects=True)
        self.assertIn("noto‘g‘ri", r.get_data(as_text=True))
        codes = [self.c.post("/necttech/login", data={"password": "x", "csrf_token": t}).status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_order_flow_and_status(self):
        oid = self.order([{"id": 1, "qty": 3}]).get_json()["order"]
        self.login()
        html = self.c.get("/necttech").get_data(as_text=True)
        self.assertIn(f"№{oid}", html)
        self.assertIn("LARK M2 × 3", html)
        r = self.admin_post(f"/necttech/order/{oid}", {"status": "Yetkazildi"}, follow_redirects=True)
        self.assertIn("Yetkazildi", r.get_data(as_text=True))
        with shop.app.app_context():
            self.assertEqual(shop.db().execute("SELECT status FROM orders WHERE id=?", (oid,)).fetchone()[0], "Yetkazildi")
        self.assertEqual(self.admin_post(f"/necttech/order/{oid}", {"status": "Hack"}).status_code, 400)
        self.assertIn("Yetkazildi", self.c.get("/necttech?status=Yetkazildi").get_data(as_text=True))

    def test_product_crud_with_image_upload(self):
        self.login()
        r = self.admin_post("/necttech/product", {
            "name": "Test Phone", "description": "Tavsif", "category": "Telefonlar", "price": "249.90",
            "visible": "on", "image": (png_bytes(), "x.png"),
        }, content_type="multipart/form-data", follow_redirects=True)
        self.assertEqual(r.status_code, 200)
        with shop.app.app_context():
            p = shop.db().execute("SELECT * FROM products WHERE name='Test Phone'").fetchone()
        self.assertEqual((p["cents"], p["category"]), (24990, "Telefonlar"))
        self.assertTrue((shop.MEDIA / p["image"]).exists())
        self.assertIn("Telefonlar", self.c.get("/").get_data(as_text=True))

        r = self.admin_post(f"/necttech/product/{p['id']}", {
            "name": "Test Phone 2", "description": "Yangi", "category": "", "price": "10",
        }, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 303)
        self.assertNotIn("Test Phone 2", self.c.get("/").get_data(as_text=True))  # yashirin
        self.assertEqual(self.c.get(f"/p/{p['id']}").status_code, 404)

        r = self.admin_post("/necttech/product", {"name": "Bad", "description": "x", "price": "abc", "category": ""},
                            content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)
        r = self.admin_post("/necttech/product", {"name": "Bad", "description": "x", "price": "5", "category": "",
                                                    "image": (io.BytesIO(b"not an image"), "x.png")},
                            content_type="multipart/form-data")
        self.assertEqual(r.status_code, 400)

        r = self.admin_post(f"/necttech/delete/{p['id']}", {})
        self.assertEqual(r.status_code, 303)
        self.assertFalse((shop.MEDIA / p["image"]).exists())

    def test_settings_and_telegram(self):
        self.login()
        base = {"brand": "NEXTTECH", "tagline": "Shior", "headline": "Sarlavha", "about": "Haqida",
                "delivery": "Yetkazish", "address": "Xiva", "phone": "+998 93 276 71 51", "telegram": "@next_tech"}
        r = self.admin_post("/necttech/settings", base, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 303)
        self.assertIn("https://t.me/next_tech", self.c.get("/").get_data(as_text=True))
        self.assertEqual(self.admin_post("/necttech/settings", {**base, "telegram": "bad name!"},
                                         content_type="multipart/form-data").status_code, 400)
        self.admin_post("/necttech/settings", {**base, "telegram": ""}, content_type="multipart/form-data")
        self.assertNotIn("t.me", self.c.get("/").get_data(as_text=True))

    def test_password_change(self):
        self.login()
        r = self.admin_post("/necttech/password", {"current": "wrong", "new": "newpassword1", "confirm": "newpassword1"})
        self.assertEqual(r.status_code, 400)
        r = self.admin_post("/necttech/password", {"current": PASSWORD, "new": "short", "confirm": "short"})
        self.assertEqual(r.status_code, 400)
        r = self.admin_post("/necttech/password", {"current": PASSWORD, "new": "newpassword1", "confirm": "newpassword1"})
        self.assertEqual(r.status_code, 303)
        with shop.app.app_context():  # keyingi testlar uchun qaytaramiz
            shop.db().execute("UPDATE admins SET hash=? WHERE id=1", (generate_password_hash(PASSWORD),))
            shop.db().commit()


class Migration(unittest.TestCase):
    def test_legacy_database_is_preserved(self):
        path = Path(tempfile.mkdtemp()) / "old.sqlite3"
        con = sqlite3.connect(path)
        con.executescript("""
            CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE admins (id INTEGER PRIMARY KEY CHECK (id=1), hash TEXT NOT NULL);
            CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
                cents INTEGER NOT NULL, image TEXT NOT NULL, visible INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE orders (id INTEGER PRIMARY KEY, product TEXT NOT NULL, cents INTEGER NOT NULL,
                customer TEXT NOT NULL, phone TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Yangi',
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            INSERT INTO settings VALUES ('brand','MY SHOP'),('seeded','1');
            INSERT INTO admins VALUES (1,'hash123');
            INSERT INTO products(name,description,cents,image) VALUES ('Old','d',500,'a.webp');
            INSERT INTO orders(product,cents,customer,phone) VALUES ('Old',500,'Vali','+998901234567');
        """)
        con.commit()
        con.close()
        con = database.connect(path)
        database.init(con, shop.SEED)
        database.init(con, shop.SEED)  # ikkinchi marta ham xavfsiz (idempotent)
        self.assertEqual(con.execute("SELECT value FROM settings WHERE key='brand'").fetchone()[0], "MY SHOP")
        self.assertEqual(con.execute("SELECT hash FROM admins").fetchone()[0], "hash123")
        self.assertEqual(con.execute("SELECT name,category FROM products").fetchall()[0][:], ("Old", ""))
        o = con.execute("SELECT customer,address,note FROM orders").fetchone()
        self.assertEqual(tuple(o), ("Vali", "", ""))
        self.assertEqual(con.execute("SELECT COUNT(*) FROM products").fetchone()[0], 1)  # seed qayta qo'shilmadi


if __name__ == "__main__":
    unittest.main()
