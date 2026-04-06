"""Tests for content_extractor module."""

import pytest
from data_hunter.content_extractor import ContentExtractor


@pytest.fixture
def extractor():
    config = {
        "extraction": {
            "min_text_length": 25,
            "content_selectors": [],
            "remove_selectors": [".ad", ".sidebar", "nav", "footer"],
        }
    }
    return ContentExtractor(config)


SAMPLE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Test Article</title></head>
<body>
    <nav>Navigation links</nav>
    <div class="ad">Buy our product!</div>
    <article>
        <h1>Test Article Title</h1>
        <p>This is a test article with enough content to be meaningful. It contains multiple sentences
        to ensure readability can detect it as the main content of the page.</p>
        <img src="https://example.com/image1.jpg" alt="Test image">
        <table>
            <tr><th>Name</th><th>Value</th></tr>
            <tr><td>Test</td><td>123</td></tr>
        </table>
    </article>
    <div class="sidebar">Related links</div>
    <footer>Footer content</footer>
</body>
</html>
"""


def test_extract_returns_title(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    assert result.title != ""


def test_extract_returns_content(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    assert not result.is_empty
    assert "test article" in result.main_html.lower()


def test_extract_images(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    assert len(result.images) >= 1
    assert result.images[0]["src"] == "https://example.com/image1.jpg"


def test_extract_tables(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    assert len(result.tables) >= 1
    assert "<th>" in result.tables[0]


def test_filter_removes_ads(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    # The ad content should not appear in the main content
    assert "Buy our product" not in result.main_html


def test_source_url_preserved(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    assert result.source_url == "https://example.com/article"


def test_word_count(extractor):
    result = extractor.extract(SAMPLE_HTML, "https://example.com/article")
    assert result.word_count > 0


def test_fallback_on_empty_html():
    config = {
        "extraction": {
            "min_text_length": 25,
            "content_selectors": [],
            "remove_selectors": [],
        }
    }
    ext = ContentExtractor(config)
    result = ext.extract("<html><body></body></html>", "https://example.com/empty")
    # Should not crash, even if result is empty
    assert result.source_url == "https://example.com/empty"


def test_content_selectors_fallback():
    config = {
        "extraction": {
            "min_text_length": 25,
            "content_selectors": [".main-content"],
            "remove_selectors": [],
        }
    }
    ext = ContentExtractor(config)
    html = '<html><body><div class="main-content"><p>Custom selector content that is long enough.</p></div></body></html>'
    result = ext.extract(html, "https://example.com/custom")
    assert "Custom selector content" in result.main_html
