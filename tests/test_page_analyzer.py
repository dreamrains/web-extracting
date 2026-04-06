"""Tests for page_analyzer module."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from data_hunter.page_analyzer import PageAnalyzer


@pytest.fixture
def analyzer():
    config = {"analyzer": {"timeout": 5}}
    return PageAnalyzer(config)


def _mock_response(status_code=200, text="", headers=None):
    """Create a mock httpx response."""
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.headers = headers or {}
    return resp


@pytest.mark.asyncio
async def test_simple_static_page(analyzer):
    """Static HTML with article content → Tier 1."""
    html = """
    <!DOCTYPE html><html><head><title>Test</title></head>
    <body>
        <article>
            <h1>Article Title</h1>
            <p>This is a substantial article with enough text content to be
            considered meaningful for extraction purposes. It has multiple
            sentences and paragraphs that Readability can process well.</p>
            <p>Second paragraph with more content to ensure the page
            is considered as having meaningful content.</p>
        </article>
    </body></html>
    """

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_resp = _mock_response(200, html)
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_resp
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await analyzer.analyze("https://example.com/article")
        assert result.tier == "simple"
        assert result.needs_browser is False
        assert "静态" in result.reason


@pytest.mark.asyncio
async def test_cloudflare_challenge(analyzer):
    """Cloudflare challenge page → Tier 3."""
    html = '<html><body>Checking your browser... Just a moment.</body></html>'
    headers = {"cf-ray": "some-ray-id"}

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_resp = _mock_response(403, html, headers)
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_resp
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await analyzer.analyze("https://protected.example.com/page")
        assert result.tier == "user_action"
        assert result.needs_user_action is True
        assert "Cloudflare" in result.reason


@pytest.mark.asyncio
async def test_captcha_page(analyzer):
    """Page with CAPTCHA → Tier 3."""
    html = '<html><body><div class="recaptcha">Verify you are human</div></body></html>'

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_resp = _mock_response(200, html)
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_resp
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await analyzer.analyze("https://example.com/protected")
        assert result.tier == "user_action"
        assert result.needs_user_action is True


@pytest.mark.asyncio
async def test_spa_page(analyzer):
    """SPA with empty shell → Tier 2."""
    html = """
    <!DOCTYPE html><html><head><title>SPA App</title>
    <script src="/app.js"></script><script src="/vendor.js"></script>
    <script src="/main.js"></script><script src="/chunk1.js"></script>
    <script src="/chunk2.js"></script><script src="/chunk3.js"></script>
    </head><body><div id="app"></div></body></html>
    """

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_resp = _mock_response(200, html)
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_resp
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await analyzer.analyze("https://spa.example.com")
        assert result.tier == "complex"
        assert result.needs_browser is True


@pytest.mark.asyncio
async def test_timeout_routes_to_complex(analyzer):
    """Network timeout → Tier 2."""
    import httpx

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.side_effect = httpx.TimeoutException("timeout")
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await analyzer.analyze("https://slow.example.com")
        assert result.tier == "complex"
        assert "超时" in result.reason


@pytest.mark.asyncio
async def test_access_denied_403(analyzer):
    """403 without CF → Tier 3."""
    html = "<html><body>Access Denied</body></html>"

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_resp = _mock_response(403, html)
        mock_client = AsyncMock()
        mock_client.get.return_value = mock_resp
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await analyzer.analyze("https://private.example.com/page")
        assert result.tier == "user_action"
        assert "403" in result.reason
