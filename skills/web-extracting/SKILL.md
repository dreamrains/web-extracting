---
name: web-extracting
description: >
  当用户要求"提取网页内容"、"获取网页数据"、"保存文章"、"将网页转为 markdown"、
  "抓取页面"、"爬取数据"、"下载文章"时触发此 skill。
  支持动态页面、安全验证、登录保护站点、广告过滤。
  自动判断页面类型，选择最优提取路径。
version: 0.2.0
---

# Web Content Extracting Skill

将网页内容提取并保存为干净的 Markdown 文件，保留原始格式不修改不总结。

## 前置条件

**Python 依赖已安装：**
```bash
pip install -r {SKILL_DIR}/../requirements.txt
```

## 工作流

### Phase 1: 预检 — 分析页面类型

```bash
python {SKILL_DIR}/scripts/run.py analyze "<URL>"
```

输出会指示页面路由到哪个 Tier：
- **简单 (Tier 1)** → Phase 2A
- **复杂 (Tier 2)** → Phase 2B
- **需用户操作 (Tier 3)** → Phase 2C

### Phase 2A: 简单页面 (Tier 1) — Python 直接提取

```bash
python {SKILL_DIR}/scripts/run.py extract "<URL>" -o output.md
```

一步完成，无需浏览器。

### Phase 2B: 复杂页面 (Tier 2) — MCP 控制浏览器

1. 用 Chrome DevTools MCP 打开页面：
   - 工具: `navigate_page` → 导航到 URL
   - 等待页面加载完成

2. **如需交互**（滚动/展开/翻页），用 MCP 工具操作：
   - `evaluate_script` → `window.scrollTo(0, document.body.scrollHeight)` 滚动
   - `click` → 点击"阅读更多"/"加载更多"按钮
   - 根据页面实际情况灵活处理

3. 获取渲染后的完整 HTML：
   - 工具: `evaluate_script`
   - 脚本: `document.documentElement.outerHTML`
   - 将结果保存为临时 HTML 文件

4. 调用 Python 处理：
   ```bash
   python {SKILL_DIR}/scripts/run.py process <html_file> "<URL>" -o output.md
   ```

### Phase 2C: 需要用户操作 (Tier 3)

1. 用 Chrome DevTools MCP 打开页面
2. 告知用户：**需要完成验证/登录，请在浏览器中操作**
3. 等待用户确认已完成
4. 按照 Phase 2B 的步骤 3-4 获取 HTML 并处理

### Phase 3: 确认输出

告知用户：
- 文件保存位置
- 提取的内容概要（标题、字数、图片数、表格数）

## 附加命令

**检查 robots.txt：**
```bash
python {SKILL_DIR}/scripts/run.py check "<URL>"
```

**JSON 格式输出分析结果（供程序解析）：**
```bash
python {SKILL_DIR}/scripts/run.py analyze "<URL>" --json
```

## 配置

默认配置文件: `assets/default.yaml`

关键配置项：
- `analyzer.*`: 页面类型判断参数
- `extraction.remove_selectors`: 需要移除的元素选择器（广告、侧边栏等）
- `extraction.content_selectors`: 自定义内容选择器（Readability 失败时使用）
- `output.directory`: 输出目录（默认 `./output`）
- `output.image_handling`: 图片处理方式（`link` 或 `placeholder`）

## 错误排查

| 问题 | 解决方案 |
|------|---------|
| Tier 1 内容为空 | 页面可能需要渲染，使用 MCP (Tier 2) 流程 |
| Tier 2 需要登录 | 提示用户在浏览器中登录后重试 (Tier 3) |
| 内容包含广告 | 在 `assets/default.yaml` 的 `remove_selectors` 中添加选择器 |
| robots.txt 禁止 | 使用 `--no-robots` 跳过（需用户确认） |
| MCP 无法获取 HTML | 确认页面已完全加载，尝试 `wait_for` 等待 |
