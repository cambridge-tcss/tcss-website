import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.optimize_images import MAX_DIMENSION, MIN_BYTES, optimize_images


def _write_noisy_png(path: Path, size: tuple[int, int], mode: str = "RGB") -> None:
    """Write a PNG with high-frequency noise so its file size exceeds 50 KB."""
    rng = random.Random(42)
    channels = 4 if mode == "RGBA" else 3
    raw = bytes(rng.randrange(256) for _ in range(size[0] * size[1] * channels))
    img = Image.frombytes(mode, size, raw)
    img.save(path, format="PNG")


class TestOptimizeImages(unittest.TestCase):
    def test_converts_large_png_with_spaces_and_rewrites_html_and_feeds(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            media_dir = out / "static" / "event_media"
            events_dir = out / "events"
            feeds_dir = out / "feeds"
            media_dir.mkdir(parents=True)
            events_dir.mkdir(parents=True)
            feeds_dir.mkdir(parents=True)

            png_path = media_dir / "talk photo.png"
            _write_noisy_png(png_path, (300, 300))
            self.assertGreater(png_path.stat().st_size, MIN_BYTES)

            event_html = events_dir / "talk.html"
            event_html.write_text(
                '<img src="../static/event_media/talk photo.png">'
                '<img src="https://tcss.soc.srcf.net/static/event_media/talk%20photo.png">',
                encoding="utf-8",
            )
            feed_xml = feeds_dir / "all.atom.xml"
            feed_xml.write_text(
                '<content>&lt;img src="/static/event_media/talk photo.png"&gt;</content>',
                encoding="utf-8",
            )

            renamed = optimize_images(out)

            webp_path = media_dir / "talk photo.webp"
            self.assertFalse(png_path.exists())
            self.assertTrue(webp_path.is_file())
            self.assertEqual(
                renamed,
                {"static/event_media/talk photo.png": "static/event_media/talk photo.webp"},
            )
            self.assertEqual(
                event_html.read_text(encoding="utf-8"),
                '<img src="../static/event_media/talk photo.webp">'
                '<img src="https://tcss.soc.srcf.net/static/event_media/talk%20photo.webp">',
            )
            self.assertEqual(
                feed_xml.read_text(encoding="utf-8"),
                '<content>&lt;img src="/static/event_media/talk photo.webp"&gt;</content>',
            )

    def test_resizes_oversized_rgba_and_transposes_exif_jpeg(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            images_dir = out / "static" / "images"
            blog_dir = out / "static" / "blog_media"
            images_dir.mkdir(parents=True)
            blog_dir.mkdir(parents=True)

            oversized_w = MAX_DIMENSION + 800
            big_rgba = images_dir / "banner.png"
            _write_noisy_png(big_rgba, (oversized_w, oversized_w // 2), mode="RGBA")

            jpg_w = MAX_DIMENSION + 400
            exif_jpg = blog_dir / "rotated.jpg"
            # Landscape pixels with EXIF Orientation=6 (rotate 90 CW -> portrait)
            img = Image.new("RGB", (jpg_w, jpg_w // 2), color=(40, 120, 200))
            exif = img.getexif()
            exif[274] = 6
            img.save(exif_jpg, format="JPEG", quality=95, exif=exif)

            renamed = optimize_images(out)

            self.assertIn("static/images/banner.png", renamed)
            self.assertIn("static/blog_media/rotated.jpg", renamed)

            with Image.open(images_dir / "banner.webp") as res_rgba:
                self.assertEqual(res_rgba.size, (MAX_DIMENSION, MAX_DIMENSION // 2))
                self.assertEqual(res_rgba.mode, "RGBA")

            with Image.open(blog_dir / "rotated.webp") as res_jpg:
                self.assertEqual(res_jpg.size, (MAX_DIMENSION // 2, MAX_DIMENSION))
                self.assertGreater(res_jpg.height, res_jpg.width)

    def test_skip_rules_for_small_logos_svg_animated_and_existing_webp(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            event_dir = out / "static" / "event_media"
            sponsor_dir = out / "static" / "sponsor_logos"
            social_dir = out / "static" / "social_logos"
            event_dir.mkdir(parents=True)
            sponsor_dir.mkdir(parents=True)
            social_dir.mkdir(parents=True)

            # Small PNG (<50 KB, <=1600px)
            small_png = event_dir / "small.png"
            Image.new("RGB", (100, 100), color=(255, 0, 0)).save(small_png, format="PNG")

            # Large PNGs in excluded directories
            sponsor_png = sponsor_dir / "sponsor.png"
            social_png = social_dir / "social.png"
            _write_noisy_png(sponsor_png, (300, 300))
            _write_noisy_png(social_png, (300, 300))

            # SVG file
            svg_file = event_dir / "diagram.svg"
            svg_file.write_text("<svg></svg>", encoding="utf-8")

            # Animated multi-frame WebP
            anim_webp = event_dir / "anim.webp"
            f1 = Image.new("RGB", (64, 64), color=(255, 0, 0))
            f2 = Image.new("RGB", (64, 64), color=(0, 255, 0))
            f1.save(anim_webp, format="WEBP", save_all=True, append_images=[f2], duration=100)

            # Already-optimized WebP (<250 KB, <=1600px)
            ok_webp = event_dir / "already.webp"
            Image.new("RGB", (400, 300), color=(10, 20, 30)).save(ok_webp, format="WEBP", quality=85)
            ok_bytes = ok_webp.read_bytes()
            os.utime(ok_webp, (1_000_000, 1_000_000))
            ok_mtime = ok_webp.stat().st_mtime

            renamed = optimize_images(out)

            self.assertEqual(renamed, {})
            self.assertTrue(small_png.is_file())
            self.assertTrue(sponsor_png.is_file())
            self.assertTrue(social_png.is_file())
            self.assertTrue(svg_file.is_file())
            self.assertTrue(anim_webp.is_file())
            self.assertEqual(ok_webp.read_bytes(), ok_bytes)
            self.assertEqual(ok_webp.stat().st_mtime, ok_mtime)

    def test_collision_safety_preserves_existing_webp_and_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            media_dir = out / "static" / "event_media"
            media_dir.mkdir(parents=True)

            png_path = media_dir / "photo.png"
            _write_noisy_png(png_path, (300, 300))

            existing_webp = media_dir / "photo.webp"
            existing_webp.write_bytes(b"existing-webp-sentinel")

            renamed = optimize_images(out)

            self.assertEqual(renamed, {})
            self.assertTrue(png_path.is_file())
            self.assertEqual(existing_webp.read_bytes(), b"existing-webp-sentinel")

    def test_corrupt_image_logs_warning_and_does_not_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            media_dir = out / "static" / "event_media"
            media_dir.mkdir(parents=True)

            corrupt_png = media_dir / "broken.png"
            corrupt_bytes = b"not-a-valid-png" * 4000
            corrupt_png.write_bytes(corrupt_bytes)

            renamed = optimize_images(out)

            self.assertEqual(renamed, {})
            self.assertEqual(corrupt_png.read_bytes(), corrupt_bytes)

    def test_size_guard_keeps_original_when_webp_is_not_smaller(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir)
            media_dir = out / "static" / "event_media"
            media_dir.mkdir(parents=True)

            # A low-quality noisy JPEG is smaller than re-encoding it as quality=85 WebP.
            low_q_jpg = media_dir / "lowq.jpg"
            rng = random.Random(7)
            raw = bytes(rng.randrange(256) for _ in range(400 * 400 * 3))
            Image.frombytes("RGB", (400, 400), raw).save(
                low_q_jpg, format="JPEG", quality=20
            )

            with patch("scripts.optimize_images.MIN_BYTES", 0):
                renamed = optimize_images(out)

            self.assertEqual(renamed, {})
            self.assertTrue(low_q_jpg.is_file())
            self.assertFalse((media_dir / "lowq.webp").exists())


if __name__ == "__main__":
    unittest.main()
