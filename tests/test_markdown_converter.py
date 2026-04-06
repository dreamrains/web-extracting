"""Tests for markdown_converter module."""

import pytest
from data_hunter.markdown_converter import MarkdownConverter
from data_hunter.models import ExtractionResult


@pytest.fixture
def converter():
    config = {
        "output": {
            "include_metadata": True,
            "image_handling": "link",
            "video_handling": "link",
        }
    }
    return MarkdownConverter(config)


def _make_result(**overrides) -> ExtractionResult:
    defaults = {
        "title": "Test Article",
        "author": "Test Author",
        "publish_date": "2025-01-01",
        "main_html": "<h2>Section</h2><p>Hello world</p>",
        "images": [],
        "tables": [],
        "media": {"videos": [], "audio": []},
        "source_url": "https://example.com/article",
        "word_count": 2,
    }
    defaults.update(overrides)
    return ExtractionResult(**defaults)


def test_converts_basic_html(converter):
    result = _make_result(main_html="<h2>Title</h2><p>Paragraph text</p>")
    md = converter.convert(result)
    assert "## Title" in md
    assert "Paragraph text" in md


def test_includes_frontmatter(converter):
    result = _make_result()
    md = converter.convert(result)
    assert md.startswith("---")
    assert "source_url:" in md
    assert "title:" in md
    assert "author:" in md


def test_skips_frontmatter_when_disabled():
    config = {"output": {"include_metadata": False, "image_handling": "link", "video_handling": "link"}}
    conv = MarkdownConverter(config)
    result = _make_result()
    md = conv.convert(result)
    assert not md.startswith("---")
    assert "# Test Article" in md


def test_includes_title_as_heading(converter):
    result = _make_result(title="My Title")
    md = converter.convert(result)
    assert "# My Title" in md


def test_includes_author_and_date(converter):
    result = _make_result(author="John", publish_date="2025-03-15")
    md = converter.convert(result)
    assert "John" in md
    assert "2025-03-15" in md


def test_image_link_mode(converter):
    result = _make_result(main_html='<p><img src="https://example.com/img.jpg" alt="Photo"></p>')
    md = converter.convert(result)
    assert "![" in md or "img.jpg" in md


def test_image_placeholder_mode():
    config = {"output": {"include_metadata": False, "image_handling": "placeholder", "video_handling": "link"}}
    conv = MarkdownConverter(config)
    result = _make_result(main_html='<p><img src="https://example.com/img.jpg" alt="Photo"></p>')
    md = conv.convert(result)
    assert "[图片:" in md


def test_video_links_appended(converter):
    result = _make_result(
        media={"videos": [{"src": "https://youtube.com/watch?v=123", "type": "iframe_embed"}], "audio": []}
    )
    md = converter.convert(result)
    assert "https://youtube.com/watch?v=123" in md


def test_clean_markdown_removes_excessive_blanks(converter):
    result = _make_result(main_html="<p>A</p><br><br><br><p>B</p>")
    md = converter.convert(result)
    assert "\n\n\n" not in md
