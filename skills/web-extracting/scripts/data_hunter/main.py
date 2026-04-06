"""CLI entry point and orchestrator for Data Hunter.

Three-tier routing architecture:
- Tier 1 (simple): Python httpx direct fetch
- Tier 2 (complex): Chrome DevTools MCP browser control
- Tier 3 (user_action): User intervention required
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from data_hunter.config import load_config
from data_hunter.content_extractor import ContentExtractor
from data_hunter.fetcher import SimpleFetcher
from data_hunter.markdown_converter import MarkdownConverter
from data_hunter.models import ExtractionRequest
from data_hunter.page_analyzer import PageAnalyzer
from data_hunter.robots_checker import RobotsChecker

logger = logging.getLogger("data_hunter")


def _build_argparser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="data-hunter",
        description="网页内容提取工具 - 将网页内容保存为 Markdown",
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # analyze command
    analyze_parser = subparsers.add_parser("analyze", help="分析页面类型，判断提取策略")
    analyze_parser.add_argument("url", help="目标 URL")
    analyze_parser.add_argument("-c", "--config", help="自定义配置 YAML 路径")
    analyze_parser.add_argument("--json", action="store_true", help="JSON 格式输出")

    # check command
    check_parser = subparsers.add_parser("check", help="检查 robots.txt")
    check_parser.add_argument("url", help="目标 URL")
    check_parser.add_argument("-c", "--config", help="自定义配置 YAML 路径")

    # extract command
    extract_parser = subparsers.add_parser("extract", help="提取网页内容（自动路由到最优路径）")
    extract_parser.add_argument("url", help="目标 URL")
    extract_parser.add_argument("-o", "--output", help="输出文件路径")
    extract_parser.add_argument("-c", "--config", help="自定义配置 YAML 路径")
    extract_parser.add_argument("--no-robots", action="store_true", help="跳过 robots.txt 检查")
    extract_parser.add_argument("-v", "--verbose", action="store_true", help="详细日志")

    # process command (for Tier 2: process HTML fetched by MCP)
    process_parser = subparsers.add_parser("process", help="处理已获取的 HTML 文件（由 MCP 获取）")
    process_parser.add_argument("html_file", help="HTML 文件路径")
    process_parser.add_argument("url", help="原始 URL")
    process_parser.add_argument("-o", "--output", help="输出文件路径")
    process_parser.add_argument("-c", "--config", help="自定义配置 YAML 路径")

    # config command
    config_parser = subparsers.add_parser("config", help="显示当前配置")
    config_parser.add_argument("-c", "--config", help="自定义配置 YAML 路径")

    return parser


def _generate_output_path(url: str, config: dict) -> Path:
    """Generate output file path from URL and config."""
    output_cfg = config.get("output", {})
    directory = Path(output_cfg.get("directory", "./output"))
    domain = urlparse(url).netloc.replace("www.", "")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    template = output_cfg.get("filename_template", "{domain}_{timestamp}.md")
    filename = template.format(domain=domain, timestamp=timestamp)
    return directory / filename


def _save_and_report(result, config, output_path=None, url=""):
    """Common save logic for extract and process commands."""
    converter = MarkdownConverter(config)
    markdown = converter.convert(result)

    if output_path is None:
        output_path = _generate_output_path(url, config)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")

    print(f"  标题: {result.title}")
    print(f"  字数: {result.word_count}")
    print(f"  图片: {len(result.images)}")
    print(f"  表格: {len(result.tables)}")
    print(f"  视频: {len(result.media.get('videos', []))}")
    print(f"\n✅ 完成！已保存到: {output_path}")
    return 0


async def _run_analyze(url: str, config: dict, json_output: bool = False) -> int:
    """Analyze page type and output routing decision."""
    analyzer = PageAnalyzer(config)
    result = await analyzer.analyze(url)

    if json_output:
        print(json.dumps({
            "tier": result.tier,
            "reason": result.reason,
            "status_code": result.status_code,
            "needs_browser": result.needs_browser,
            "needs_user_action": result.needs_user_action,
            "detected_issues": result.detected_issues,
        }, ensure_ascii=False, indent=2))
    else:
        tier_labels = {"simple": "简单 (Tier 1)", "complex": "复杂 (Tier 2)", "user_action": "需用户操作 (Tier 3)"}
        print(f"页面分析: {url}")
        print(f"  路由: {tier_labels.get(result.tier, result.tier)}")
        print(f"  原因: {result.reason}")
        print(f"  HTTP: {result.status_code}")
        if result.needs_browser:
            print(f"  需要浏览器: 是")
        if result.needs_user_action:
            print(f"  需要用户操作: 是")
        if result.detected_issues:
            print(f"  检测到的问题: {', '.join(result.detected_issues)}")

        # Output instruction for Claude
        if result.tier == "simple":
            print(f"\n→ 使用 python -m data_hunter extract \"{url}\" 直接提取")
        elif result.tier == "complex":
            print(f"\n→ 使用 Chrome DevTools MCP 打开页面获取 HTML，然后:")
            print(f"  python -m data_hunter process <html_file> \"{url}\"")
        elif result.tier == "user_action":
            print(f"\n→ 使用 Chrome DevTools MCP 打开页面，提示用户完成验证后获取 HTML")
            print(f"  python -m data_hunter process <html_file> \"{url}\"")

    return 0


async def _run_check(url: str, config: dict) -> int:
    """Run robots.txt check."""
    robots_cfg = config.get("robots", {})
    checker = RobotsChecker(
        user_agent=robots_cfg.get("user_agent", "DataHunter"),
        timeout=robots_cfg.get("request_timeout", 10),
    )
    result = await checker.check_url(url)
    print(f"robots.txt 检查结果 for {url}")
    print(f"  状态: {'允许' if result.allowed else '禁止'}")
    print(f"  User-agent: {result.user_agent}")
    print(f"  Crawl-delay: {result.crawl_delay or '无'}")
    print(f"  说明: {result.notes}")
    return 0 if result.allowed else 1


async def _run_extract(url: str, config: dict, output_path: Path | None = None, skip_robots: bool = False) -> int:
    """Auto-route extraction: analyze first, then use optimal path."""
    robots_cfg = config.get("robots", {})

    # Step 1: robots.txt check
    if not skip_robots and robots_cfg.get("respect_robots_txt", True):
        print("检查 robots.txt...")
        checker = RobotsChecker(
            user_agent=robots_cfg.get("user_agent", "DataHunter"),
            timeout=robots_cfg.get("request_timeout", 10),
        )
        robots_result = await checker.check_url(url)
        if not robots_result.allowed:
            print(f"❌ robots.txt 禁止爬取: {robots_result.notes}")
            return 1
        print(f"  robots.txt: {robots_result.notes}")

    # Step 2: Analyze page type
    print("分析页面类型...")
    analyzer = PageAnalyzer(config)
    analysis = await analyzer.analyze(url)

    tier_labels = {"simple": "简单", "complex": "复杂", "user_action": "需用户操作"}
    print(f"  路由: {tier_labels.get(analysis.tier, analysis.tier)} ({analysis.reason})")

    # Step 3: Route based on tier
    if analysis.tier == "user_action":
        print(f"\n⚠️  {analysis.reason}")
        print("请使用 Chrome DevTools MCP 打开页面，完成验证后重试。")
        return 2  # Special exit code for "needs user action"

    if analysis.tier == "complex":
        print("\n此页面需要浏览器渲染，请使用 Chrome DevTools MCP 流程：")
        print(f"  1. 用 MCP navigate_page 打开: {url}")
        print(f"  2. 用 evaluate_script 获取: document.documentElement.outerHTML")
        print(f"  3. 保存 HTML 到文件后执行:")
        print(f"     python -m data_hunter process <html_file> \"{url}\" -o output.md")
        return 3  # Special exit code for "needs browser"

    # Tier 1: Simple - fetch and process directly
    print("获取页面内容...")
    fetcher = SimpleFetcher(config)
    try:
        html = await fetcher.fetch(url)
    except Exception as e:
        print(f"❌ 获取失败: {e}")
        return 1

    print("提取内容...")
    extractor = ContentExtractor(config)
    result = extractor.extract(html, url)

    if result.is_empty:
        print("❌ 提取内容为空，可能需要浏览器渲染。尝试使用 MCP 流程。")
        return 1

    return _save_and_report(result, config, output_path, url)


async def _run_process(html_file: str, url: str, config: dict, output_path: Path | None = None) -> int:
    """Process an HTML file that was fetched by MCP (Tier 2)."""
    html_path = Path(html_file)
    if not html_path.exists():
        print(f"❌ HTML 文件不存在: {html_path}")
        return 1

    html = html_path.read_text(encoding="utf-8")
    print(f"处理 HTML 文件: {html_path} ({len(html)} bytes)")

    extractor = ContentExtractor(config)
    result = extractor.extract(html, url)

    if result.is_empty:
        print("❌ 提取内容为空，HTML 可能不完整或需要更多交互。")
        return 1

    return _save_and_report(result, config, output_path, url)


async def _async_main(args: argparse.Namespace) -> int:
    """Async main entry point."""
    config = load_config(getattr(args, "config", None))

    if args.command == "analyze":
        return await _run_analyze(args.url, config, json_output=getattr(args, "json", False))

    elif args.command == "check":
        return await _run_check(args.url, config)

    elif args.command == "extract":
        return await _run_extract(
            args.url, config,
            output_path=Path(args.output) if args.output else None,
            skip_robots=args.no_robots,
        )

    elif args.command == "process":
        return await _run_process(
            args.html_file, args.url, config,
            output_path=Path(args.output) if args.output else None,
        )

    elif args.command == "config":
        import yaml
        print(yaml.dump(config, default_flow_style=False, allow_unicode=True))
        return 0

    else:
        print("请指定命令: analyze, check, extract, process, config")
        return 1


def main() -> int:
    """CLI entry point."""
    # Fix Windows terminal encoding for Unicode output
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    parser = _build_argparser()
    args = parser.parse_args()

    verbose = getattr(args, "verbose", False)
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(message)s",
    )

    try:
        return asyncio.run(_async_main(args))
    except KeyboardInterrupt:
        print("\n已取消")
        return 130
    except Exception as e:
        print(f"\n❌ 错误: {e}")
        logger.exception("Unexpected error")
        return 1


if __name__ == "__main__":
    sys.exit(main())
