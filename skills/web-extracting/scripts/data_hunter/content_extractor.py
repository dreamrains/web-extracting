"""Content extraction using Readability + CSS selector filtering."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from lxml import html as lxml_html
from readability import Document

from data_hunter.models import ExtractionResult

logger = logging.getLogger(__name__)


class ContentExtractor:
    """Extract main content from rendered HTML."""

    def __init__(self, config: dict[str, Any]):
        extraction_cfg = config.get("extraction", {})
        self._min_text_length = extraction_cfg.get("min_text_length", 25)
        self._content_selectors = extraction_cfg.get("content_selectors", [])
        self._remove_selectors = extraction_cfg.get("remove_selectors", [])

    def extract(self, html_content: str, url: str) -> ExtractionResult:
        """Extract main content from HTML.

        Args:
            html_content: Fully rendered HTML from browser.
            url: Source URL for reference.

        Returns:
            ExtractionResult with extracted content.
        """
        # Step 1: Try Readability
        result = self._extract_with_readability(html_content, url)
        # Quality gate: if Readability returns too little content relative to
        # the page size, it likely grabbed the wrong section
        total_body_text = self._get_body_text_length(html_content)
        if not result.is_empty and result.word_count >= max(200, total_body_text * 0.1):
            return result

        # Step 2: Fallback to CSS selectors
        if result.is_empty:
            logger.info("Readability 提取结果为空，尝试 CSS 选择器回退")
        else:
            logger.info(
                "Readability 提取内容质量不足 (%d 字 / 页面 %d 字)，尝试 CSS 选择器回退",
                result.word_count, total_body_text,
            )
        fallback = self._fallback_extraction(html_content, url)
        # Return fallback if it has more content, otherwise keep Readability result
        if fallback.word_count > result.word_count:
            # Preserve title from Readability if fallback has none
            if not fallback.title and result.title:
                fallback.title = result.title
            return fallback
        return result

    def _extract_with_readability(self, html_content: str, url: str) -> ExtractionResult:
        """Extract content using Mozilla Readability."""
        try:
            doc = Document(html_content)
            title = doc.title()
            summary_html = doc.summary()
        except Exception as e:
            logger.warning("Readability 解析失败: %s", e)
            return ExtractionResult(source_url=url)

        # Parse the summary HTML
        try:
            tree = lxml_html.fromstring(summary_html)
        except Exception:
            # Wrap in a div if parsing fails
            tree = lxml_html.fromstring(f"<div>{summary_html}</div>")

        # Remove unwanted elements
        tree = self._filter_unwanted_elements(tree)

        # Extract structured data
        images = self._extract_images(tree)
        tables = self._extract_tables(tree)
        media = self._extract_media_links(tree)
        metadata = self._extract_metadata(doc, html_content)

        # Serialize back to HTML
        clean_html = lxml_html.tostring(tree, encoding="unicode", method="html")

        # Count words (rough estimate for CJK + English)
        text_content = tree.text_content()
        word_count = self._count_words(text_content)

        return ExtractionResult(
            title=title or metadata.get("title", ""),
            author=metadata.get("author", ""),
            publish_date=metadata.get("date", ""),
            main_html=clean_html,
            images=images,
            tables=tables,
            media=media,
            source_url=url,
            word_count=word_count,
        )

    def _fallback_extraction(self, html_content: str, url: str) -> ExtractionResult:
        """Fallback: try common content selectors, then body with noise removal."""
        try:
            tree = lxml_html.fromstring(html_content)
        except Exception:
            return ExtractionResult(source_url=url)

        # Try user-configured content_selectors first
        if self._content_selectors:
            content_parts = []
            for selector in self._content_selectors:
                try:
                    elements = tree.cssselect(selector)
                    for el in elements:
                        content_parts.append(lxml_html.tostring(el, encoding="unicode", method="html"))
                except Exception:
                    continue
            if content_parts:
                main_html = "".join(content_parts)
                text_content = " ".join(content_parts)
                word_count = self._count_words(re.sub(r"<[^>]+>", "", text_content))
                return ExtractionResult(
                    main_html=main_html,
                    source_url=url,
                    word_count=word_count,
                )

        # Try common article content selectors automatically
        common_selectors = [
            ".mod-content__markdown",
            ".article-content",
            ".article__content",
            ".post-content",
            ".entry-content",
            ".markdown-body",
            ".markdown-text",
            ".content-body",
            ".article-body",
            "article .content",
            "article",
            "[role='article']",
            "main",
        ]
        for selector in common_selectors:
            try:
                elements = tree.cssselect(selector)
                for el in elements:
                    text = el.text_content().strip()
                    if len(text) > 200:  # Meaningful content threshold
                        el = self._filter_unwanted_elements(el)
                        images = self._extract_images(el)
                        tables = self._extract_tables(el)
                        media = self._extract_media_links(el)
                        clean_html = lxml_html.tostring(el, encoding="unicode", method="html")
                        word_count = self._count_words(text)
                        logger.info("回退提取使用选择器 '%s' 成功", selector)
                        return ExtractionResult(
                            main_html=clean_html,
                            images=images,
                            tables=tables,
                            media=media,
                            source_url=url,
                            word_count=word_count,
                        )
            except Exception:
                continue

        # Last resort: extract <body> with noise removal
        body = tree.find(".//body")
        if body is None:
            return ExtractionResult(source_url=url)

        body = self._filter_unwanted_elements(body)
        images = self._extract_images(body)
        tables = self._extract_tables(body)
        media = self._extract_media_links(body)

        clean_html = lxml_html.tostring(body, encoding="unicode", method="html")
        text_content = body.text_content()
        word_count = self._count_words(text_content)

        # Try to extract title from <title> or <h1>
        title = ""
        title_el = tree.find(".//title")
        if title_el is not None and title_el.text:
            title = title_el.text.strip()
        if not title:
            h1 = tree.find(".//h1")
            if h1 is not None and h1.text:
                title = h1.text.strip()

        return ExtractionResult(
            title=title,
            main_html=clean_html,
            images=images,
            tables=tables,
            media=media,
            source_url=url,
            word_count=word_count,
        )

    def _filter_unwanted_elements(self, tree: lxml_html.HtmlElement) -> lxml_html.HtmlElement:
        """Remove elements matching remove_selectors from the tree."""
        for selector in self._remove_selectors:
            try:
                elements = tree.cssselect(selector)
                for el in elements:
                    parent = el.getparent()
                    if parent is not None:
                        parent.remove(el)
            except Exception:
                # Invalid selector, skip
                continue
        return tree

    def _extract_images(self, tree: lxml_html.HtmlElement) -> list[dict[str, str]]:
        """Extract all images with their src and alt attributes."""
        images = []
        seen_srcs = set()
        for img in tree.iter("img"):
            src = img.get("src") or img.get("data-src") or img.get("data-original") or ""
            if not src:
                continue
            # Skip tiny images (tracking pixels, icons)
            width = img.get("width", "")
            height = img.get("height", "")
            if width and height and int(width.rstrip("px")) < 10 and int(height.rstrip("px")) < 10:
                continue
            if src in seen_srcs:
                continue
            seen_srcs.add(src)
            images.append({
                "src": src,
                "alt": img.get("alt", ""),
                "title": img.get("title", ""),
            })
        return images

    def _extract_tables(self, tree: lxml_html.HtmlElement) -> list[str]:
        """Extract table HTML."""
        tables = []
        for table in tree.iter("table"):
            table_html = lxml_html.tostring(table, encoding="unicode", method="html")
            tables.append(table_html)
        return tables

    def _extract_media_links(self, tree: lxml_html.HtmlElement) -> dict[str, list[dict[str, str]]]:
        """Extract video, audio, and iframe media links."""
        videos: list[dict[str, str]] = []
        audio_list: list[dict[str, str]] = []

        # Video elements
        for video in tree.iter("video"):
            src = video.get("src", "")
            if not src:
                source = video.find(".//source")
                if source is not None:
                    src = source.get("src", "")
            if src:
                videos.append({"src": src, "type": "video"})

        # Iframes (YouTube, Vimeo, etc.)
        for iframe in tree.iter("iframe"):
            src = iframe.get("src", "")
            if src and ("youtube" in src or "vimeo" in src or "bilibili" in src or "video" in src):
                videos.append({"src": src, "type": "iframe_embed"})

        # Audio elements
        for audio in tree.iter("audio"):
            src = audio.get("src", "")
            if not src:
                source = audio.find(".//source")
                if source is not None:
                    src = source.get("src", "")
            if src:
                audio_list.append({"src": src, "type": "audio"})

        return {"videos": videos, "audio": audio_list}

    def _extract_metadata(self, doc: Document, original_html: str) -> dict[str, str]:
        """Extract metadata from HTML meta tags and JSON-LD."""
        metadata: dict[str, str] = {}
        try:
            tree = lxml_html.fromstring(original_html)
        except Exception:
            return metadata

        # Meta tags
        for meta in tree.iter("meta"):
            name = meta.get("name", "").lower()
            prop = meta.get("property", "").lower()
            content = meta.get("content", "")

            if name == "author" or prop == "article:author":
                metadata["author"] = content
            elif name == "description" or prop == "og:description":
                metadata.setdefault("description", content)
            elif prop == "article:published_time":
                metadata["date"] = content
            elif prop == "og:title":
                metadata["title"] = content

        # Try JSON-LD
        for script in tree.iter("script"):
            script_type = script.get("type", "")
            if "ld+json" not in script_type:
                continue
            try:
                data = json.loads(script.text or "")
                if isinstance(data, dict):
                    if "author" in data:
                        author = data["author"]
                        if isinstance(author, dict):
                            metadata.setdefault("author", author.get("name", ""))
                        elif isinstance(author, str):
                            metadata.setdefault("author", author)
                    if "datePublished" in data:
                        metadata.setdefault("date", data["datePublished"])
            except (json.JSONDecodeError, TypeError):
                continue

        return metadata

    @staticmethod
    def _count_words(text: str) -> int:
        """Count words (handles both CJK and Latin text)."""
        # Count CJK characters
        cjk_count = len(re.findall(r"[\u4e00-\u9fff\u3040-\u309f\u30a0-\u30ff]", text))
        # Remove CJK characters and count remaining words
        latin_text = re.sub(r"[\u4e00-\u9fff\u3040-\u309f\u30a0-\u30ff]", " ", text)
        latin_words = len(latin_text.split())
        return cjk_count + latin_words

    @staticmethod
    def _get_body_text_length(html: str) -> int:
        """Get approximate word count of the full body text."""
        text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL)
        text = re.sub(r"<[^>]+>", "", text)
        return ContentExtractor._count_words(text.strip())
