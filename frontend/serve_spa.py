from __future__ import annotations

import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class SpaHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, directory: str, **kwargs):
        self._directory = directory
        super().__init__(*args, directory=directory, **kwargs)

    def do_GET(self):
        requested = Path(self.translate_path(self.path))
        root = Path(self.directory)
        if self.path.startswith("/assets/") or requested.exists():
            return super().do_GET()

        self.path = "/index.html"
        return super().do_GET()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--dir", default="dist")
    args = parser.parse_args()

    directory = str(Path(args.dir).resolve())
    server = ThreadingHTTPServer((args.host, args.port), lambda *a, **kw: SpaHandler(*a, directory=directory, **kw))
    server.serve_forever()


if __name__ == "__main__":
    main()
