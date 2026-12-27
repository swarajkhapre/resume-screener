import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from functools import lru_cache

_N, _R, _P = 2**14, 8, 1


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return "scrypt$" + "$".join(base64.b64encode(b).decode() for b in (salt, _derive(password, salt)))


@lru_cache(maxsize=1)
def _nobody() -> str:
    return hash_password(secrets.token_hex())


def check_password(password: str, stored: str | None) -> bool:
    """With no stored hash it still does the work, so timing doesn't reveal which emails exist."""
    _, salt, want = (stored or _nobody()).split("$")
    same = hmac.compare_digest(_derive(password, base64.b64decode(salt)), base64.b64decode(want))
    return same and stored is not None


def new_token(prefix: str = "") -> tuple[str, str]:
    """(the secret to hand out, the hash to store)"""
    token = prefix + secrets.token_urlsafe(32)
    return token, token_hash(token)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class RateLimiter:
    """Sliding window in memory. Enough for one process; several would need a shared store."""

    def __init__(self):
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, bucket: str, who: str, limit: int, seconds: float) -> bool:
        now = time.monotonic()
        with self._lock:
            if len(self._hits) > 10_000:
                self._hits = {k: q for k, q in self._hits.items() if q and now - q[-1] < 3600}
            q = self._hits.setdefault((bucket, who), deque())
            while q and now - q[0] > seconds:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True
