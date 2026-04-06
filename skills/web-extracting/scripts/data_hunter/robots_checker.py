"""robots.txt compliance checker."""

from __future__ import annotations

import logging
import urllib.robotparser
from urllib.parse import urlparse

import httpx

from data_hunter.models import RobotsCheckResult

logger = logging.getLogger(__name__)


class RobotsChecker:
    """Check robots.txt for a given URL before scraping."""

    def __init__(self, user_agent: str = "DataHunter", timeout: int = 10):
        self.user_agent = user_agent
        self.timeout = timeout
        self._cache: dict[str, RobotsCheckResult] = {}

    def _get_domain(self, url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}"

    async def _fetch_robots_txt(self, domain: str) -> str | None:
        """Fetch robots.txt content. Returns None if not found or error."""
        robots_url = f"{domain}/robots.txt"
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(robots_url, follow_redirects=True)
                if resp.status_code == 404:
                    return None
                resp.raise_for_status()
                return resp.text
        except httpx.HTTPError as e:
            logger.warning("Failed to fetch robots.txt for %s: %s", domain, e)
            return None

    async def check_url(self, url: str) -> RobotsCheckResult:
        """Check if the given URL is allowed to be scraped.

        Args:
            url: The target URL to check.

        Returns:
            RobotsCheckResult with allowance info.
        """
        domain = self._get_domain(url)

        # Return cached result if available
        if domain in self._cache:
            cached = self._cache[domain]
            # Re-check the specific path against cached parser
            return RobotsCheckResult(
                url=url,
                allowed=cached.allowed,
                user_agent=self.user_agent,
                crawl_delay=cached.crawl_delay,
                notes=cached.notes,
            )

        robots_txt = await self._fetch_robots_txt(domain)

        if robots_txt is None:
            result = RobotsCheckResult(
                url=url,
                allowed=True,
                user_agent=self.user_agent,
                notes="No robots.txt found (404 or fetch error). Defaulting to allowed.",
            )
            self._cache[domain] = result
            return result

        # Parse robots.txt
        parser = urllib.robotparser.RobotFileParser()
        parser.set_url(f"{domain}/robots.txt")
        parser.parse(robots_txt.splitlines())

        allowed = parser.can_fetch(self.user_agent, url)
        crawl_delay = parser.crawl_delay(self.user_agent)

        # Collect disallowed paths for reference
        disallowed_paths = []
        for entry in parser.entries:
            if entry.rulelines:
                for rule in entry.rulelines:
                    if not rule.allowance:
                        disallowed_paths.append(rule.path)

        notes = "Scraping allowed by robots.txt" if allowed else "Scraping DISALLOWED by robots.txt"
        if crawl_delay is not None:
            notes += f" (crawl-delay: {crawl_delay}s)"

        result = RobotsCheckResult(
            url=url,
            allowed=allowed,
            user_agent=self.user_agent,
            crawl_delay=crawl_delay,
            disallowed_paths=disallowed_paths,
            notes=notes,
        )
        self._cache[domain] = result
        return result

    async def is_allowed(self, url: str) -> bool:
        """Quick check if URL is allowed. Returns True if allowed."""
        result = await self.check_url(url)
        return result.allowed
