"""Serve the local Story editor and its game artwork."""
import argparse
import errno
import json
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
    def json_response(self, value, status=200):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlsplit(self.path).path != "/api/fixtures":
            return super().do_GET()
        try:
            from fixture_editor import catalog, read_overrides
            self.json_response({**catalog(ROOT), "overrides": read_overrides(ROOT)})
        except ImportError as error:
            self.json_response({"error": f"{error}. Install the sprite editor dependency with python -m pip install Pillow."}, 500)
        except (ValueError, OSError) as error:
            self.json_response({"error": str(error)}, 500)

    def do_POST(self):
        if urlsplit(self.path).path != "/api/fixtures":
            return self.send_error(404)
        hosts = {f"{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")}
        host = self.headers.get("Host")
        if host not in hosts or self.headers.get("Origin") != f"http://{host}":
            return self.json_response({"error": "Save from the local editor page."}, 403)
        if self.headers.get_content_type() != "application/json":
            return self.json_response({"error": "Send JSON drawing changes."}, 415)
        try:
            from fixture_editor import EditConflict, save_changes
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 256 * 1024:
                return self.json_response({"error": "Invalid drawing batch size."}, 413)
            changes = json.loads(self.rfile.read(length))
            self.json_response({"overrides": save_changes(ROOT, changes)})
        except ImportError as error:
            self.json_response({"error": str(error)}, 500)
        except EditConflict as error:
            self.json_response({"error": str(error)}, 409)
        except ValueError as error:
            self.json_response({"error": str(error)}, 400)
        except OSError as error:
            self.json_response({"error": str(error)}, 500)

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
    parser.add_argument("--port", type=int, help="local port (Story 8074, sprites 8075)")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--sprites", action="store_true", help="open the fixture pixel editor")
    args = parser.parse_args()
    page = "/story-editor/sprites/" if args.sprites else "/story-editor/"
    port = args.port if args.port is not None else (8075 if args.sprites else 8074)
    try:
        server = EditorServer(("127.0.0.1", port), partial(EditorFiles, directory=ROOT))
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        url = f"http://127.0.0.1:{port}{page}"
        index = (ROOT / page.strip("/") / "index.html").read_bytes()
        try:
            with urlopen(url, timeout=1) as existing:
                running = existing.read(len(index) + 1) == index
            if running and args.sprites:
                with urlopen(f"http://127.0.0.1:{port}/api/fixtures", timeout=3) as api:
                    running = api.headers.get_content_type() == "application/json"
        except OSError:
            running = False
        if not running:
            parser.exit(1, f"Port {port} is busy. Select another with --port NUMBER.\n")
        print(url)
        if not args.no_browser:
            webbrowser.open(url)
        parser.exit()
    with server:
        url = f"http://127.0.0.1:{server.server_port}{page}"
        print(url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
