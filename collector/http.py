"""One polite HTTP client: named user agent, robots.txt, a delay per host."""
from __future__ import annotations

import time
from urllib.parse import urlsplit

import requests
from protego import Protego

USER_AGENT = "HastingsWhatsOn/1.0 (personal weekly events collector)"
DELAY = 1.0


class RobotsDenied(RuntimeError):
    pass


class Client:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.robots: dict[str, Protego | None] = {}
        self.last: dict[str, float] = {}

    def _wait(self, host: str, delay: float) -> None:
        pause = self.last.get(host, 0) + delay - time.monotonic()
        if pause > 0:
            time.sleep(pause)
        self.last[host] = time.monotonic()

    def _rules(self, scheme: str, host: str) -> Protego | None:
        if host not in self.robots:
            self._wait(host, DELAY)
            r = self.session.get(f"{scheme}://{host}/robots.txt", timeout=40)
            if r.status_code >= 500:
                raise RobotsDenied(f"{host}: robots.txt returned {r.status_code}")
            self.robots[host] = Protego.parse(r.text) if r.ok else None
        return self.robots[host]

    def get(self, url: str, owner_approved: bool = False) -> requests.Response:
        """owner_approved skips robots.txt. Only hip.py uses it, for the calendar feeds
        the repo owner chose to subscribe to (see README)."""
        parts = urlsplit(url)
        rules = None if owner_approved else self._rules(parts.scheme, parts.netloc)
        delay = DELAY
        if rules:
            if not rules.can_fetch(url, USER_AGENT):
                raise RobotsDenied(f"robots.txt disallows {url}")
            delay = max(delay, min(rules.crawl_delay(USER_AGENT) or 0, 10))
        for attempt in (1, 2):
            self._wait(parts.netloc, delay)
            try:
                r = self.session.get(url, timeout=60)
                if r.status_code < 500 or attempt == 2:
                    break
            except requests.RequestException:
                if attempt == 2:
                    raise
            time.sleep(5)
        r.raise_for_status()
        if "charset" not in r.headers.get("content-type", "").lower():
            r.encoding = "utf-8"
        return r
