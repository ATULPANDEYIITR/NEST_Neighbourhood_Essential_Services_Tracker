"""Strict allow-list static-file middleware for the NEST browser client."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any, Callable


STATIC_ASSETS = {
    "/": "index.html",
    "/app.js": "app.js",
    "/styles.css": "styles.css",
    "/manifest.webmanifest": "manifest.webmanifest",
    "/service-worker.js": "service-worker.js",
}


class StaticFiles:
    def __init__(self, application: Callable[..., Any], root: Path | None = None) -> None:
        self.application = application
        self.root = (root or Path(__file__).resolve().parent.parent / "web").resolve()

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> Any:
        path = str(environ.get("PATH_INFO", "/"))
        if str(environ.get("REQUEST_METHOD", "GET")).upper() != "GET" or path not in STATIC_ASSETS:
            return self.application(environ, start_response)

        asset = (self.root / STATIC_ASSETS[path]).resolve()
        if not asset.is_relative_to(self.root) or not asset.is_file():
            return self.application(environ, start_response)

        body = asset.read_bytes()
        content_type = mimetypes.guess_type(asset.name)[0] or "application/octet-stream"
        if asset.name == "manifest.webmanifest":
            content_type = "application/manifest+json"
        headers = [
            ("Content-Type", content_type + ("; charset=utf-8" if content_type.startswith(("text/", "application/javascript")) else "")),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-cache" if path == "/" else "public, max-age=3600"),
            ("X-Content-Type-Options", "nosniff"),
            ("X-Frame-Options", "DENY"),
            ("Referrer-Policy", "strict-origin-when-cross-origin"),
            ("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"),
        ]
        start_response("200 OK", headers)
        return [body]
