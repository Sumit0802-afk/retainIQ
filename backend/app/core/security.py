"""Password hashing and session tokens. Only Python's standard library is used."""

import base64
import hashlib
import hmac
import re
import secrets
import struct
import threading
import time

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# scrypt is slow on purpose, so a stolen hash is expensive to guess. These are OWASP's suggested costs.
_N, _R, _P = 2**15, 8, 3
_MAX_MEMORY = 64 * 1024 * 1024


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=_MAX_MEMORY)


def hash_password(password: str) -> str:
    """The salt is random, so two people with the same password get different hashes."""
    salt = secrets.token_bytes(16)
    encode = lambda raw: base64.b64encode(raw).decode()
    return f"scrypt${_N}${_R}${_P}${encode(salt)}${encode(_scrypt(password, salt, _N, _R, _P))}"


# Checked when an email is unknown, so the reply takes as long as it does for a real account.
_UNKNOWN_USER_HASH = hash_password(secrets.token_urlsafe(16))


def verify_password(password: str, stored: str | None) -> bool:
    _, n, r, p, salt, expected = (stored or _UNKNOWN_USER_HASH).split("$")
    actual = _scrypt(password, base64.b64decode(salt), int(n), int(r), int(p))
    return hmac.compare_digest(actual, base64.b64decode(expected)) and stored is not None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """Tokens are long and random, so a fast hash is enough."""
    return hashlib.sha256(token.encode()).hexdigest()


def new_code() -> str:
    """Six random digits."""
    return f"{secrets.randbelow(1_000_000):06d}"


def password_problems(password: str, *personal: str) -> list[str]:
    """What is missing from a new password. The website shows the same rules while someone types."""
    problems = []
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        problems.append(f"{MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters")
    for pattern, name in ((r"[a-z]", "a small letter"), (r"[A-Z]", "a capital letter"), (r"\d", "a number"), (r"[^A-Za-z0-9\s]", "a symbol")):
        if not re.search(pattern, password):
            problems.append(name)
    if any(len(word) >= 4 and word.lower() in password.lower() for word in personal):
        problems.append("nothing from your username or email")
    return problems


TOTP_SECONDS = 30


def new_totp_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def totp_code(secret: str, step: int) -> str:
    """The code an authenticator app shows for this 30-second step (RFC 6238)."""
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def matching_totp_step(secret: str, code: str, now: float | None = None) -> int | None:
    """The step a code belongs to. One step either side is allowed, because phone clocks drift."""
    current = int((time.time() if now is None else now) // TOTP_SECONDS)
    return next((step for step in (current, current - 1, current + 1) if hmac.compare_digest(totp_code(secret, step), code)), None)


class Limiter:
    """Counts attempts and blocks after too many. Counts are kept in memory, so restarting the API clears them."""

    def __init__(self, attempts: int = 5, window_seconds: int = 15 * 60):
        self.attempts = attempts
        self.window = window_seconds
        self._failures: dict[tuple[str, ...], list[float]] = {}
        self._lock = threading.Lock()

    def is_blocked(self, key: tuple[str, ...]) -> bool:
        with self._lock:
            self._forget_old()
            return len(self._failures.get(key, [])) >= self.attempts

    def record(self, key: tuple[str, ...]) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(time.monotonic())

    def clear(self, key: tuple[str, ...] | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)

    def _forget_old(self) -> None:
        cutoff = time.monotonic() - self.window
        recent = {key: [t for t in times if t > cutoff] for key, times in self._failures.items()}
        self._failures = {key: times for key, times in recent.items() if times}


# Wrong passwords for one login from one address, and for one login from anywhere.
login_limiter = Limiter()
account_limiter = Limiter(attempts=50)
two_factor_limiter = Limiter()
# Signups, username checks and requests for codes, by address.
request_limiter = Limiter(attempts=120)
