#!/usr/bin/env python3
"""Export AI CLUB live data to the GitHub Pages mirror (default) or a Gitee-safe technical subset."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import html as html_lib
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import urllib.request

SITE = "https://aiclub.center"
PAGES_URL = "https://aiclub-center.github.io/ai-subscription-prices"
REPO_URL = "https://github.com/aiclub-center/ai-subscription-prices"
BJ = timezone(timedelta(hours=8))


def fetch_text(path: str) -> str:
    url = path if path.startswith("http") else f"{SITE}{path}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "aiclub-github-geo-sync/1.0 (+https://aiclub.center)"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", "replace")


class TableParser(HTMLParser):
    """Extract all HTML tables as lists of rows of cell strings."""

    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._in_table = 0
        self._in_row = False
        self._in_cell = False
        self._cur_table: list[list[str]] = []
        self._cur_row: list[str] = []
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "table":
            self._in_table += 1
            if self._in_table == 1:
                self._cur_table = []
        elif tag == "tr" and self._in_table == 1:
            self._in_row = True
            self._cur_row = []
        elif tag in ("th", "td") and self._in_row:
            self._in_cell = True
            self._buf = []
        elif tag in ("div", "br", "small") and self._in_cell:
            self._buf.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("th", "td") and self._in_cell:
            self._in_cell = False
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            self._cur_row.append(text)
        elif tag == "tr" and self._in_row:
            self._in_row = False
            if any(self._cur_row):
                self._cur_table.append(self._cur_row)
        elif tag == "table" and self._in_table > 0:
            if self._in_table == 1 and self._cur_table:
                self.tables.append(self._cur_table)
            self._in_table -= 1

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._buf.append(data)


def parse_tables(html: str) -> list[list[list[str]]]:
    p = TableParser()
    p.feed(html)
    return p.tables


def md_table(rows: list[list[str]], max_rows: int = 35) -> str:
    if not rows:
        return "_暂无实时数据，请访问 [AI CLUB 官网](https://aiclub.center) 查看最新报价。_"
    header = rows[0]
    body = rows[1 : 1 + max_rows]
    ncols = len(header)
    clean = lambda s: s.replace("|", "\\|").strip()
    lines = [
        "| " + " | ".join(clean(c) for c in header) + " |",
        "| " + " | ".join("---" for _ in range(ncols)) + " |",
    ]
    for r in body:
        padded = (r + [""] * ncols)[:ncols]
        lines.append("| " + " | ".join(clean(c) for c in padded) + " |")
    return "\n".join(lines)


def extract_meta_desc(html: str) -> str:
    m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
    return html_lib.unescape(m.group(1)).strip() if m else ""


def extract_summary_pills(html: str) -> list[str]:
    clean_html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)
    pills = re.findall(r"(?:符合条件的报价|有货低价[^<\"\\]*|带质保有货低价|市场中位价|最近更新)：[^<\"\\]{1,40}", clean_html)
    seen, out = set(), []
    for p in pills:
        t = re.sub(r"\s+", " ", html_lib.unescape(p)).strip()
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def footer_block(live_path: str, today_str: str) -> str:
    return (
        f"\n---\n\n"
        f"- **实时筛选与最新库存**：[{SITE}{live_path}]({SITE}{live_path})\n"
        f"- **全网 AI 比价首页（AI CLUB）**：[{SITE}]({SITE})\n"
        f"- **每日 AI 降价榜**：[{SITE}/price-changes]({SITE}/price-changes)\n"
        f"- **免鉴权公开 MCP 接口**：`{SITE}/api/mcp`\n"
        f"- **快照生成时间（北京时间）**：{today_str}\n"
    )


def build_all(out_dir: Path) -> list[Path]:
    """GitHub mirror: question-driven static Pages site, README and open data (see geo_mirror_site.py)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from geo_mirror_site import build_mirror

    return build_mirror(out_dir)


def build_gitee_safe(out_dir: Path) -> list[Path]:
    """Export a 100% China-compliant, pure-technical LLM pricing benchmark repo for Gitee."""
    now_bj = datetime.now(BJ)
    today_str = now_bj.strftime("%Y-%m-%d %H:%M CST")
    date_only = now_bj.strftime("%Y-%m-%d")
    written: list[Path] = []

    def write(rel: str, content: str) -> None:
        p = out_dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content.strip() + "\n", encoding="utf-8")
        written.append(p)

    gitee_footer = (
        f"\n---\n\n"
        f"- **在线实时价格与汇率演示（AI CLUB）**：[{SITE}]({SITE})\n"
        f"- **在线模型百万 Token 成本估算**：[{SITE}/relays/models]({SITE}/relays/models)\n"
        f"- **包月 vs 按量 API 计算器**：[{SITE}/calculator]({SITE}/calculator)\n"
        f"- **公开 MCP 接口**：`{SITE}/api/mcp`\n"
        f"- **数据快照时间（北京时间）**：{today_str}\n"
    )

    # 1. Runnable Python cost calculator script
    calc_py = '''#!/usr/bin/env python3
"""CLI tool to estimate monthly LLM API costs vs $20/mo subscription across major 2026 models."""

MODELS = {
    "deepseek-v4-pro": ("DeepSeek V4 Pro", 1.32, 3.96),
    "deepseek-flash": ("DeepSeek Flash (V4.1)", 0.30, 1.20),
    "glm-5.4": ("GLM-5.4", 1.40, 4.40),
    "qwen4-max": ("Qwen4-Max", 1.50, 4.50),
    "kimi-k3.1-pro": ("Kimi K3.1 Pro", 2.00, 10.00),
    "minimax-m4": ("MiniMax-M4", 0.80, 3.10),
    "claude-sonnet-5.5": ("Claude Sonnet 5.5", 2.00, 10.00),
    "claude-opus-5.5": ("Claude Opus 5.5", 4.00, 20.00),
    "gpt-6.2-sol": ("GPT-6.2 Sol", 2.00, 10.00),
    "gpt-6.3-astra": ("GPT-6.3 Astra", 8.00, 40.00),
    "gemini-4-neon": ("Gemini 4 Neon", 3.00, 15.00),
    "grok-4.7": ("Grok 4.7", 2.00, 6.00),
}


def estimate_cny(in_usd: float, out_usd: float, in_m: float, out_m: float, fx: float = 7.2) -> float:
    return round((in_usd * in_m + out_usd * out_m) * fx, 2)


def main() -> None:
    in_m, out_m, fx = 5.0, 1.0, 7.2
    print(f"Monthly API cost benchmark ({in_m}M input + {out_m}M output tokens, FX={fx}):\\n")
    print(f"{'Model':<24} {'Official ($/1M)':<16} {'Est. Monthly (CNY)':>18}")
    print("-" * 60)
    for _, (name, in_u, out_u) in MODELS.items():
        cost = estimate_cny(in_u, out_u, in_m, out_m, fx)
        print(f"{name:<24} ${in_u:.2f} / ${out_u:<8.2f} ¥{cost:>16.2f}")


if __name__ == "__main__":
    main()
'''
    write("scripts/cost_calculator.py", calc_py)

    def strip_shop_text(text: str) -> str:
        # Remove any third-party shop/top-up/account sentences or table rows for Gitee compliance
        text = re.sub(r"第三方卡网：[^。]*。", "", text)
        lines = [
            line for line in text.splitlines()
            if not any(kw in line for kw in ("卡网", "代充", "成品号", "拼车", "/shops"))
        ]
        return "\n".join(lines).strip()

    # 2. Official regional subscription prices
    official_specs = [
        ("chatgpt-plus", "/md/prices/chatgpt/plus-month.md", "ChatGPT Plus 全球 163 国 App Store 公开标价对照"),
        ("claude-pro", "/md/prices/claude/pro-month.md", "Claude Pro 全球 App Store 公开标价对照"),
        ("gemini-pro", "/md/prices/gemini/ai-pro-month.md", "Gemini（Google AI Pro）全球 App Store 公开标价对照"),
    ]
    for slug, md_path, title in official_specs:
        raw_md = strip_shop_text(fetch_text(md_path))
        write(f"docs/official/{slug}.md", f"# {title}（{date_only}）\n\n{raw_md}\n{gitee_footer}")

    # 3. API per-1M-token pricing benchmark (official USD + CNY)
    relays_html = fetch_text("/relays/models")
    relays_tables = parse_tables(relays_html)
    api_md = (
        f"# 2026 主流大模型 API 每百万 Token 成本基准表（{date_only}）\n\n"
        f"> 覆盖国产旗舰（DeepSeek V4、GLM-5.4、Qwen4-Max、Kimi K3.1、MiniMax-M4）与海外主流模型（Claude 5.5、GPT-6、Gemini 4、Grok 4.7）的官方美元标价与人民币估算成本。\n\n"
        f"{md_table(relays_tables[0] if relays_tables else [], max_rows=25)}\n"
        f"{gitee_footer}"
    )
    write("docs/api-pricing.md", api_md)

    # 4. Daily official price changes (strictly filter out any third-party shop rows)
    pc_html = fetch_text("/price-changes")
    pc_tables = parse_tables(pc_html)
    pc_parts = [
        f"# AI 大模型官方定价与 API 成本每日变动记录（{date_only}）\n",
        "> 仅收录公开官方美区标价、App Store 公开地区标价与主流模型 API 成本变动记录。\n",
    ]
    for t_idx, tbl in enumerate(pc_tables):
        safe_rows = [tbl[0]] + [r for r in tbl[1:] if not any(kw in " ".join(r) for kw in ("卡网", "代充", "成品号", "拼车"))]
        if len(safe_rows) > 1:
            pc_parts.append(f"## 变动明细表 {t_idx + 1}\n\n{md_table(safe_rows, max_rows=20)}\n")
    pc_parts.append(gitee_footer)
    write("docs/price-changes.md", "\n".join(pc_parts))

    # 5. Pure technical / objective comparison guides (no top-up/shared/circumvention content)
    safe_guides = [
        ("chatgpt-vs-claude", "ChatGPT 和 Claude 哪个好？2026 日常对话、写作与编程对比"),
        ("cheapest-ai-for-coding", "写代码用哪个 AI 最便宜？2026 主流编程工具与国产模型月成本测算"),
        ("chatgpt-free-vs-plus", "ChatGPT 免费版和 Plus 有什么区别？2026 功能与额度对比"),
    ]
    for gslug, gtitle in safe_guides:
        try:
            g_md = fetch_text(f"/md/guides/{gslug}.md")
        except Exception:
            continue
        # Strip any third-party shop links to keep Gitee 100% pure technical/official
        clean_md = "\n".join(
            line for line in g_md.splitlines()
            if not any(kw in line for kw in ("卡网", "代充", "成品号", "拼车", "/shops"))
        )
        write(f"docs/guides/{gslug}.md", f"# {gtitle}\n\n{clean_md.strip()}\n{gitee_footer}")

    # 6. Open MCP Server & llms.txt integration doc
    mcp_md = f"""# AI CLUB 公开 MCP Server 与 `llms.txt` 接入指南

AI CLUB 提供免鉴权的公开 **Model Context Protocol (MCP)** 接口与纯文本索引，方便在 Claude Desktop、Cursor、Windsurf 或自研 AI Agent 中实时查询全球 AI 官方订阅价格与大模型每百万 Token 成本。

## 开放端点

- **MCP 端点**：`{SITE}/api/mcp`
- **LLMs 索引**：`{SITE}/llms.txt`
- **双语 RSS 订阅**：`{SITE}/rss.xml`

## Cursor / Claude Desktop 配置示例

```json
{{
  "mcpServers": {{
    "aiclub-pricing": {{
      "url": "{SITE}/api/mcp"
    }}
  }}
}}
```
{gitee_footer}"""
    write("docs/mcp-guide.md", mcp_md)

    # 7. Clean pure-technical README.md for Gitee
    readme = f"""# AI 大模型官方订阅与 API 成本基准库（AI LLM Pricing Benchmark）

> **在线实时交互演示（AI CLUB）**：[https://aiclub.center]({SITE})  
> **数据更新日期（北京时间）**：`{today_str}`

本项目为面向开发者的开源 AI 定价基准数据集与 Python 成本测算工具，汇总全球 **163 个国家/地区** Apple App Store 官方公开标价，以及 **DeepSeek V4、GLM-5.4、Qwen4-Max、Kimi K3.1、MiniMax-M4、Claude 5.5、GPT-6、Gemini 4、Grok 4.7** 等主流大模型的每百万 Token 成本估算。

---

## 目录索引

| 文档 / 脚本 | 内容说明 |
| :--- | :--- |
| [`scripts/cost_calculator.py`](./scripts/cost_calculator.py) | Python 命令行脚本：一键测算 12 款主流大模型月度 API 支出与包月盈亏平衡点 |
| [`docs/api-pricing.md`](./docs/api-pricing.md) | 2026 主流大模型 API 每百万 Token 官方标价与人民币成本对照表 |
| [`docs/official/chatgpt-plus.md`](./docs/official/chatgpt-plus.md) | ChatGPT Plus 全球 163 国 App Store 公开标价对照 |
| [`docs/official/claude-pro.md`](./docs/official/claude-pro.md) | Claude Pro 全球 App Store 公开标价对照 |
| [`docs/official/gemini-pro.md`](./docs/official/gemini-pro.md) | Gemini（Google AI Pro）全球 App Store 公开标价对照 |
| [`docs/price-changes.md`](./docs/price-changes.md) | 每日官方定价与 API 成本变动记录 |
| [`docs/guides/cheapest-ai-for-coding.md`](./docs/guides/cheapest-ai-for-coding.md) | 写代码用哪个 AI 最便宜？主流编程工具与国产模型月成本测算 |
| [`docs/guides/chatgpt-vs-claude.md`](./docs/guides/chatgpt-vs-claude.md) | ChatGPT 和 Claude 哪个好？日常对话、写作与编程客观对比 |
| [`docs/guides/chatgpt-free-vs-plus.md`](./docs/guides/chatgpt-free-vs-plus.md) | ChatGPT 免费版和 Plus 区别客观对比 |
| [`docs/mcp-guide.md`](./docs/mcp-guide.md) | 免鉴权公开 MCP 接口（`{SITE}/api/mcp`）与 `llms.txt` 接入文档 |

## 快速运行 Python 成本测算脚本

```bash
python3 scripts/cost_calculator.py
```

## 在线实时查询

- 全网 AI 价格实时查询：[AI CLUB（aiclub.center）]({SITE})
- 大模型每百万 Token 成本估算：[{SITE}/relays/models]({SITE}/relays/models)
- 包月订阅 vs 按量 API 计算器：[{SITE}/calculator]({SITE}/calculator)
"""
    write("README.md", readme)
    return written


def looks_like_site_repo(out_dir: Path) -> bool:
    return (out_dir / "package.json").exists() or (out_dir / "app").is_dir()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="Mirror repository directory (never the aiclub.center site repo)")
    parser.add_argument("--gitee-safe", action="store_true", help="Export China-compliant pure-technical subset for Gitee")
    parser.add_argument("--org-root", action="store_true", help="Export the aiclub-center.github.io root site (robots.txt / sitemap index)")
    args = parser.parse_args()
    out_dir = Path(args.out).resolve()
    if looks_like_site_repo(out_dir):
        raise SystemExit(f"Refusing to export into {out_dir}: it looks like the website repository")
    if args.org_root:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from geo_mirror_site import build_org_root

        files = build_org_root(out_dir)
    else:
        files = build_gitee_safe(out_dir) if args.gitee_safe else build_all(out_dir)
    print(f"EXPORTED {len(files)} files into {out_dir}")
    for f in files:
        print(f"  {f.relative_to(out_dir).as_posix()} ({f.stat().st_size} B)")


if __name__ == "__main__":
    main()
