"""Serve the local prototype on loopback only."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header(
            "Cache-Control",
            "public,max-age=86400,immutable"
            if self.path.endswith((".wasm", ".bin"))
            else "no-cache",
        )
        super().end_headers()

    def log_message(self, *args):
        pass


os.chdir(Path(__file__).resolve().parents[1] / "dist/site")
ThreadingHTTPServer(("127.0.0.1", 8734), Handler).serve_forever()
