#!/usr/bin/env python3
"""Local HTTP preview server that mirrors Cloudflare static routing.

Supports:
  - Serving static files from public/
  - Clean directory URLs (/cursos/ -> public/cursos/index.html, /cursos -> 308 /cursos/)
  - Edge redirect rules from public/_redirects
  - Response header rules from public/_headers
  - Custom 404 responses via public/404.html

Usage:
  python scripts/serve.py
  python scripts/serve.py --port 8080 --host 127.0.0.1
"""

from __future__ import annotations

import argparse
import fnmatch
import http.server
import pathlib
import socketserver
import urllib.parse

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "public"


def load_redirects(redirects_file: pathlib.Path) -> list[tuple[str, str, int]]:
    rules: list[tuple[str, str, int]] = []
    if not redirects_file.is_file():
        return rules
    for raw in redirects_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        source = parts[0]
        target = parts[1]
        status = int(parts[2]) if len(parts) >= 3 and parts[2].isdigit() else 302
        rules.append((source, target, status))
    return rules


def load_headers(headers_file: pathlib.Path) -> list[tuple[str, list[tuple[str, str]]]]:
    blocks: list[tuple[str, list[tuple[str, str]]]] = []
    if not headers_file.is_file():
        return blocks
    current_pattern: str | None = None
    current_headers: list[tuple[str, str]] = []
    for raw in headers_file.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not raw[0].isspace():
            if current_pattern is not None:
                blocks.append((current_pattern, current_headers))
            current_pattern = stripped
            current_headers = []
        elif current_pattern is not None and ":" in stripped:
            name, value = stripped.split(":", 1)
            current_headers.append((name.strip(), value.strip()))
    if current_pattern is not None:
        blocks.append((current_pattern, current_headers))
    return blocks


def match_headers(
    path: str, blocks: list[tuple[str, list[tuple[str, str]]]]
) -> list[tuple[str, str]]:
    matched: list[tuple[str, str]] = []
    for pattern, pairs in blocks:
        if fnmatch.fnmatchcase(path, pattern):
            matched.extend(pairs)
    return matched


class CloudflareStaticHandler(http.server.SimpleHTTPRequestHandler):
    redirects: list[tuple[str, str, int]] = []
    header_blocks: list[tuple[str, list[tuple[str, str]]]] = []
    disable_cache: bool = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(PUBLIC_DIR), **kwargs)

    def end_headers(self) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        for name, value in match_headers(parsed.path, self.header_blocks):
            if self.disable_cache and name.lower() == "cache-control":
                continue
            self.send_header(name, value)
        if self.disable_cache:
            self.send_header("Cache-Control", "no-store, must-revalidate")
        super().end_headers()

    def _find_redirect(self, req_path: str) -> tuple[str, int] | None:
        normalized = req_path.rstrip("/") or "/"
        for source, target, status in self.redirects:
            src_norm = source.rstrip("/") or "/"
            if req_path == source or normalized == src_norm:
                return target, status
        return None

    def _handle_request(self, send_body: bool) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        req_path = urllib.parse.unquote(parsed.path)

        # 1. Prevent exposing Cloudflare internal config files directly
        if req_path in {"/_redirects", "/_headers"}:
            self._serve_404(send_body)
            return

        # 2. Apply _redirects rules
        redirect = self._find_redirect(req_path)
        if redirect is not None:
            target, status = redirect
            if parsed.query and "?" not in target:
                target = f"{target}?{parsed.query}"
            self.send_response(status)
            self.send_header("Location", target)
            self.end_headers()
            return

        # 3. Mirror Cloudflare clean URL normalization for /index.html
        if req_path.endswith("/index.html"):
            clean_target = req_path[: -len("index.html")]
            if parsed.query:
                clean_target = f"{clean_target}?{parsed.query}"
            self.send_response(308)
            self.send_header("Location", clean_target)
            self.end_headers()
            return

        # 4. Resolve static file or directory index
        local_rel = req_path.lstrip("/")
        candidate = (PUBLIC_DIR / local_rel).resolve()
        try:
            candidate.relative_to(PUBLIC_DIR.resolve())
        except ValueError:
            self._serve_404(send_body)
            return

        if candidate.is_dir():
            if not req_path.endswith("/"):
                target = req_path + "/"
                if parsed.query:
                    target = f"{target}?{parsed.query}"
                self.send_response(308)
                self.send_header("Location", target)
                self.end_headers()
                return
            if not (candidate / "index.html").is_file():
                self._serve_404(send_body)
                return
        elif not candidate.is_file():
            self._serve_404(send_body)
            return

        if send_body:
            super().do_GET()
        else:
            super().do_HEAD()

    def _serve_404(self, send_body: bool) -> None:
        not_found = PUBLIC_DIR / "404.html"
        body = (
            not_found.read_bytes()
            if not_found.is_file()
            else b"404 Not Found\n"
        )
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send_body:
            self.wfile.write(body)

    def do_GET(self) -> None:
        self._handle_request(send_body=True)

    def do_HEAD(self) -> None:
        self._handle_request(send_body=False)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Preview public/ locally with Cloudflare redirects, headers, and 404 handling."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port number (default: 8000)")
    parser.add_argument(
        "--prod-cache",
        action="store_true",
        help="Apply Cache-Control headers from public/_headers instead of no-store",
    )
    args = parser.parse_args()

    CloudflareStaticHandler.redirects = load_redirects(PUBLIC_DIR / "_redirects")
    CloudflareStaticHandler.header_blocks = load_headers(PUBLIC_DIR / "_headers")
    CloudflareStaticHandler.disable_cache = not args.prod_cache

    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer((args.host, args.port), CloudflareStaticHandler) as httpd:
        print(f"Serving {PUBLIC_DIR} at http://{args.host}:{args.port}/")
        print(
            f"Loaded {len(CloudflareStaticHandler.redirects)} redirect rule(s) "
            f"and {len(CloudflareStaticHandler.header_blocks)} header block(s)."
        )
        print("Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")


if __name__ == "__main__":
    main()
