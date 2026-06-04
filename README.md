# SEO Analyzer / SEO 分析器

A CLI tool for batch-checking website SEO metrics.
一个用于批量检测网站 SEO 指标的命令行工具。

## Features / 功能

- 🔍 **Title & Meta** — checks title length, meta description, keywords
  标题与元信息 — 检查标题长度、描述、关键词
- 📑 **Headings** — H1–H6 hierarchy analysis
  标题层级 — H1–H6 层级结构分析
- 🖼️ **Images** — alt text coverage, broken image detection
  图片检测 — alt 文本覆盖率
- 🔗 **Links** — internal/external link counts
  链接统计 — 内链/外链数量
- ⚡ **Performance** — page load time measurement
  性能指标 — 页面加载时间
- 📱 **Social** — Open Graph tag detection
  社交标签 — Open Graph 标签检测
- 🏗️ **Structured Data** — JSON-LD schema detection
  结构化数据 — JSON-LD 检测
- 📊 **Scoring** — 0–100 SEO score with detailed issues
  评分系统 — 0-100 分 SEO 评分及详细问题报告

## Installation / 安装

```bash
pip install .

# Or install from source / 或从源码安装
pip install httpx selectolax rich
```

## Usage / 使用方法

### Single URL / 单个 URL

```bash
seoanalyzer https://example.com
```

### Verbose output / 详细输出

```bash
seoanalyzer https://example.com -v
```

### Batch analysis / 批量分析

Create a file `urls.txt` with one URL per line:
创建一个 `urls.txt` 文件，每行一个 URL：

```
https://example.com
https://python.org
https://github.com
```

Then run:
运行：

```bash
seoanalyzer --file urls.txt
```

### Output formats / 输出格式

```bash
# Table (default) / 表格（默认）
seoanalyzer --file urls.txt --format table

# CSV
seoanalyzer --file urls.txt --format csv

# JSON
seoanalyzer --file urls.txt --format json
```

### Export to file / 导出到文件

```bash
seoanalyzer --file urls.txt --format csv -o results.csv
seoanalyzer --file urls.txt --format json -o results.json
```

### Options / 选项

| Flag | Description / 描述 |
|------|---------------------|
| `--file`, `-f` | File with URLs (one per line) / URL 文件 |
| `--format` | Output: table, csv, json / 输出格式 |
| `--output`, `-o` | Save results to file / 保存结果到文件 |
| `--workers`, `-w` | Concurrent workers (default: 4) / 并发数 |
| `--timeout` | Request timeout in seconds / 超时秒数 |
| `--verbose`, `-v` | Detailed per-URL analysis / 详细分析 |
| `--version`, `-V` | Show version / 显示版本 |

## Scoring / 评分标准

| Check / 检查项 | Points / 分值 |
|---------------|---------------|
| HTTPS | 10 |
| HTTP 200 | 15 |
| Title (30–60 chars) | 10 |
| Meta description (120–160 chars) | 10 |
| Single H1 | 10 |
| Image alt texts | 10 |
| Canonical URL | 5 |
| Open Graph tags | 5 |
| Structured data | 5 |
| Internal links | 5 |
| Page load time | 10 |
| H2 headings | 5 |

## License / 许可

MIT
