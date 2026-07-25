"""Argon2id password hashing and a user-enumeration-resistant verify helper.

``verify_password`` always runs a hash comparison — even for a missing user — so
login timing does not reveal whether an email exists (callers pass a throwaway
hash for unknown emails). Policy: minimum 12 characters.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError

MIN_PASSWORD_LENGTH = 12

_hasher = PasswordHasher()

# A precomputed hash of a random value. verify_password() compares against this
# when no real hash is available, keeping timing constant for unknown emails.
_DUMMY_HASH = _hasher.hash("x" * 24 + "dummy-enumeration-guard")


class WeakPasswordError(ValueError):
    """Raised when a password fails the strength policy."""


def validate_password_strength(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPasswordError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
        )


def hash_password(password: str) -> str:
    validate_password_strength(password)
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    """Constant-ish-time verify. Returns False for a missing hash but still
    performs a comparison so timing does not leak account existence."""
    target = password_hash or _DUMMY_HASH
    try:
        _hasher.verify(target, password)
    except (VerifyMismatchError, VerificationError):
        return False
    return password_hash is not None


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)
