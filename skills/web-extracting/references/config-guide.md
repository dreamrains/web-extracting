# Configuration Reference

Default config file: `assets/default.yaml`

## Sections

### analyzer

Controls page type detection and tier routing.

| Key | Default | Description |
|-----|---------|-------------|
| `timeout` | 10 | HTTP request timeout (seconds) |
| `user_agent` | Chrome 131 | User-Agent string for requests |
| `cloudflare_indicators` | [...] | Strings indicating Cloudflare protection |
| `captcha_indicators` | [...] | Strings indicating CAPTCHA challenges |
| `js_render_indicators` | [...] | HTML patterns indicating JS rendering needed |

### extraction

Controls content extraction behavior.

| Key | Default | Description |
|-----|---------|-------------|
| `min_text_length` | 25 | Minimum text length for content detection |
| `keep_all_images` | true | Keep all images in output |
| `content_selectors` | [] | Custom CSS selectors for content (fallback) |
| `remove_selectors` | [...] | CSS selectors for elements to remove (ads, nav, etc.) |

### interaction

Controls dynamic page interaction (Tier 2 with MCP).

| Key | Default | Description |
|-----|---------|-------------|
| `scroll_enabled` | false | Enable infinite scroll handling |
| `max_scrolls` | 50 | Maximum scroll iterations |
| `load_more_selectors` | [...] | Selectors for "Load more" buttons |
| `expand_selectors` | [...] | Selectors for "Read more" buttons |
| `pagination_enabled` | false | Enable pagination handling |

### output

Controls output file formatting.

| Key | Default | Description |
|-----|---------|-------------|
| `directory` | `./output` | Output directory |
| `filename_template` | `{domain}_{timestamp}.md` | Filename pattern |
| `include_metadata` | true | Add YAML frontmatter |
| `image_handling` | `link` | Image handling: `link` or `placeholder` |

### robots

Controls robots.txt compliance.

| Key | Default | Description |
|-----|---------|-------------|
| `user_agent` | `DataHunter` | User-Agent for robots.txt check |
| `respect_robots_txt` | true | Respect robots.txt rules |
| `request_timeout` | 10 | Timeout for robots.txt fetch |
