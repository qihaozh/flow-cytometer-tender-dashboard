"""Polite HTTP session: rate limiting, retries with backoff."""
from __future__ import annotations

import logging
import random
import time

import requests

log = logging.getLogger(__name__)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")


class RateLimited(Exception):
    """Raised when a site signals throttling; triggers a long backoff."""


class PoliteSession:
    def __init__(self, min_delay: float = 1.5, max_delay: float = 3.0, retries: int = 4,
                 timeout: float = 30.0, rate_limit_wait: float = 60.0):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
        self.min_delay, self.max_delay = min_delay, max_delay
        self.retries, self.timeout = retries, timeout
        self.rate_limit_wait = rate_limit_wait
        self._last = 0.0

    def _wait(self):
        delay = random.uniform(self.min_delay, self.max_delay)
        elapsed = time.monotonic() - self._last
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last = time.monotonic()

    def request(self, method: str, url: str, check=None, **kw) -> requests.Response:
        """`check(resp)` may raise RateLimited to force a long backoff and retry."""
        kw.setdefault("timeout", self.timeout)
        last_exc: Exception | None = None
        for attempt in range(self.retries + 1):
            self._wait()
            try:
                r = self.s.request(method, url, **kw)
                if r.status_code in (429, 502, 503, 504):
                    raise RateLimited(f"HTTP {r.status_code}")
                r.raise_for_status()
                if check:
                    check(r)
                return r
            except RateLimited as e:
                last_exc = e
                if attempt == self.retries:
                    break
                wait = self.rate_limit_wait * (attempt + 1)
                log.warning("rate limited (%s) on %s; sleeping %ss", e, url, wait)
                time.sleep(wait)
            except requests.RequestException as e:
                last_exc = e
                wait = 5 * 2 ** attempt
                log.warning("request error %s on %s; retry in %ss", e, url, wait)
                time.sleep(wait)
        if isinstance(last_exc, RateLimited):
            raise last_exc
        raise RuntimeError(f"giving up on {url}: {last_exc}")

    def get(self, url, **kw):
        return self.request("GET", url, **kw)

    def post(self, url, **kw):
        return self.request("POST", url, **kw)
