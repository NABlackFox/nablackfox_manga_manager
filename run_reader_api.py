"""Run the existing reader API on a stable local port for the React dev server."""
from http.server import ThreadingHTTPServer
from pathlib import Path

from config import MANGA_ROOT
from web.server import make_handler

HOST = "127.0.0.1"
PORT = 8765


def main():
    if not MANGA_ROOT.is_dir():
        raise SystemExit(f"Manga library folder not found: {MANGA_ROOT}")
    server = ThreadingHTTPServer((HOST, PORT), make_handler(Path(MANGA_ROOT)))
    print(f"Reader API running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
