"""Page type analyzer - determines which tier to use for extraction."""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from data_hunter.models import PageAnalysisResult

logger = logging.getLogger(__name__)


class PageAnalyzer:
    """Analyze a URL to determine the extraction strategy.

    Tier routing:
    - "simple": Static HTML, can be fetched directly with httpx
    - "complex": Needs browser (JS-rendered, dynamic content)
    - "user_action": Needs user intervention (CAPTCHA, Cloudflare, login)
    """

    def __init__(self, config: dict[str, Any]):
        analyzer_cfg = config.get("analyzer", {})
        self._timeout = analyzer_cfg.get("timeout", 10)
        self._user_agent = analyzer_cfg.get(
            "user_agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        )
        self._cloudflare_indicators = analyzer_cfg.get("cloudflare_indicators", [
            "cf-mitigated",
            "checking your browser",
            "just a moment",
            "please wait",
            "cf-browser-verification",
            "ray id",
        ])
        self._captcha_indicators = analyzer_cfg.get("captcha_indicators", [
            "captcha",
            "hcaptcha",
            "recaptcha",
            "grecaptcha",
            "cf-turnstile",
            "challenge-platform",
        ])
        self._js_render_indicators = analyzer_cfg.get("js_render_indicators", [
            '<div id="app">',
            '<div id="root">',
            "__NEXT_DATA__",
            "__NUXT__",
            "ng-app",
            "data-react-root",
            'id="__vue"',
        ])

    async def analyze(self, url: str) -> PageAnalysisResult:
        """Analyze URL to determine extraction tier.

        Args:
            url: Target URL to analyze.

        Returns:
            PageAnalysisResult with tier decision and any pre-fetched HTML.
        """
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                follow_redirects=True,
                headers={"User-Agent": self._user_agent},
            ) as client:
                response = await client.get(url)
        except httpx.TimeoutException:
            return PageAnalysisResult(
                tier="complex",
                reason="请求超时，可能需要浏览器访问",
                status_code=0,
                needs_browser=True,
                detected_issues=["timeout"],
            )
        except httpx.HTTPError as e:
            return PageAnalysisResult(
                tier="complex",
                reason=f"网络请求失败: {e}，尝试使用浏览器",
                status_code=0,
                needs_browser=True,
                detected_issues=["network_error"],
            )

        html = response.text
        status_code = response.status_code
        headers = dict(response.headers)

        # Check for Cloudflare / security challenges
        is_cf, cf_reason = self._detect_cloudflare(status_code, headers, html)
        if is_cf:
            return PageAnalysisResult(
                tier="user_action",
                reason=cf_reason,
                html=html,
                status_code=status_code,
                needs_browser=True,
                needs_user_action=True,
                detected_issues=["cloudflare"],
            )

        # Check for CAPTCHA
        is_captcha, captcha_reason = self._detect_captcha(html)
        if is_captcha:
            return PageAnalysisResult(
                tier="user_action",
                reason=captcha_reason,
                html=html,
                status_code=status_code,
                needs_browser=True,
                needs_user_action=True,
                detected_issues=["captcha"],
            )

        # Check for access denied / login required (403 without CF)
        if status_code == 403:
            return PageAnalysisResult(
                tier="user_action",
                reason="访问被拒绝 (403)，可能需要登录或有 IP 限制",
                html=html,
                status_code=status_code,
                needs_browser=True,
                needs_user_action=True,
                detected_issues=["access_denied"],
            )

        # Check for JS-rendered content
        is_js, js_reason = self._detect_js_rendered(html)
        if is_js:
            return PageAnalysisResult(
                tier="complex",
                reason=js_reason,
                html=html,
                status_code=status_code,
                needs_browser=True,
                detected_issues=["js_rendered"],
            )

        # Check if response has meaningful content
        if status_code == 200 and self._has_meaningful_content(html):
            return PageAnalysisResult(
                tier="simple",
                reason="静态 HTML，可直接提取",
                html=html,
                status_code=status_code,
                needs_browser=False,
            )

        # Fallback: if status is OK but content looks empty, try browser
        if status_code == 200:
            return PageAnalysisResult(
                tier="complex",
                reason="响应内容较少，可能需要浏览器渲染",
                html=html,
                status_code=status_code,
                needs_browser=True,
                detected_issues=["thin_content"],
            )

        # Other status codes - try browser
        return PageAnalysisResult(
            tier="complex",
            reason=f"HTTP {status_code}，尝试使用浏览器",
            html=html,
            status_code=status_code,
            needs_browser=True,
            detected_issues=[f"http_{status_code}"],
        )

    def _detect_cloudflare(self, status_code: int, headers: dict[str, str], html: str) -> tuple[bool, str]:
        """Detect Cloudflare challenge pages."""
        html_lower = html.lower()

        # Check headers for Cloudflare indicators
        has_cf = any(
            key.lower() in ("cf-ray", "cf-mitigated", "cf-cache-status")
            for key in headers
        )

        # Check for Cloudflare challenge in body
        for indicator in self._cloudflare_indicators:
            if indicator.lower() in html_lower:
                if status_code in (403, 503):
                    return True, f"检测到 Cloudflare 安全验证 ({status_code})"
                if has_cf:
                    return True, "检测到 Cloudflare 保护，需要验证"

        return False, ""

    def _detect_captcha(self, html: str) -> tuple[bool, str]:
        """Detect CAPTCHA challenges."""
        html_lower = html.lower()
        for indicator in self._captcha_indicators:
            if indicator.lower() in html_lower:
                return True, f"检测到验证码 ({indicator})"
        return False, ""

    def _detect_js_rendered(self, html: str) -> tuple[bool, str]:
        """Detect if page content relies on JavaScript rendering."""
        html_lower = html.lower()

        # Check for SPA framework markers
        for indicator in self._js_render_indicators:
            if indicator.lower() in html_lower:
                # But also check if there's actual content despite the marker
                if not self._has_meaningful_content(html):
                    return True, f"检测到 SPA 框架 ({indicator})，内容依赖 JS 渲染"

        # Check for excessive script tags with minimal body content
        script_count = html_lower.count("<script")
        body_match = re.search(r"<body[^>]*>(.*?)</body>", html_lower, re.DOTALL)
        if body_match:
            body_text = re.sub(r"<[^>]+>", "", body_match.group(1)).strip()
            if script_count > 5 and len(body_text) < 200:
                return True, "页面大量 JS 脚本但正文内容极少，可能需要浏览器渲染"

        return False, ""

    def _has_meaningful_content(self, html: str) -> bool:
        """Check if HTML contains meaningful content (not just shell)."""
        # Check for common content containers
        content_markers = ["<article", "<main", '<role="main"', '<div class="content"',
                          '<div class="post', "<p>", "<h1", "<h2", "<table"]
        html_lower = html.lower()
        has_container = any(marker in html_lower for marker in content_markers)

        # Check for actual text content
        text = re.sub(r"<[^>]+>", "", html)
        text = re.sub(r"\s+", " ", text).strip()

        return has_container and len(text) > 200
