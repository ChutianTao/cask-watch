# CaskWatch

[![Deploy Report](https://github.com/ChutianTao/cask-watch/actions/workflows/pages.yml/badge.svg)](https://github.com/ChutianTao/cask-watch/actions/workflows/pages.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)

CLI and static HTML report generator benchmarking real-time **Ontario LCBO** tax-inclusive whisky prices against **verified Chinese e-commerce deal prices**, normalized to **CAD per 750 mL**.

## Live Reports

Auto-updated every **Monday & Friday at 14:30 UTC** via GitHub Actions (aligned with LCBO's Monday LTO promo cycle):

| Report | Scope | Link |
| :--- | :--- | :--- |
| **Curated Watchlist (`compare`)** | Fixed 90-SKU catalog (30 Core + 60 Extended) with hand-tuned CN matching & community notes | [Open Curated Report →](https://chutiantao.github.io/cask-watch/) |
| **Live Discover Radar (`discover`)** | Real-time LCBO on-sale & top-selling 40-SKU discovery across all whisky categories | [Open Discover Report →](https://chutiantao.github.io/cask-watch/discover.html) |

## Overview

- **Upstream Pricing**: Batch-queries LCBO's Coveo API (auto-resolving & 24h-caching the public storefront token, with `api.lcbo.dev` GraphQL fallback) for live retail/promo prices, stock, sales rank, and user ratings; aggregates verified buyer deals across 京东自营, 天猫国际, and 拼多多 (`guangdiu.com`) with recency & IQR outlier filtering to compute the **median `700 mL` street price** (backed by full 90-SKU reference fallbacks).
- **Normalization**: Converts currencies via daily **Bank of Canada Valet API** exchange rates, scales `500 mL` / `700 mL` / `1 L` bottlings to `CAD / 750 mL`, and computes `700 mL` CNY / GBP / EUR break-even thresholds.
- **Tiered Watchlist (`hot_skus.json`)**: Ships with a **30-SKU Core** list (`<2.0×` CN price) and a **90-SKU Extended** catalog (`≤2.5×` CN price) spanning Single Malt, Japanese, Irish, Blended, Blended Malt, and Canadian whiskies.
- **Single-File HTML Reports**: Zero-dependency interactive reports built from static `output/assets/` templates with English-first bottle titles, LCBO star ratings & monthly sales ranks, active LTO promo spotlights, multi-select filters, tasting & community notes, expandable deal-sample & UK/EU break-even drawers (`TWE` / `MoM` / `FineDrams`), and `localStorage` price/FX overrides (`compare` adds a Core/Extended scope toggle; `discover` adds a `LIVE DISCOVER` badge & promo/top-seller breakdown).

## How `discover` Selects Bottles

`cask-watch discover` queries LCBO's live catalog instead of the fixed 90-SKU list:

1. **Base Filters**: Buyable `700–750 mL` whiskies priced `$40–$250 CAD` (configurable via `--min-price` / `--max-price`), defaulting to `--category all` (also supports `fine`, `scotch`, `single-malt`, `japanese`, `bourbon`, `irish`).
2. **Hybrid Quota (`25:15`)**: At default `--limit 40` (max `60`), `hybrid` mode allocates **25 on-sale** + **15 non-promo top sellers** (scaling `5:3` for custom `-n`). If one pool has fewer candidates than its quota, remaining slots automatically backfill from the other pool.
3. **Discount Depth & Bayesian LCBO Rating**:
   - **On-sale pool**: Ranked primarily by discount value (`% off` + capped CAD savings), adjusted by LCBO user rating (`ec_rating` & `avg_reviews`) and a sales-rank tie-breaker — so deep discounts beat token `$1–$2` promos.
   - **Non-promo top-seller pool**: Strictly excludes on-sale items and ranks by LCBO monthly sales rank combined with LCBO user rating.
   - **Low-review-count protection**: Ratings are smoothed via Bayesian shrinkage `(n × R + 15 × 4.2) / (n + 15)`, preventing 1-review `5.0★` bottles from outranking well-reviewed classics while keeping unrated bottles neutral.
4. **Brand Diversity Cap**: Caps each brand at **3 bottles** (normalizing prefixes like `The Glenlivet` / `Glenlivet`), relaxing only if a narrow category cannot otherwise fill `--limit`.
5. **CN Price Matching**: Reuses curated rules from `hot_skus.json` on SKU hits and auto-generates Chinese queries from brand/age/cask expressions for newly discovered bottles.

## Quick Start

```bash
# Install
uv sync

# Run 90-SKU comparison and generate cask_watch_report.html
uv run cask-watch
uv run cask-watch compare -o output/cask_watch_report.html --open

# Discover live LCBO on-sale & top-selling whiskies (default: 40 SKUs = 25 on-sale + 15 top sellers, all categories)
uv run cask-watch discover
uv run cask-watch discover --mode hybrid --category single-malt -n 30 --max-ratio 1.8 --sort value --open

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
| `CASK_WATCH_LCBO_COVEO_TOKEN` | `None` | Optional Coveo token override (auto-resolved from `lcbo.com` & cached 24h when unset) |
| `CASK_WATCH_RATE_CNY_TO_CAD` | `0.19` | Offline fallback CNY→CAD rate |

## Development

```bash
uv run pytest
```
