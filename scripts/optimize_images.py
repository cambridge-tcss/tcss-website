"""Optimize large content images in output/static/ to WebP at build time."""

import io
import re
import sys
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageOps, UnidentifiedImageError

DEFAULT_OUTPUT = Path("output")
MEDIA_DIRS = ("event_media", "blog_media", "location_guide_media", "images")
CONVERTIBLE_EXTENSIONS = {".png", ".jpg", ".jpeg"}
WEBP_EXTENSION = ".webp"
MAX_DIMENSION = 1600
MIN_BYTES = 50 * 1024
WEBP_REENCODE_MIN_BYTES = 250 * 1024
WEBP_QUALITY = 85
WEBP_METHOD = 6


def _has_alpha(img: Image.Image) -> bool:
    """Return True if the image carries an alpha channel or palette transparency."""
    return img.mode in ("RGBA", "LA") or (
        img.mode == "P" and "transparency" in img.info
    )


def _optimize_single_image(
    src_path: Path, output_dir: Path
) -> tuple[str, str, int, int] | None:
    """Optimize a single image in place or convert it to WebP.

    Returns (old_rel_posix, new_rel_posix, orig_size, new_size) if modified, else None.
    """
    ext = src_path.suffix.lower()
    if ext not in CONVERTIBLE_EXTENSIONS and ext != WEBP_EXTENSION:
        return None

    orig_size = src_path.stat().st_size

    try:
        with Image.open(src_path) as raw_img:
            if getattr(raw_img, "is_animated", False) or getattr(raw_img, "n_frames", 1) > 1:
                return None

            img = ImageOps.exif_transpose(raw_img)
            needs_resize = img.width > MAX_DIMENSION or img.height > MAX_DIMENSION

            if ext == WEBP_EXTENSION:
                if not needs_resize and orig_size < WEBP_REENCODE_MIN_BYTES:
                    return None
                target_path = src_path
            else:
                if not needs_resize and orig_size < MIN_BYTES:
                    return None
                target_path = src_path.with_suffix(WEBP_EXTENSION)
                if target_path.exists():
                    print(
                        f"Warning: skipping {src_path} because {target_path} already exists",
                        file=sys.stderr,
                    )
                    return None

            if needs_resize:
                img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)

            target_mode = "RGBA" if _has_alpha(img) else "RGB"
            if img.mode != target_mode:
                img = img.convert(target_mode)

            buf = io.BytesIO()
            img.save(buf, format="WEBP", quality=WEBP_QUALITY, method=WEBP_METHOD)
            new_bytes = buf.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        print(f"Warning: skipping unreadable image {src_path}: {exc}", file=sys.stderr)
        return None

    new_size = len(new_bytes)
    if ext == WEBP_EXTENSION:
        if not needs_resize and new_size >= int(orig_size * 0.90):
            return None
        target_path.write_bytes(new_bytes)
    else:
        if not needs_resize and new_size >= orig_size:
            return None
        target_path.write_bytes(new_bytes)
        src_path.unlink()

    old_rel = src_path.relative_to(output_dir).as_posix()
    new_rel = target_path.relative_to(output_dir).as_posix()
    return old_rel, new_rel, orig_size, new_size


def _rewrite_references(output_dir: Path, replacements: dict[str, str]) -> int:
    """Rewrite references to renamed static images in built HTML and feed XML files."""
    if not replacements:
        return 0

    lookup: dict[str, str] = {}
    for old_rel, new_rel in replacements.items():
        lookup[old_rel] = new_rel
        quoted_old = quote(old_rel, safe="/")
        quoted_new = quote(new_rel, safe="/")
        if quoted_old != old_rel:
            lookup[quoted_old] = quoted_new

    sorted_keys = sorted(lookup, key=len, reverse=True)
    pattern = re.compile(
        r"(?<![A-Za-z0-9_.-])("
        + "|".join(re.escape(k) for k in sorted_keys)
        + r")(?=(?:[\"'&<>?#\s]|$))"
    )

    candidate_files = list(output_dir.rglob("*.html"))
    feeds_dir = output_dir / "feeds"
    if feeds_dir.is_dir():
        candidate_files.extend(feeds_dir.rglob("*.xml"))

    updated_files = 0
    for file_path in candidate_files:
        original_text = file_path.read_text(encoding="utf-8")
        updated_text = pattern.sub(lambda m: lookup[m.group(1)], original_text)
        if updated_text != original_text:
            file_path.write_text(updated_text, encoding="utf-8")
            updated_files += 1

    return updated_files


def optimize_images(output_dir: Path = DEFAULT_OUTPUT) -> dict[str, str]:
    """Optimize large content images under output_dir/static/ and rewrite references.

    Returns a mapping of renamed static paths (old_rel_posix -> new_rel_posix).
    """
    output_dir = Path(output_dir)
    static_dir = output_dir / "static"
    if not static_dir.is_dir():
        return {}

    renamed: dict[str, str] = {}
    optimized_count = 0
    bytes_saved = 0

    for subdir_name in MEDIA_DIRS:
        media_dir = static_dir / subdir_name
        if not media_dir.is_dir():
            continue

        for file_path in sorted(media_dir.rglob("*")):
            if not file_path.is_file():
                continue
            result = _optimize_single_image(file_path, output_dir)
            if result is None:
                continue
            old_rel, new_rel, orig_size, new_size = result
            optimized_count += 1
            bytes_saved += orig_size - new_size
            if old_rel != new_rel:
                renamed[old_rel] = new_rel

    updated_files = _rewrite_references(output_dir, renamed)
    if optimized_count:
        saved_kb = bytes_saved / 1024
        print(
            f"Optimized {optimized_count} image(s) "
            f"(saved {saved_kb:.1f} KB, updated {updated_files} file(s))."
        )
    else:
        print("No images needed optimization.")

    return renamed


if __name__ == "__main__":
    target_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUTPUT
    optimize_images(target_dir)
