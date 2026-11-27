"""Rasm markazlash va nisbat tanlovi testlari."""
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ["NEXTTECH_DATA"] = tempfile.mkdtemp(prefix="nexttech-frame-")
os.environ.pop("NEXTTECH_SECRET", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as shop  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402


def offset_image(size=(896, 1195), bg=(255, 255, 255), obj=(40, 40, 60), box=(200, 420, 700, 900)):
    """Buyum pastda joylashgan rasm (tarkib markazdan siljigan)."""
    im = Image.new("RGB", size, bg)
    im.paste(Image.new("RGB", (box[2] - box[0], box[3] - box[1]), obj), box[:2])
    return im


def centre_of_content(im, bg=(255, 255, 255)):
    diff = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, bg)).convert("L")
    b = diff.point(lambda v: 255 if v > 28 else 0).getbbox()
    w, h = im.size
    return (b[0] + b[2]) / 2 / w, (b[1] + b[3]) / 2 / h


from test_app import Base, png_bytes  # noqa: E402


class Framing(unittest.TestCase):
    def test_every_ratio_centres_offset_content(self):
        src = offset_image()
        for ratio, (rw, rh) in shop.RATIOS.items():
            out = shop.frame_image(src, ratio)
            w, h = out.size
            self.assertAlmostEqual(w / h, rw / rh, delta=0.01, msg=ratio)
            cx, cy = centre_of_content(out)
            self.assertAlmostEqual(cx, 0.5, delta=0.01, msg=ratio)
            self.assertAlmostEqual(cy, 0.5, delta=0.01, msg=ratio)

    def test_transparent_png_is_flattened(self):
        im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        im.paste(Image.new("RGBA", (100, 60), (10, 10, 10, 255)), (20, 200))
        out = shop.frame_image(im, "1:1")
        self.assertEqual(out.mode, "RGB")
        cx, cy = centre_of_content(out)
        self.assertAlmostEqual(cy, 0.5, delta=0.01)

class AdminRatio(Base):
    def test_admin_ratio_is_validated_and_saved(self):
        self.login()
        bad = self.admin_post("/necttech/product", {
            "name": "Bad", "description": "x", "price": "10", "ratio": "9:21",
            "image": (png_bytes(), "a.png")}, content_type="multipart/form-data")
        self.assertEqual(bad.status_code, 400)
        ok = self.admin_post("/necttech/product", {
            "name": "Wide", "description": "x", "price": "10", "ratio": "16:9",
            "visible": "on", "image": (png_bytes(), "a.png")},
            content_type="multipart/form-data")
        self.assertEqual(ok.status_code, 303)
        with shop.app.app_context():
            row = shop.db().execute("SELECT ratio FROM products WHERE name='Wide'").fetchone()
        self.assertEqual(row["ratio"], "16:9")
        html = self.c.get("/").get_data(as_text=True)
        self.assertIn('data-ratio="16:9"', html)

if __name__ == "__main__":
    unittest.main()
