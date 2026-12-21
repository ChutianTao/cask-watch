# CaskWatch

[![Deploy Report](https://github.com/ChutianTao/cask-watch/actions/workflows/pages.yml/badge.svg)](https://github.com/ChutianTao/cask-watch/actions/workflows/pages.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)

CLI and static HTML report generator benchmarking real-time **Ontario LCBO** tax-inclusive whisky prices against **verified Chinese e-commerce deal prices**, normalized to **CAD per 750 mL**.

**[Live Report →](https://chutiantao.github.io/cask-watch/)** · Auto-updated every Monday & Friday at 14:30 UTC via GitHub Actions (aligned with LCBO's Monday LTO promo cycle).

## Overview

- **Upstream Pricing**: Queries LCBO's Coveo API (`api.lcbo.dev` GraphQL fallback) for live retail/promo prices, stock, and sales rank; aggregates verified buyer deals across 京东自营, 天猫国际, and 拼多多 (`guangdiu.com`) using IQR outlier filtering to compute the **median `700 mL` street price**.
- **Normalization**: Converts currencies via daily **Bank of Canada Valet API** exchange rates, scales `500 mL` / `700 mL` / `1 L` bottlings to `CAD / 750 mL`, and computes `700 mL` CNY break-even thresholds.
- **Tiered Watchlist (`hot_skus.json`)**: Ships with a **30-SKU Core** list (`<2.0×` CN price) and a **90-SKU Extended** catalog (`≤2.5×` CN price) spanning Single Malt, Japanese, Irish, Blended, Blended Malt, and Canadian whiskies.
- **Single-File HTML Report**: Zero-dependency interactive report with Core/Extended scope toggle, active LTO promo spotlight, multi-select filters, tasting & community notes, deal-sample drawers, and `localStorage` price/FX overrides.

## Quick Start

```bash
# Install
uv sync

# Run 90-SKU comparison and generate cask_watch_report.html
uv run cask-watch
uv run cask-watch compare -o output/cask_watch_report.html --open

# Discover live LCBO on-sale & top-selling whiskies
uv run cask-watch discover
uv run cask-watch discover --mode hybrid --max-ratio 1.8 --sort value --open

# Export to Markdown / JSON or inspect SKUs & cache
uv run cask-watch compare -o output/comparison.md
uv run cask-watch compare -o output/comparison.json
uv run cask-watch list
uv run cask-watch show 12385
uv run cask-watch cache-clear
```

## Configuration

Override defaults via `CASK_WATCH_*` environment variables or `.env`:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `CASK_WATCH_CACHE_DIR` | `~/.cache/cask-watch` | SQLite cache directory |
| `CASK_WATCH_CACHE_TTL_SECONDS` | `21600` | Price cache TTL (6 hours) |
| `CASK_WATCH_MAX_CONCURRENCY` | `6` | Max concurrent HTTP requests |
| `CASK_WATCH_PROXY_URL` | `None` | Optional HTTP/SOCKS proxy URL |
| `CASK_WATCH_RATE_CNY_TO_CAD` | `0.19` | Offline fallback CNY→CAD rate |

## Development

```bash
uv run pytest
```
