"""
Password hashing and signed session tokens.

Deliberately stdlib-only (hashlib + hmac) so it runs with no extra
dependencies. PBKDF2-HMAC-SHA256 is an acceptable password KDF; if you
later add a dependency, argon2id (argon2-cffi) is the stronger choice and
verify_password below can transparently upgrade old hashes on next login.

Sessions are stateless: a signed, expiring token carried in an httponly
cookie. The signature uses SECRET_KEY, so tampering (e.g. swapping a
patient id) is rejected instead of trusted.
"""
import base64
import hashlib
import hmac
import json
import os
import time
from typing import Optional

from app.core.config import settings

# --- Password hashing -------------------------------------------------------

_PBKDF2_ALGO = "sha256"
_PBKDF2_ITERATIONS = 240_000
_SALT_BYTES = 16


def hash_password(password: str) -> str:
    """Return a self-describing hash: pbkdf2_sha256$<iterations>$<salt>$<hash>."""
    salt = os.urandom(_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(_PBKDF2_ALGO, password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_{_PBKDF2_ALGO}${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time verify against a stored hash. Returns False on any malformed input."""
    if not stored or "$" not in stored:
        return False
    try:
        algo_label, iter_s, salt_hex, hash_hex = stored.split("$")
        algo = algo_label.replace("pbkdf2_", "")
        iterations = int(iter_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False
    candidate = hashlib.pbkdf2_hmac(algo, password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


# --- Signed session tokens --------------------------------------------------

def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _sign(payload_b64: str) -> str:
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return _b64(sig)


def create_session_token(subject_id: int, role: str, kind: str = "staff") -> str:
    """kind is 'staff' or 'patient' — keeps the two session types from being interchangeable."""
    expires = int(time.time()) + settings.SESSION_EXPIRE_MINUTES * 60
    payload = {"sub": subject_id, "role": role, "kind": kind, "exp": expires}
    payload_b64 = _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    return f"{payload_b64}.{_sign(payload_b64)}"


def read_session_token(token: str, expected_kind: str) -> Optional[dict]:
    """Return the payload dict if the token is well-formed, unexpired, correctly
    signed, and of the expected kind. Otherwise None."""
    if not token or token.count(".") != 1:
        return None
    payload_b64, sig = token.split(".")
    if not hmac.compare_digest(sig, _sign(payload_b64)):
        return None
    try:
        payload = json.loads(_unb64(payload_b64))
    except (ValueError, TypeError):
        return None
    if payload.get("kind") != expected_kind:
        return None
    if int(payload.get("exp", 0)) < int(time.time()):
        return None
    return payload
