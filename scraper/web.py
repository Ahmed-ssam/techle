"""Polite page fetching: robots.txt first, a pause between requests, a size cap."""

import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "electronics-hub-bot/0.2"
PAUSE_SECONDS = 2.0
MAX_BYTES = 5_000_000


class Fetcher:
    """Fetches pages from sites that allow it, one request at a time per site."""

    def __init__(self, client: httpx.Client | None = None, pause: float = PAUSE_SECONDS):
        self.client = client or httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=20.0, follow_redirects=True
        )
        self.pause = pause
        self._robots: dict[str, RobotFileParser | None] = {}
        self._last: dict[str, float] = {}

    def _rules(self, root: str) -> RobotFileParser | None:
        """The site's robots.txt. None means we could not read it, so we stay out."""
        if root not in self._robots:
            rules: RobotFileParser | None = RobotFileParser()
            try:
                response = self.client.get(f"{root}/robots.txt")
                if response.status_code == 200:
                    rules.parse(response.text.splitlines())
                elif response.status_code in (404, 410):
                    rules.parse([])  # no robots.txt, everything is allowed
                else:
                    rules = None
            except httpx.HTTPError:
                rules = None
            self._robots[root] = rules
        return self._robots[root]

    def get(self, url: str) -> httpx.Response:
        """Fetch one page, or raise ValueError with a reason that can be printed."""
        parts = urlparse(url)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise ValueError("not a valid http(s) address")
        root = f"{parts.scheme}://{parts.netloc}"

        rules = self._rules(root)
        if rules is None:
            raise ValueError("robots.txt could not be read, skipped")
        if not rules.can_fetch(USER_AGENT, url):
            raise ValueError("robots.txt does not allow this page, skipped")

        pause = max(self.pause, float(rules.crawl_delay(USER_AGENT) or 0))
        wait = self._last.get(root, 0) + pause - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            response = self.client.get(url)
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ValueError(f"HTTP {error.response.status_code}") from error
        except httpx.HTTPError as error:
            raise ValueError(f"could not be reached ({type(error).__name__})") from error
        finally:
            self._last[root] = time.monotonic()
        if len(response.content) > MAX_BYTES:
            raise ValueError("the page is too large, skipped")
        return response
