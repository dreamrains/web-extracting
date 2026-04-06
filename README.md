# Web Extracting

Web content extraction skill for Claude Code. Extracts web pages as clean markdown files with dynamic page support, ad filtering, and multi-tier extraction strategy.

## Features

- **Multi-tier extraction**: Automatically selects the optimal extraction path based on page complexity
- **Dynamic page support**: Handles JavaScript-rendered content via browser automation
- **Login/captcha handling**: Guides users through authentication when needed
- **Ad filtering**: Removes ads, sidebars, popups, and other noise
- **Clean markdown output**: Preserves formatting, images, and structure

## Installation

```bash
claude plugin install /path/to/data-hunter --scope user
```

### Dependencies

```bash
pip install -r requirements.txt
```

## Usage

Use the `/web-extracting` skill in Claude Code:

```
/web-extracting https://example.com/article
```

Or simply ask Claude to extract a web page:

> "提取这个网页内容: https://example.com/article"

## Architecture

| Tier | Strategy | Use Case |
|------|----------|----------|
| Tier 1 | Python direct extraction | Static pages |
| Tier 2 | Chrome DevTools MCP | JavaScript-rendered pages |
| Tier 3 | User-assisted browser | Login/captcha protected pages |

## Configuration

Edit `skills/web-extracting/config/default.yaml` to customize:
- Page analysis parameters
- Element removal selectors
- Content selectors
- Output directory and formatting

## License

MIT
