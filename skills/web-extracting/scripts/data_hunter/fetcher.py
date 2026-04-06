"""Lightweight HTTP fetcher for Tier 1 (simple) pages."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class SimpleFetcher:
    """Tier 1: Fetch HTML directly via httpx, no browser needed."""

    def __init__(self, config: dict[str, Any]):
        analyzer_cfg = config.get("analyzer", {})
        self._timeout = analyzer_cfg.get("timeout", 15)
        self._user_agent = analyzer_cfg.get(
            "user_agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )

    async def fetch(self, url: str) -> str:
        """Fetch HTML content from URL.

        Args:
            url: Target URL.

        Returns:
            HTML string.

        Raises:
            httpx.HTTPError: On network failure.
        """
        async with httpx.AsyncClient(
            timeout=self._timeout,
            follow_redirects=True,
            headers={"User-Agent": self._user_agent},
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            logger.info("httpx 获取成功: %s (HTTP %d, %d bytes)", url, response.status_code, len(response.text))
            return response.text
