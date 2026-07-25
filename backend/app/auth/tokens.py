"""Opaque token generation and hashing.

We hand out a high-entropy random token to the client and store only its
SHA-256 in Mongo, so a database leak does not expose live session or invite
tokens. Lookups hash the presented token and match on the stored digest.
"""

from __future__ import annotations

import hashlib
import secrets


def new_token(n_bytes: int = 32) -> str:
    """Return a URL-safe random token (the raw secret shown to the client once)."""
    return secrets.token_urlsafe(n_bytes)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
