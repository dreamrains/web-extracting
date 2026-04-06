"""Convert extracted HTML to clean Markdown."""

from __future__ import annotations

import re
from typing import Any

import markdownify

from data_hunter.models import ExtractionResult

# Custom markdownify options
_MD_OPTIONS = {
    "heading_style": "ATX",
    "bullets": "-",
    "strong_em_symbol": "**",
    "strip": ["script", "style", "noscript"],
    "autolinks": True,
    "default_title": True,
}


class MarkdownConverter:
    """Convert ExtractionResult to a clean Markdown document."""

    def __init__(self, config: dict[str, Any]):
        output_cfg = config.get("output", {})
        self._include_metadata = output_cfg.get("include_metadata", True)
        self._image_handling = output_cfg.get("image_handling", "link")
        self._video_handling = output_cfg.get("video_handling", "link")

    def convert(self, result: ExtractionResult) -> str:
        """Convert extraction result to markdown string.

        Args:
            result: The extraction result to convert.

        Returns:
            Clean markdown string.
        """
        parts: list[str] = []

        # Frontmatter
        if self._include_metadata:
            parts.append(self._build_frontmatter(result))
            parts.append("")

        # Title
        if result.title:
            parts.append(f"# {result.title}")
            parts.append("")

        # Author & date
        meta_line = ""
        if result.author:
            meta_line += f"作者: {result.author}"
        if result.publish_date:
            if meta_line:
                meta_line += " | "
            meta_line += f"日期: {result.publish_date}"
        if meta_line:
            parts.append(meta_line)
            parts.append("")

        # Main content
        if result.main_html:
            md = self._html_to_markdown(result.main_html)
            md = self._clean_markdown(md)
            parts.append(md)

        # Media appendices
        media_section = self._build_media_section(result)
        if media_section:
            parts.append("")
            parts.append(media_section)

        return "\n".join(parts)

    def _build_frontmatter(self, result: ExtractionResult) -> str:
        """Build YAML frontmatter for the markdown file."""
        lines = ["---"]
        lines.append(f"source_url: \"{result.source_url}\"")
        if result.title:
            lines.append(f"title: \"{result.title}\"")
        if result.author:
            lines.append(f"author: \"{result.author}\"")
        if result.publish_date:
            lines.append(f"publish_date: \"{result.publish_date}\"")
        lines.append(f"extracted_at: \"{result.extracted_at}\"")
        lines.append(f"word_count: {result.word_count}")
        lines.append("---")
        return "\n".join(lines)

    def _html_to_markdown(self, html: str) -> str:
        """Convert HTML to markdown using markdownify."""
        converter = markdownify.MarkdownConverter(**_MD_OPTIONS)
        md = converter.convert(html)

        # Process images based on config
        if self._image_handling == "placeholder":
            md = self._replace_images_with_placeholders(md)

        return md

    def _replace_images_with_placeholders(self, markdown: str) -> str:
        """Replace markdown images with placeholders."""
        return re.sub(
            r"!\[([^\]]*)\]\([^)]+\)",
            r"[图片: \1]",
            markdown,
        )

    def _build_media_section(self, result: ExtractionResult) -> str:
        """Build a media links section for videos and audio."""
        parts: list[str] = []

        videos = result.media.get("videos", [])
        if videos:
            parts.append("## 媒体内容")
            parts.append("")
            for i, video in enumerate(videos, 1):
                if self._video_handling == "link":
                    parts.append(f"- 视频 {i}: {video['src']}")
                else:
                    parts.append(f"- [视频占位符 {i}]")

        audio_list = result.media.get("audio", [])
        if audio_list:
            if not parts:
                parts.append("## 媒体内容")
                parts.append("")
            for i, audio in enumerate(audio_list, 1):
                if self._video_handling == "link":
                    parts.append(f"- 音频 {i}: {audio['src']}")
                else:
                    parts.append(f"- [音频占位符 {i}]")

        return "\n".join(parts)

    def _clean_markdown(self, markdown: str) -> str:
        """Clean up markdown formatting issues."""
        # Remove excessive blank lines (3+ → 2)
        markdown = re.sub(r"\n{3,}", "\n\n", markdown)

        # Fix heading spacing (ensure blank line before headings)
        markdown = re.sub(r"([^\n])\n(#{1,6} )", r"\1\n\n\2", markdown)

        # Remove trailing whitespace on each line
        markdown = "\n".join(line.rstrip() for line in markdown.split("\n"))

        # Ensure file ends with a newline
        markdown = markdown.strip() + "\n"

        return markdown
