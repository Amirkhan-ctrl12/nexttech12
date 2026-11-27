"""SQLite ulanishi, sxema va mavjud ma'lumotni saqlaydigan migratsiyalar."""
import sqlite3

from flask import g

DEFAULTS = {
    "brand": "NEXTTECH",
    "headline": "Zamonaviy texnologiyalar olami.",
    "about": (
        "Nexttech do‘konida siz eng so‘nggi rusumdagi smartfonlar, "
        "gadjetlar va texnologik qurilmalarni topishingiz mumkin!"
    ),
    "delivery": "O‘zbekiston bo‘ylab yetkazib berish xizmati mavjud.",
    "address": "Xorazm viloyati, Xiva shahri",
    "phone": "+998 93 276 71 51",
    "telegram": "",
    "tagline": "Texnologiyalar bir qadam yaqinroq!",
    "logo": "logo.jpg",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS admins (id INTEGER PRIMARY KEY CHECK (id=1), hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
    cents INTEGER NOT NULL, image TEXT NOT NULL, visible INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, product TEXT NOT NULL, cents INTEGER NOT NULL,
    customer TEXT NOT NULL, phone TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Yangi',
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

# (jadval, ustun, ta'rif) — mavjud bazaga xavfsiz qo'shiladi, eski qatorlar saqlanadi.
COLUMNS = [
    ("products", "category", "TEXT NOT NULL DEFAULT ''"),
    ("orders", "address", "TEXT NOT NULL DEFAULT ''"),
    ("orders", "note", "TEXT NOT NULL DEFAULT ''"),
    ("products", "ratio", "TEXT NOT NULL DEFAULT '3:4'"),
]

EXTRA = """
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER, name TEXT NOT NULL, cents INTEGER NOT NULL,
    qty INTEGER NOT NULL CHECK (qty BETWEEN 1 AND 99)
);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status, id);
CREATE INDEX IF NOT EXISTS idx_products_visible ON products(visible, id);
"""


def connect(path):
    con = sqlite3.connect(path, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def get(path):
    if "db" not in g:
        g.db = connect(path)
    return g.db


def close(_error=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def init(con, seed_product):
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    for table, column, ddl in COLUMNS:
        have = {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}
        if column not in have:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
    con.executescript(EXTRA)
    con.executemany("INSERT OR IGNORE INTO settings VALUES (?,?)", DEFAULTS.items())
    if not con.execute("SELECT 1 FROM settings WHERE key='seeded'").fetchone():
        con.execute(
            "INSERT INTO products(name,description,cents,image) VALUES (?,?,?,?)", seed_product
        )
        con.execute("INSERT INTO settings VALUES ('seeded','1')")
    con.commit()
