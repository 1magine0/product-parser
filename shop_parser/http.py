"""HTTP-клієнт: паузи між запитами, повтори при збоях, повага до robots.txt."""
from __future__ import annotations

import logging
import threading
import time
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

log = logging.getLogger(__name__)

DEFAULT_UA = "ShopProductParser/1.0 (portfolio demo; polite crawler)"


class RobotsDisallowed(Exception):
    """robots.txt сайту забороняє цю сторінку."""


class Fetcher:
    def __init__(self, delay: float = 0.5, timeout: float = 20, retries: int = 3,
                 user_agent: str = DEFAULT_UA, respect_robots: bool = True):
        self.delay = max(0.0, delay)
        self.timeout = timeout
        self.user_agent = user_agent
        self.respect_robots = respect_robots
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent,
            "Accept-Language": "uk,en;q=0.8",
        })
        retry = Retry(total=retries, connect=retries, read=retries, backoff_factor=1.0,
                      status_forcelist=(429, 500, 502, 503, 504), allowed_methods=("GET", "HEAD"),
                      respect_retry_after_header=True, raise_on_status=False)
        adapter = HTTPAdapter(max_retries=retry, pool_maxsize=16)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self._lock = threading.Lock()
        self._next_slot = 0.0
        self._robots: dict[str, RobotFileParser | None] = {}
        self.requests_made = 0

    # --- ввічливість ----------------------------------------------------------------
    def _wait_turn(self) -> None:
        """Рівномірні паузи між запитами, навіть коли працює кілька потоків."""
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_slot)
            self._next_slot = start + self.delay
            self.requests_made += 1
        if start > now:
            time.sleep(start - now)

    def _robots_for(self, url: str) -> RobotFileParser | None:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        with self._lock:
            if origin in self._robots:
                return self._robots[origin]
        rp: RobotFileParser | None = RobotFileParser()
        try:
            self._wait_turn()
            r = self.session.get(origin + "/robots.txt", timeout=self.timeout)
            if r.status_code in (401, 403):
                rp.disallow_all = True
            elif r.status_code >= 400:
                rp.allow_all = True
            else:
                rp.parse(r.text.splitlines())
        except requests.RequestException as e:
            log.warning("robots.txt на %s не прочитано (%s), продовжую обережно", origin, e)
            rp = None
        with self._lock:
            self._robots[origin] = rp
        return rp

    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        rp = self._robots_for(url)
        return True if rp is None else rp.can_fetch(self.user_agent, url)

    def crawl_delay(self, url: str) -> float | None:
        rp = self._robots_for(url) if self.respect_robots else None
        if rp is None:
            return None
        d = rp.crawl_delay(self.user_agent)
        return float(d) if d is not None else None

    # --- запити ---------------------------------------------------------------------
    def get(self, url: str, stream: bool = False) -> requests.Response:
        if not self.allowed(url):
            raise RobotsDisallowed(url)
        self._wait_turn()
        r = self.session.get(url, timeout=self.timeout, stream=stream)
        r.raise_for_status()
        return r

    def get_text(self, url: str) -> str:
        r = self.get(url)
        if not r.encoding or (r.encoding.lower() == "iso-8859-1" and "charset" not in
                              r.headers.get("Content-Type", "").lower()):
            r.encoding = r.apparent_encoding or "utf-8"
        return r.text
