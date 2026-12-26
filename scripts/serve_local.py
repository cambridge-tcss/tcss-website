"""Build the Pelican site, generate the constitution PDF, and serve output/ on port 8000."""

import functools
import http.server
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.build_constitution_pdf import build_pdf
from scripts.optimize_images import optimize_images

OUTPUT_DIR = Path("output")
PORT = 8000


def build_local_site() -> None:
    """Build HTML with Pelican, optimize content images, then build the constitution PDF."""
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pelican",
            "content",
            "--output",
            str(OUTPUT_DIR),
            "--settings",
            "pelicanconf.py",
        ],
        check=True,
    )
    optimize_images(OUTPUT_DIR)
    build_pdf()


def serve_output(port: int = PORT) -> None:
    """Serve output/ over HTTP on localhost until interrupted."""
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler,
        directory=str(OUTPUT_DIR),
    )
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving {OUTPUT_DIR}/ at http://127.0.0.1:{port} (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")


if __name__ == "__main__":
    build_local_site()
    serve_output()
