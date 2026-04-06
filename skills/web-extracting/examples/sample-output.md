# Sample Output

Example output from extracting `https://www.ithome.com/0/839/815.htm`:

---

```markdown
---
source: https://www.ithome.com/0/839/815.htm
title: 华为Mate 70系列首发麒麟9100处理器
author: IT之家
date_published: "2025-03-15"
date_extracted: "2025-03-15T14:30:00"
word_count: 1250
images: 5
tables: 0
---

# 华为Mate 70系列首发麒麟9100处理器

华为今日正式发布Mate 70系列智能手机...

正文内容...

![华为Mate 70 Pro](https://img.ithome.com/newsuploadfiles/2025/3/image.jpg)

更多内容...

## 附录

### 图片列表

1. 华为Mate 70 Pro 外观
2. 麒麟9100芯片
...
```

---

## Output Format

All extracted content includes:

1. **YAML Frontmatter** — Source URL, title, author, dates, word count, image/table counts
2. **Title** — Extracted from `<h1>` or `<title>`
3. **Body** — Cleaned markdown with preserved formatting
4. **Images** — Original URLs preserved as markdown image links
5. **Appendix** — List of images and media (if configured)
