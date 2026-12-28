"""Minimal bearer-token security primitives for protected write operations."""

from __future__ import annotations

import hmac
from collections.abc import Mapping


def extract_bearer_token(environ: Mapping[str, object]) -> str | None:
    value = environ.get("HTTP_AUTHORIZATION")
    if not isinstance(value, str):
        return None
    scheme, separator, credentials = value.partition(" ")
    if not separator or scheme.casefold() != "bearer":
        return None
    token = credentials.strip()
    return token or None


def is_authorized(environ: Mapping[str, object], configured_token: str | None) -> bool:
    """Use constant-time comparison; an unset token never authorizes a request."""
    supplied = extract_bearer_token(environ)
    if not configured_token or not supplied:
        return False
    return hmac.compare_digest(supplied.encode("utf-8"), configured_token.encode("utf-8"))
