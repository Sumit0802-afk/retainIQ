"""Password hashing, session tokens, encryption of stored secrets, and limits on repeated attempts."""

import base64
import hashlib
import hmac
import re
import secrets
import struct
import threading
import time
from collections import deque

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

# Argon2id is slow and needs memory on purpose, so a stolen hash is expensive to guess. These are OWASP's suggested costs.
_argon2 = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1, type=Type.ID)
# Each check takes 19 MB. Without this, many logins at once could use up a small server's memory.
_hashing = threading.BoundedSemaphore(4)
_SCRYPT_MEMORY = 64 * 1024 * 1024


def hash_password(password: str) -> str:
    """The salt is random, so two people with the same password get different hashes."""
    with _hashing:
        return _argon2.hash(password)


def _matches_scrypt(password: str, stored: str) -> bool:
    """Passwords saved before Argon2id. Each one is replaced the next time its owner signs in."""
    _, n, r, p, salt, expected = stored.split("$")
    actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), maxmem=_SCRYPT_MEMORY)
    return hmac.compare_digest(actual, base64.b64decode(expected))


# Checked when an email is unknown, so the reply takes as long as it does for a real account.
_UNKNOWN_USER_HASH = hash_password(secrets.token_urlsafe(16))


def verify_password(password: str, stored: str | None) -> bool:
    checked = stored or _UNKNOWN_USER_HASH
    with _hashing:
        try:
            correct = _matches_scrypt(password, checked) if checked.startswith("scrypt$") else _argon2.verify(checked, password)
        except (VerificationError, InvalidHashError):
            correct = False
    return correct and stored is not None


def needs_new_hash(stored: str) -> bool:
    """True for scrypt, and for Argon2id with lower costs than today's."""
    return not stored.startswith("$argon2id$") or _argon2.check_needs_rehash(stored)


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


ENCRYPTED = "enc1:"


def _cipher(key: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(key.encode()).digest()))


def encrypt(value: str, key: str) -> str:
    return ENCRYPTED + _cipher(key).encrypt(value.encode()).decode()


def decrypt(value: str, key: str) -> str:
    try:
        return _cipher(key).decrypt(value.removeprefix(ENCRYPTED).encode()).decode()
    except InvalidToken as error:
        raise ValueError("A stored secret can't be read. DATA_ENCRYPTION_KEY is missing, or isn't the one it was saved with.") from error


class Limiter:
    """Counts attempts and blocks after too many. Counts are kept in memory, so restarting the API clears them."""

    # Every limiter, so that tests can start from zero.
    all: list["Limiter"] = []
    # Someone who invents a new key for each request must not be able to fill the memory.
    MAX_KEYS = 20_000

    def __init__(self, attempts: int = 5, window_seconds: int = 15 * 60):
        self.attempts = attempts
        self.window = window_seconds
        self._times: dict[tuple[str, ...], deque[float]] = {}
        self._lock = threading.Lock()
        self._next_sweep = 0.0
        Limiter.all.append(self)

    def _recent(self, key: tuple[str, ...]) -> deque[float]:
        times = self._times.get(key)
        if times is None:
            return deque()
        cutoff = time.monotonic() - self.window
        while times and times[0] <= cutoff:
            times.popleft()
        if not times:
            del self._times[key]
        return times

    def is_blocked(self, key: tuple[str, ...]) -> bool:
        with self._lock:
            return len(self._recent(key)) >= self.attempts

    def record(self, key: tuple[str, ...]) -> None:
        with self._lock:
            self._add(key)

    def allow(self, key: tuple[str, ...]) -> bool:
        """Counts this attempt, unless the limit is reached already."""
        with self._lock:
            if len(self._recent(key)) >= self.attempts:
                return False
            self._add(key)
            return True

    def retry_after(self, key: tuple[str, ...]) -> int:
        """Seconds until the next attempt is allowed."""
        with self._lock:
            times = self._recent(key)
            return max(1, int(times[0] + self.window - time.monotonic()) + 1) if len(times) >= self.attempts else 0

    def clear(self, key: tuple[str, ...] | None = None) -> None:
        with self._lock:
            if key is None:
                self._times.clear()
            else:
                self._times.pop(key, None)

    def _add(self, key: tuple[str, ...]) -> None:
        now = time.monotonic()
        # No more times than the limit are ever needed.
        self._times.setdefault(key, deque(maxlen=self.attempts)).append(now)
        if len(self._times) > self.MAX_KEYS or now >= self._next_sweep:
            self._next_sweep = now + 60
            for old in list(self._times):
                self._recent(old)
            while len(self._times) > self.MAX_KEYS:
                self._times.pop(next(iter(self._times)))


# Wrong passwords for one login from one address, and for one login from anywhere.
login_limiter = Limiter()
account_limiter = Limiter(attempts=50)
# Wrong passwords from one address, whichever logins it tries. Stops one password from being tried on many accounts.
address_limiter = Limiter(attempts=30)
two_factor_limiter = Limiter()
# Signups, username checks and requests for codes, by address.
request_limiter = Limiter(attempts=120)
# Every request, by address. Opening a page takes about 10.
api_limiter = Limiter(attempts=600, window_seconds=60)
upload_limiter = Limiter(attempts=120)
# Each question costs money, so there is a limit per person and one per company.
ai_limiter = Limiter(attempts=30, window_seconds=5 * 60)
ai_company_limiter = Limiter(attempts=500, window_seconds=24 * 3600)
export_limiter = Limiter(attempts=60, window_seconds=3600)
training_limiter = Limiter(attempts=10, window_seconds=3600)
