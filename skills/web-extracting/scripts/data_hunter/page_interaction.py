"""Page interaction handlers for dynamic content."""

from __future__ import annotations

import logging
from typing import Any

from playwright.async_api import Page

logger = logging.getLogger(__name__)


class PageInteractor:
    """Handle dynamic page interactions: scroll, expand, paginate."""

    def __init__(self, config: dict[str, Any]):
        interaction_cfg = config.get("interaction", {})
        self._max_scrolls = interaction_cfg.get("max_scrolls", 50)
        self._scroll_delay_ms = interaction_cfg.get("scroll_delay_ms", 2000)
        self._load_more_selectors = interaction_cfg.get("load_more_selectors", [])
        self._expand_selectors = interaction_cfg.get("expand_selectors", [])
        self._pagination_max_pages = interaction_cfg.get("pagination_max_pages", 10)
        self._pagination_next_selector = interaction_cfg.get("pagination_next_selector", "")

    async def handle_dynamic_content(
        self,
        page: Page,
        enable_scroll: bool = False,
        enable_expand: bool = False,
        enable_paginate: bool = False,
    ) -> dict[str, int]:
        """Handle all dynamic content interactions.

        Returns:
            Stats dict with scrolls, expansions, pages, load_more_clicks counts.
        """
        stats = {"scrolls": 0, "expansions": 0, "pages": 0, "load_more_clicks": 0}

        if enable_expand:
            stats["expansions"] = await self.expand_content(page, self._expand_selectors)
            if stats["expansions"]:
                logger.info("展开了 %d 个折叠内容", stats["expansions"])

        if enable_scroll:
            stats["load_more_clicks"] = await self.click_load_more(page, self._load_more_selectors)
            if stats["load_more_clicks"]:
                logger.info("点击了 %d 次'加载更多'", stats["load_more_clicks"])
            stats["scrolls"] = await self.handle_infinite_scroll(page, self._max_scrolls, self._scroll_delay_ms)
            if stats["scrolls"]:
                logger.info("滚动了 %d 次", stats["scrolls"])

        if enable_paginate:
            stats["pages"] = await self.handle_pagination(page, self._pagination_next_selector, self._pagination_max_pages)

        return stats

    async def handle_infinite_scroll(self, page: Page, max_scrolls: int = 50, delay_ms: int = 2000) -> int:
        """Scroll to the bottom of the page until no new content loads.

        Returns:
            Number of scrolls performed.
        """
        prev_height = await page.evaluate("document.body.scrollHeight")
        scrolls = 0

        for _ in range(max_scrolls):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(delay_ms)
            new_height = await page.evaluate("document.body.scrollHeight")
            scrolls += 1
            if new_height == prev_height:
                # Check once more after a longer wait
                await page.wait_for_timeout(delay_ms)
                final_height = await page.evaluate("document.body.scrollHeight")
                if final_height == new_height:
                    break
                prev_height = final_height
            else:
                prev_height = new_height

        return scrolls

    async def click_load_more(self, page: Page, selectors: list[str], max_clicks: int = 20) -> int:
        """Find and click 'Load more' buttons.

        Returns:
            Number of clicks performed.
        """
        clicks = 0
        for selector in selectors:
            for _ in range(max_clicks):
                try:
                    # Use Playwright's text-based selector syntax
                    element = await page.query_selector(selector)
                    if not element:
                        break
                    visible = await element.is_visible()
                    if not visible:
                        break
                    await element.click()
                    clicks += 1
                    await page.wait_for_timeout(1500)
                except Exception:
                    break
        return clicks

    async def expand_content(self, page: Page, selectors: list[str]) -> int:
        """Click 'Read more' / 'Expand' elements.

        Returns:
            Number of elements expanded.
        """
        expansions = 0
        for selector in selectors:
            try:
                elements = await page.query_selector_all(selector)
                for element in elements:
                    try:
                        visible = await element.is_visible()
                        if visible:
                            await element.click()
                            expansions += 1
                            await page.wait_for_timeout(500)
                    except Exception:
                        continue
            except Exception:
                continue
        return expansions

    async def handle_pagination(self, page: Page, next_selector: str, max_pages: int = 10) -> int:
        """Navigate through paginated content.

        Returns:
            Number of additional pages visited (not counting the first page).
        """
        if not next_selector:
            return 0

        pages_visited = 0
        visited_urls: set[str] = set()
        visited_urls.add(page.url)

        for _ in range(max_pages):
            try:
                next_btn = await page.query_selector(next_selector)
                if not next_btn:
                    break
                visible = await next_btn.is_visible()
                if not visible:
                    break

                # Get the href to check for loops
                href = await next_btn.get_attribute("href")
                if href and href in visited_urls:
                    break

                await next_btn.click()
                await page.wait_for_load_state("networkidle")
                visited_urls.add(page.url)
                pages_visited += 1
            except Exception:
                break

        return pages_visited

    async def detect_infinite_scroll(self, page: Page) -> bool:
        """Heuristic detection of infinite scroll patterns.

        Checks for IntersectionObserver usage and scroll event listeners.
        """
        result = await page.evaluate("""() => {
            // Check for IntersectionObserver in page scripts
            const scripts = document.querySelectorAll('script');
            let hasObserver = false;
            for (const s of scripts) {
                if (s.textContent && s.textContent.includes('IntersectionObserver')) {
                    hasObserver = true;
                    break;
                }
            }

            // Check for common infinite scroll markers
            const hasScrollContainer = document.querySelector(
                '[class*="infinite-scroll"], [class*="infiniteScroll"], ' +
                '[class*="lazy-load"], [class*="lazyLoad"], ' +
                '[data-infinite-scroll]'
            );

            return hasObserver || !!hasScrollContainer;
        }""")
        return bool(result)
