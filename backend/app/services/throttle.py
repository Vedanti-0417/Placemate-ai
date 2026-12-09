"""Brute-force protection for login: too many failures for one email => temporary lock.

Limits of this design (say so in the viva):
- In memory, so it resets on restart and is per server process. Production would use Redis.
- Keyed by email, so someone could deliberately lock a victim out for 15 minutes.
  That is the usual trade-off; the alternative (key by IP) is weaker behind shared proxies.
"""
import time

from fastapi import HTTPException, status

from ..config import settings


class LoginThrottle:
    def __init__(self):
        self._fails: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        cutoff = time.monotonic() - settings.login_window_seconds
        recent = [t for t in self._fails.get(key, []) if t > cutoff]
        if recent:
            self._fails[key] = recent
        else:
            self._fails.pop(key, None)
        return recent

    def check(self, key: str) -> None:
        recent = self._recent(key)
        if len(recent) >= settings.login_max_failures:
            wait = int(recent[0] + settings.login_window_seconds - time.monotonic()) + 1
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed attempts. Try again in {max(wait, 1) // 60 + 1} minute(s).",
                headers={"Retry-After": str(max(wait, 1))},
            )

    def record_failure(self, key: str) -> None:
        if len(self._fails) > 5000:  # memory guard against floods of random emails
            self._fails.clear()
        self._fails.setdefault(key, []).append(time.monotonic())

    def reset(self, key: str) -> None:
        self._fails.pop(key, None)

    def clear(self) -> None:  # used by tests
        self._fails.clear()


login_throttle = LoginThrottle()
