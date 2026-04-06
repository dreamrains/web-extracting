# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Data Hunter is a Claude Code skill (`/web-extracting`) that extracts web pages as clean Markdown files. It uses a three-tier routing system to automatically select the optimal extraction strategy based on page complexity.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run via skill entry point (adds scripts/ to sys.path)
python skills/web-extracting/scripts/run.py <command> "<URL>"

# Or as installed package
python -m data_hunter <command> "<URL>"

# CLI commands
python -m data_hunter analyze "<URL>"           # Analyze page type, output routing tier
python -m data_hunter analyze "<URL>" --json    # JSON output for programmatic use
python -m data_hunter check "<URL>"             # Check robots.txt compliance
python -m data_hunter extract "<URL>" -o out.md # Auto-route and extract
python -m data_hunter process in.html "<URL>"   # Process HTML fetched by MCP (Tier 2/3)

# Run tests
pytest
pytest tests/test_content_extractor.py          # Single test file
pytest tests/test_content_extractor.py::TestClassName::test_method  # Single test
```

## Architecture

**Three-tier routing** (decided by `page_analyzer.py` based on HTTP response content):

| Tier | Route | Mechanism |
|------|-------|-----------|
| Tier 1 (`simple`) | Python httpx fetch | `fetcher.py` → `content_extractor.py` → `markdown_converter.py` |
| Tier 2 (`complex`) | Chrome DevTools MCP | Claude navigates browser via MCP, extracts HTML, passes to `process` command |
| Tier 3 (`user_action`) | User-assisted | Like Tier 2 but user completes CAPTCHA/login first |

**Data flow**: URL → `PageAnalyzer` (tier decision) → route to `SimpleFetcher` (Tier 1) or MCP browser (Tier 2/3) → `ContentExtractor` (Readability + CSS selectors) → `MarkdownConverter` (YAML frontmatter + clean markdown) → file output.

**Package location**: Source code lives in `skills/web-extracting/scripts/data_hunter/`. The `pyproject.toml` maps this via `tool.setuptools.packages.find.where`.

## Key Modules

- `main.py` — CLI argument parsing, async orchestration, tier routing logic. Exit codes: 0=success, 1=error, 2=needs user action, 3=needs browser.
- `page_analyzer.py` — Fetches page with httpx, inspects HTML for JS-render indicators, Cloudflare, CAPTCHA patterns to determine tier.
- `content_extractor.py` — Extracts main content using readability-lxml with CSS selector fallback. Removes noise elements based on `remove_selectors` config.
- `fetcher.py` — Async HTTP client for Tier 1 (static pages).
- `markdown_converter.py` — Converts extracted HTML to Markdown with YAML frontmatter (title, author, date, word count, images, tables).
- `robots_checker.py` — Async robots.txt fetcher and compliance checker.
- `config.py` — Deep-merges `default.yaml` with optional user config override.
- `models.py` — Dataclasses: `ExtractionResult`, `PageAnalysisResult`, `RobotsCheckResult`, `ExtractionRequest`, `BrowserConfig`.

## Configuration

Default config: `skills/web-extracting/assets/default.yaml` (also embedded in package). User overrides via `-c config.yaml` flag, deep-merged onto defaults.

Key sections: `analyzer` (tier detection thresholds), `extraction.remove_selectors` (noise CSS selectors), `extraction.content_selectors` (fallback selectors), `output` (directory, filename template, image handling), `robots` (compliance settings).

## MCP Integration

The skill uses Chrome DevTools MCP tools for Tier 2/3: `navigate_page`, `evaluate_script` (to get `document.documentElement.outerHTML`), `click`, `wait_for`. Configured in `.mcp.json`.

## Conventions

- Python 3.11+, async/await for all I/O
- All modules use `from __future__ import annotations`
- CLI output is in Chinese (this is intentional — the skill targets Chinese users)
- Windows-compatible: `main.py` reconfigures stdout/stderr to UTF-8 on win32
- No external framework for CLI — uses stdlib `argparse`
