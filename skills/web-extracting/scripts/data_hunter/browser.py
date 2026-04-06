"""Page detection utilities for HTML analysis.

Browser control is now handled by Chrome DevTools MCP / Playwright MCP.
This module provides HTML-based detection helpers for the MCP workflow.
"""

from __future__ import annotations

import re
from typing import Any

# Selectors for detecting login walls and paywalls
LOGIN_WALL_SELECTORS = [
    "[class*='login-wall']",
    "[class*='signin-wall']",
    "[class*='sign-in-wall']",
    "[class*='auth-wall']",
    "[class*='paywall']",
    "[class*='subscribe-to-read']",
    "[class*='login-required']",
    "[class*='login-overlay']",
    "[class*='registration-wall']",
    "[class*='membership-prompt']",
]

# Selectors for cookie consent banners
COOKIE_CONSENT_SELECTORS = [
    "[class*='cookie-banner']",
    "[class*='cookie-consent']",
    "[class*='cookie-notice']",
    "[class*='cookie-popup']",
    "[id*='cookie']",
    "[class*='consent-banner']",
    "[class*='gdpr']",
    "[class*='cc-banner']",
    "[id*='consent']",
]


def detect_login_wall_in_html(html: str) -> dict[str, Any] | None:
    """Detect login/paywall indicators in static HTML.

    Args:
        html: HTML string to analyze.

    Returns:
        Dict with detection info, or None if no wall detected.
    """
    html_lower = html.lower()
    for selector in LOGIN_WALL_SELECTORS:
        # Convert CSS selector to simple string match
        keyword = selector.replace("[class*='", "").replace("']", "").replace("-", " ")
        if keyword in html_lower:
            return {
                "type": "login_wall",
                "indicator": selector,
                "message": "检测到登录墙或付费墙，请在浏览器中手动登录后重试。",
            }
    return None


def detect_cookie_consent_in_html(html: str) -> list[str]:
    """Detect cookie consent banners in static HTML.

    Args:
        html: HTML string to analyze.

    Returns:
        List of matching selector patterns found.
    """
    found = []
    html_lower = html.lower()
    for selector in COOKIE_CONSENT_SELECTORS:
        keyword = selector.replace("[class*='", "").replace("']", "").replace("[id*='", "").replace("']", "")
        if keyword in html_lower:
            found.append(selector)
    return found


def detect_hidden_content(html: str) -> dict[str, Any] | None:
    """Detect if page content might be hidden behind login/auth.

    Args:
        html: HTML string to analyze.

    Returns:
        Dict with info if hidden content suspected, or None.
    """
    text = re.sub(r"<[^>]+>", "", html).strip()
    html_length = len(html)
    # Large HTML but very little visible text
    if html_length > 5000 and len(text) < 200:
        return {
            "type": "hidden_content",
            "message": "页面内容可能被隐藏（HTML 较长但可见文本很短），可能需要登录。",
        }
    return None
