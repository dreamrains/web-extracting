"""Data models for Data Hunter."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class BrowserConfig:
    """Browser connection configuration."""

    cdp_endpoint: str = "http://localhost:9222"
    default_timeout: int = 30000  # ms
    viewport_width: int = 1280
    viewport_height: int = 800
    reuse_default_context: bool = True


@dataclass
class ExtractionRequest:
    """Parameters for a content extraction task."""

    url: str
    output_path: Path | None = None
    enable_scroll: bool = False
    max_scrolls: int = 50
    scroll_delay_ms: int = 2000
    enable_expand: bool = False
    enable_paginate: bool = False
    max_pages: int = 10
    skip_robots: bool = False
    verbose: bool = False


@dataclass
class ExtractionResult:
    """Result of a content extraction operation."""

    title: str = ""
    author: str = ""
    publish_date: str = ""
    main_html: str = ""
    images: list[dict[str, str]] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    media: dict[str, list[dict[str, str]]] = field(default_factory=lambda: {"videos": [], "audio": []})
    source_url: str = ""
    extracted_at: str = field(default_factory=lambda: datetime.now().isoformat())
    word_count: int = 0

    @property
    def is_empty(self) -> bool:
        return len(self.main_html.strip()) < 50


@dataclass
class PageAnalysisResult:
    """Result of page type analysis for routing decision."""

    tier: str = "simple"  # "simple" | "complex" | "user_action"
    reason: str = ""
    html: str = ""
    status_code: int = 0
    needs_browser: bool = False
    needs_user_action: bool = False
    detected_issues: list[str] = field(default_factory=list)


@dataclass
class RobotsCheckResult:
    """Result of a robots.txt compliance check."""

    url: str = ""
    allowed: bool = True
    user_agent: str = "DataHunter"
    crawl_delay: float | None = None
    disallowed_paths: list[str] = field(default_factory=list)
    notes: str = ""
