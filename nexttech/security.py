"""Kichik, bog'liqliksiz xavfsizlik yordamchilari: CSRF, tezlik cheklovi, sarlavhalar, maxfiy kalit."""
import hmac
import os
import secrets
import threading
import time
from functools import wraps
from pathlib import Path

from flask import abort, request, session

CSRF_KEY = "_csrf"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def load_dotenv(path):
    """`.env` faylini o'qiydi (Windows CMD uni o'zi o'qimaydi). Mavjud muhit qiymatlarini bosmaydi."""
    path = Path(path)
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def secret_key(data_dir):
    """NEXTTECH_SECRET bo'lmasa, tasodifiy kalit yaratib diskda saqlaydi (taxmin qilinadigan standart kalit yo'q)."""
    env = os.environ.get("NEXTTECH_SECRET", "")
    if env and not env.startswith("BU_YERGA"):
        if len(env) < 16:
            raise RuntimeError("NEXTTECH_SECRET kamida 16 belgidan iborat bo‘lsin.")
        return env
    file = Path(data_dir) / ".secret_key"
    if file.is_file() and len(file.read_text().strip()) >= 32:
        return file.read_text().strip()
    key = secrets.token_hex(32)
    file.write_text(key)
    try:
        file.chmod(0o600)
    except OSError:
        pass
    return key


def csrf_token():
    token = session.get(CSRF_KEY)
    if not token:
        token = session[CSRF_KEY] = secrets.token_urlsafe(32)
    return token


def check_csrf():
    if request.method in SAFE_METHODS:
        return
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRFToken", "")
    expected = session.get(CSRF_KEY, "")
    if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
        abort(400, "Sahifa muddati tugagan. Sahifani yangilab, qayta urinib ko‘ring.")


class RateLimiter:
    """Jarayon xotirasidagi sirpanuvchi oyna. Bitta jarayonli (waitress) o'rnatish uchun yetarli."""

    def __init__(self):
        self.hits, self.lock = {}, threading.Lock()

    def allow(self, key, limit, window):
        now = time.monotonic()
        with self.lock:
            recent = [t for t in self.hits.get(key, []) if now - t < window]
            if len(recent) >= limit:
                self.hits[key] = recent
                return False
            recent.append(now)
            self.hits[key] = recent
            if len(self.hits) > 5000:  # xotira cheksiz o'smasin
                self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < window}
            return True

    def limit(self, limit, window=60):
        def deco(view):
            @wraps(view)
            def wrapped(*a, **kw):
                if not self.allow((view.__name__, request.remote_addr), limit, window):
                    abort(429)
                return view(*a, **kw)
            return wrapped
        return deco


CSP = (
    "default-src 'self'; img-src 'self' data:; media-src 'self'; style-src 'self'; "
    "script-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; "
    "base-uri 'self'; object-src 'none'"
)


def apply_headers(response):
    h = response.headers
    h["X-Content-Type-Options"] = "nosniff"
    h["X-Frame-Options"] = "DENY"
    h["Referrer-Policy"] = "strict-origin-when-cross-origin"
    h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    h["Content-Security-Policy"] = CSP
    if os.environ.get("NEXTTECH_HTTPS") == "1":
        h["Strict-Transport-Security"] = "max-age=31536000"
    if request.path.startswith("/necttech") or request.path.startswith("/api/"):
        h["Cache-Control"] = "no-store"
    return response
