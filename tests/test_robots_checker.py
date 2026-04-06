"""Tests for robots_checker module."""

import pytest
from unittest.mock import AsyncMock, patch
from data_hunter.robots_checker import RobotsChecker


@pytest.fixture
def checker():
    return RobotsChecker(user_agent="DataHunter", timeout=5)


@pytest.mark.asyncio
async def test_no_robots_txt_404(checker):
    """When robots.txt returns 404, scraping should be allowed."""
    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_response = AsyncMock()
        mock_response.status_code = 404

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await checker.check_url("https://example.com/article")
        assert result.allowed is True
        assert "No robots.txt" in result.notes


@pytest.mark.asyncio
async def test_robots_txt_allows(checker):
    """When robots.txt allows the path, scraping should be allowed."""
    robots_content = "User-agent: *\nAllow: /"

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = robots_content
        mock_response.raise_for_status = AsyncMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await checker.check_url("https://example.com/article")
        assert result.allowed is True


@pytest.mark.asyncio
async def test_robots_txt_disallows(checker):
    """When robots.txt disallows the path, scraping should be disallowed."""
    robots_content = "User-agent: *\nDisallow: /article"

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.text = robots_content
        mock_response.raise_for_status = AsyncMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await checker.check_url("https://example.com/article")
        assert result.allowed is False


@pytest.mark.asyncio
async def test_network_error_allows_by_default(checker):
    """When robots.txt fetch fails, default to allowed."""
    import httpx

    with patch("httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.get.side_effect = httpx.ConnectError("Connection refused")
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = await checker.check_url("https://example.com/article")
        assert result.allowed is True
