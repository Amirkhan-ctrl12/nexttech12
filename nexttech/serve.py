"""Ishlab chiqarish serveri (waitress). Ishga tushirish: python serve.py"""
import os

from waitress import serve

from app import app

if __name__ == "__main__":
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))
    print(f"NEXTTECH: http://{host}:{port}")
    serve(app, host=host, port=port, threads=8)
