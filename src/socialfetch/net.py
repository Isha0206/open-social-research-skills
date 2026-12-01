"""HTTP client with a polite, cross-process rate limiter.

Agents usually call the CLI once per profile, so an in-memory limiter would not space requests
across calls. The per-host schedule therefore lives in a small JSON file guarded by a file lock.
"""

from __future__ import annotations

import json
import os
import random
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests

from socialfetch.errors import NetworkError

DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
)

# Minimum seconds between two requests to the same host. Anonymous Instagram answers
# 401 "Please wait a few minutes" when hit faster than roughly one request per 15-30 s.
DEFAULT_INTERVALS: dict[str, float] = {
    "instagram.com": 15.0,
    "tiktok.com": 4.0,
    "youtube.com": 1.0,
    "bsky.app": 0.5,
    "facebook.com": 1.0,
}
FALLBACK_INTERVAL = 1.0


def data_dir() -> Path:
    if base := os.environ.get("SOCIALFETCH_CACHE_DIR"):
        return Path(base)
    if xdg := os.environ.get("XDG_CACHE_HOME"):
        return Path(xdg) / "socialfetch"
    return Path.home() / ".cache" / "socialfetch"


def interval_for(host: str, override: float | None = None) -> float:
    if override is not None:
        return override
    if env := os.environ.get("SOCIALFETCH_DELAY"):
        return float(env)
    for suffix, seconds in DEFAULT_INTERVALS.items():
        if host == suffix or host.endswith("." + suffix):
            return seconds
    return FALLBACK_INTERVAL


class RateLimiter:
    def __init__(
        self,
        state_file: Path,
        jitter: float = 0.25,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
    ):
        self.state_file = state_file
        self.jitter = jitter
        self.sleep = sleep
        self.clock = clock

    @contextmanager
    def _locked_state(self) -> Iterator[dict]:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_file.with_suffix(".lock"), "a+") as lock:
            try:
                import fcntl

                fcntl.flock(lock, fcntl.LOCK_EX)
            except ImportError:  # Windows: best effort without a lock
                pass
            try:
                state = json.loads(self.state_file.read_text()) if self.state_file.exists() else {}
            except (OSError, ValueError):
                state = {}
            yield state
            tmp = self.state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(state))
            os.replace(tmp, self.state_file)

    def reserve(self, host: str, interval: float) -> float:
        """Book the next free slot for `host` and return how long to wait for it."""
        with self._locked_state() as state:
            now = self.clock()
            last = float(state.get(host, 0.0))
            spacing = interval * (1 + random.uniform(-self.jitter, self.jitter)) if interval else 0.0
            slot = max(now, last + spacing)
            state[host] = slot
        return max(0.0, slot - now)

    def wait(self, host: str, interval: float) -> None:
        delay = self.reserve(host, interval)
        if delay > 0:
            self.sleep(delay)


@dataclass
class Response:
    status: int
    text: str
    url: str
    headers: dict = field(default_factory=dict)

    def json(self):
        return json.loads(self.text)


class HttpClient:
    def __init__(
        self,
        *,
        delay: float | None = None,
        limiter: RateLimiter | None = None,
        user_agent: str = DEFAULT_UA,
        timeout: float = 25.0,
    ):
        self.delay = delay
        self.limiter = limiter or RateLimiter(data_dir() / "ratelimit.json")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": user_agent, "Accept-Language": "de-CH,de;q=0.9,en;q=0.8,fr;q=0.6,it;q=0.5"}
        )

    def get(
        self,
        url: str,
        *,
        params: dict | None = None,
        headers: dict | None = None,
        cookies: dict | None = None,
        impersonate: bool = False,
    ) -> Response:
        host = urlparse(url).hostname or ""
        self.limiter.wait(host, interval_for(host, self.delay))
        if impersonate:
            # Browser-like TLS fingerprint; some platforms (TikTok) block plain Python clients.
            try:
                from curl_cffi import requests as curl_requests
            except ImportError:
                curl_requests = None
            if curl_requests is not None:
                try:
                    r = curl_requests.get(
                        url,
                        params=params,
                        headers=headers,
                        cookies=cookies,
                        impersonate="chrome",
                        timeout=self.timeout,
                    )
                except Exception as exc:  # curl_cffi raises its own exception hierarchy
                    raise NetworkError(f"Could not reach {host}: {exc}") from exc
                return Response(r.status_code, r.text, str(r.url), dict(r.headers))
        try:
            r = self.session.get(url, params=params, headers=headers, cookies=cookies, timeout=self.timeout)
        except requests.RequestException as exc:
            raise NetworkError(f"Could not reach {host}: {exc}") from exc
        return Response(r.status_code, r.text, r.url, dict(r.headers))
