"""Password hashing and session tokens. Only Python's standard library is used."""

import base64
import hashlib
import hmac
import secrets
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


class LoginLimiter:
    """Blocks password guessing. Counts are kept in memory, so restarting the API clears them."""

    def __init__(self, attempts: int = 5, window_seconds: int = 15 * 60):
        self.attempts = attempts
        self.window = window_seconds
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def is_blocked(self, key: tuple[str, str]) -> bool:
        with self._lock:
            self._forget_old()
            return len(self._failures.get(key, [])) >= self.attempts

    def record_failure(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(time.monotonic())

    def clear(self, key: tuple[str, str] | None = None) -> None:
        with self._lock:
            if key is None:
                self._failures.clear()
            else:
                self._failures.pop(key, None)

    def _forget_old(self) -> None:
        cutoff = time.monotonic() - self.window
        recent = {key: [t for t in times if t > cutoff] for key, times in self._failures.items()}
        self._failures = {key: times for key, times in recent.items() if times}


login_limiter = LoginLimiter()
