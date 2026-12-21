# CaskWatch

[![Deploy Interactive Report](https://github.com/ChutianTao/cask-watch/actions/workflows/pages.yml/badge.svg)](https://github.com/ChutianTao/cask-watch/actions/workflows/pages.yml)

Multi-region whisky price comparison CLI & interactive Visual Gallery report generator. Compares **LCBO (Ontario)** real-time tax-in retail & promo prices against **Chinese actual street/deal transaction prices** (京东自营 / 天猫 / 拼多多近期好价中位数) on a unified **750ml CAD** basis.

> ### [打开最新在线交互式比价画廊 →](https://chutiantao.github.io/cask-watch/)
> 由 GitHub Actions 每周一、五（多伦多时间 9:30 / 夏令时 10:30，贴合 LCBO 周一换档的零售 LTO 促销周期与周末前买酒高峰）自动抓取 LCBO 实时价与国内好价并发布到 GitHub Pages，在手机 GitHub App 或浏览器中一键直达。

## Highlights

- **双层精选酒单（一键切换）**：
  - **精选小名单（30 款 `core`）**：高人气且 LCBO 价差 `<2×` 的核心酒款（苏威单麦、日威、爱尔兰、调和麦芽）。
  - **扩展大名单（90 款 `core + extended`）**：在 30 款基础上扩展 60 款国内外高口碑酒款，全部经 LCBO 现货实测且价差 `≤2.5×`，覆盖 **Single Malt（苏格兰各产区 + 台湾/印度/威尔士）、Japanese、Irish、Blended、Blended Malt、Canadian** 六大品类。
- **LCBO 实时价格与促销高亮**：直连 LCBO Coveo API（`api.lcbo.dev` GraphQL 兜底），实时获取含税价、当期立减折扣（`On Sale`）、月销排名、容量、库存状态与官方酒瓶图。
- **国内真实成交中位价（`cn_market`）**：聚合京东自营/天猫/拼多多近期爆料成交记录（`guangdiu.com`），自动标准化多瓶装与容量（`500ml` / `700ml` / `1L`），通过 IQR 剔除异常值与小酒版，计算 **700ml 真实成交中位价**；无近期爆料时回退参考行情。
- **视觉比价画廊 HTML 报告**：单文件自包含交互报告，支持大小名单切换、顶部促销专区、多选可反选筛选（`LCBO 促销` / `LCBO ≤1.5× 值得买` / `口粮好价 LCBO ≤$90` / `LCBO 更便宜`）、分段排序、客观「工艺与风味」+ 两条「社区评价」、可展开好价明细抽屉，以及手填实付价/实时汇率微调（原地重算不跳序，`localStorage` 持久化）。
- **实时发现命令（`discover`）**：无需维护清单，直接拉取 LCBO 当前促销与月度热销威士忌，自动匹配国内成交价并按划算度/立减额排序。

## Install

```bash
uv sync
```

## Quick Start

```bash
# Run full 90-SKU comparison & generate the interactive HTML Visual Gallery (output/cask_watch_report.html)
uv run cask-watch

# Generate and open in your default browser
uv run cask-watch compare --open

# Discover live LCBO on-sale & best-selling whiskies (hybrid mode with auto CN matching)
uv run cask-watch discover
uv run cask-watch discover --mode on-sale --category single-malt
uv run cask-watch discover --mode hybrid --max-ratio 1.8 --sort value --open

# Export to Markdown or JSON
uv run cask-watch compare --output comparison.md
uv run cask-watch compare --output comparison.json

# List tracked SKUs or inspect a single SKU
uv run cask-watch list
uv run cask-watch show 12385

# Cache management
uv run cask-watch cache-stats
uv run cask-watch cache-clear
```

## How It Works

```text
hot_skus.json (30 core + 60 extended SKUs) ──┐
                                             ├──→ Concurrent Orchestrator ──┬──→ LCBO Coveo API (primary) / lcbo.dev (fallback) ──→ Retail & Promo CAD + Stock + Image
LCBO Coveo Discovery (`discover`) ───────────┘                              ├──→ Bank of Canada Valet API ────────────────────────→ Live FX Rates (CNY/GBP/EUR/USD → CAD)
                                                                            ├──→ CN Market Provider ──────────────────────────────→ Actual Deal Median (CNY/700ml → CAD/750ml)
                                                                            └──→ Link Providers ──────────────────────────────────→ Encoded Search URLs (JD/TB/SMZDM/TWE/MoM)
```

## Project Structure

```text
.github/workflows/pages.yml   # Mon/Fri & on-push GitHub Pages auto-deploy workflow
src/cask_watch/
├── config/                   # Pydantic settings & defaults
├── data/hot_skus.json        # 90 curated SKUs (30 core + 60 extended) with tasting notes & reviews
├── models/                   # WhiskyProduct, PricePoint, ComparisonResult schemas
├── providers/                # LCBO Coveo/GraphQL, CN deal aggregator, search-link providers
├── services/                 # Async orchestrator, discovery, FX (Bank of Canada), normalizer, SQLite cache
├── output/                   # Visual Gallery HTML generator, Rich terminal table, Markdown/JSON export
└── main.py                   # Typer CLI entry point
tests/                        # Unit tests (pytest)
```

## Development & Testing

```bash
uv run pytest
```
