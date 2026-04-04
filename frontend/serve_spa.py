from __future__ import annotations

import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen


class SpaHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args, directory: str, api_base: str, **kwargs):
        self._directory = directory
        self._api_base = api_base.rstrip("/") + "/"
        super().__init__(*args, directory=directory, **kwargs)

    def do_GET(self):
        if self.path.startswith("/api/"):
            self._proxy_request()
            return

        requested = Path(self.translate_path(self.path))
        if self.path.startswith("/assets/") or requested.exists():
            return super().do_GET()

        self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        self._proxy_request()

    def do_PUT(self):
        self._proxy_request()

    def do_PATCH(self):
        self._proxy_request()

    def do_DELETE(self):
        self._proxy_request()

    def do_OPTIONS(self):
        self._proxy_request()

    def _proxy_request(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length) if content_length else None
        target_url = urljoin(self._api_base, self.path.lstrip("/"))
        headers = {
            key: value
            for key, value in self.headers.items()
            if key.lower() not in {"host", "content-length", "connection"}
        }
        headers["Host"] = self._api_base.split("://", 1)[-1].rstrip("/")
        request = Request(target_url, data=body, headers=headers, method=self.command)

        try:
            with urlopen(request, timeout=30) as response:
                response_body = response.read()
                self._write_proxy_response(response.status, response.getheaders(), response_body)
        except HTTPError as error:
            response_body = error.read()
            self._write_proxy_response(error.code, error.headers.items(), response_body)
        except URLError as error:
            message = f"API upstream unavailable: {error.reason}\n".encode()
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(message)))
            self.end_headers()
            self.wfile.write(message)

    def _write_proxy_response(self, status: int, headers, body: bytes) -> None:
        self.send_response(status)
        sent_content_length = False
        for key, value in headers:
            lower_key = key.lower()
            if lower_key in {"connection", "transfer-encoding", "content-encoding"}:
                continue
            if lower_key == "content-length":
                sent_content_length = True
            self.send_header(key, value)
        if not sent_content_length:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--dir", default="dist")
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    directory = str(Path(args.dir).resolve())
    server = ThreadingHTTPServer(
        (args.host, args.port),
        lambda *a, **kw: SpaHandler(*a, directory=directory, api_base=args.api_base, **kw),
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
