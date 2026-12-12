"""Password hashing helpers for BGAP POS v6 (stdlib only)."""
import base64
import hashlib
import hmac
import os

ITERATIONS = 310_000

def hash_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < 6:
        raise ValueError("Password minimal 6 karakter.")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(ITERATIONS, base64.b64encode(salt).decode(), base64.b64encode(digest).decode())

def verify_password(password: str, stored: str) -> bool:
    if not stored:
        return False
    if stored.startswith("pbkdf2_sha256$"):
        try:
            _, rounds, salt_b64, digest_b64 = stored.split("$")
            expected = base64.b64decode(digest_b64)
            actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.b64decode(salt_b64), int(rounds))
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False
    # Backward compatibility for v5 plaintext accounts; upgraded after successful login.
    return hmac.compare_digest(str(stored), str(password))

def needs_rehash(stored: str) -> bool:
    return not str(stored or "").startswith("pbkdf2_sha256$")
