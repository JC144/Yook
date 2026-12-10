"""Serve the local Story editor and its game artwork."""
import argparse
import errno
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parents[1]


class EditorServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR allows two active listeners on the same address.
    allow_reuse_address = sys.platform != "win32"


class EditorFiles(SimpleHTTPRequestHandler):
    def send_head(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/story-editor/")
            self.end_headers()
            return None
        target = Path(self.translate_path(path)).resolve()
        allowed = ("story-editor", "assets/backgrounds", "assets/sprites", "project/palettes")
        if target != ROOT / "textes.json" and not any(target.is_relative_to(ROOT / d) for d in allowed):
            self.send_error(404)
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(404)
        return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8074)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        server = EditorServer(("127.0.0.1", args.port), partial(EditorFiles, directory=ROOT))
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        url = f"http://127.0.0.1:{args.port}/story-editor/"
        index = (ROOT / "story-editor/index.html").read_bytes()
        try:
            with urlopen(url, timeout=1) as existing:
                running = existing.read(len(index) + 1) == index
        except OSError:
            running = False
        if not running:
            parser.exit(1, f"Port {args.port} is busy. Select another with --port NUMBER.\n")
        print(url)
        if not args.no_browser:
            webbrowser.open(url)
        parser.exit()
    with server:
        url = f"http://127.0.0.1:{server.server_port}/story-editor/"
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
