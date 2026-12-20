# CaskWatch

Multi-region whisky price comparison CLI & interactive report generator. Compares **LCBO (Ontario)** real-time retail prices against **Chinese actual street/deal transaction prices** (京东自营 / 天猫 / 拼多多近期好价中位数) and overseas liquor sites.

## Install

```bash
uv sync
```

## Quick Start

```bash
# Run full comparison & generate an interactive HTML report (cask_watch_report.html)
uv run cask-watch

# Discover live LCBO on-sale & best-selling whiskies (hybrid mode with auto CN matching)
uv run cask-watch discover
uv run cask-watch discover --mode on-sale --category single-malt
uv run cask-watch discover --mode hybrid --max-ratio 1.8 --sort value --open

# Generate and automatically open in your default browser
uv run cask-watch compare --open

# Choose from 3 distinct HTML report styles (or generate all 3 at once)
uv run cask-watch compare --style amber      # Dark connoisseur lounge
uv run cask-watch compare --style editorial  # Bloomberg/FT buyer's arbitrage matrix
uv run cask-watch compare --style bento      # Visual bottle showcase card grid
uv run cask-watch compare --style all -o output/report.html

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
hot_skus.json (30 curated SKUs) ──┐
                                  ├──→ Concurrent Orchestrator ──┬──→ LCBO Coveo API (primary) / lcbo.dev (fallback) ──→ Retail & Promo CAD + Stock + Image
LCBO Coveo Discovery (`discover`) ┘                              ├──→ Bank of Canada Valet API ────────────────────────→ Live FX Rates (CNY/GBP/EUR/USD → CAD)
                                                                 ├──→ CN Market Provider ──────────────────────────────→ Actual Deal Median (CNY/700ml → CAD/750ml)
                                                                 └──→ Link Providers ──────────────────────────────────→ Encoded Search URLs (JD/TB/SMZDM/TWE/MoM)
```

- **LCBO (Live Prices & Promos)**: Queries LCBO's public Coveo Search API (with `api.lcbo.dev` GraphQL fallback) for real-time tax-in CAD prices, active `On Sale` promo discounts & regular prices, monthly sales ranks, bottle volume, stock status, and official bottle thumbnails.
- **Live Discovery (`discover`)**: Pulls currently on-sale (`--mode on-sale`), monthly best-selling (`--mode top`), or combined (`--mode hybrid`) 700–750ml whiskies from LCBO by category (`fine`, `scotch`, `single-malt`, `japanese`, `irish`, `bourbon`, `all`). Reuses curated Chinese matching rules from `hot_skus.json` when matched, auto-generates CN brand/age queries for new SKUs, and supports `--max-ratio` filtering (e.g. hide bottles >1.8× CN price) and `--sort value|discount|rank`.
- **Curated Watchlist (`hot_skus.json`)**: 30 popular, LCBO-available whiskies (Scotch Single Malt, Japanese, Irish, Blended Malt) curated for strong community demand and reasonable LCBO pricing (<2× China street price).
- **Chinese Actual Transaction Prices (`cn_market`)**: Rather than using inflated flagship MSRP, aggregates recent verified buyer deal prices across JD Self-Operated, Tmall, and Pinduoduo via public SSR deal feeds (`guangdiu.com`), automatically normalizing multi-bottle bundles & bottle volumes (`500ml` / `700ml` / `1L`), filtering out miniatures & outliers via IQR, and computing the **median 700ml transaction price**.
- **Live Exchange Rates**: Automatically fetches official daily CAD exchange rates from the Bank of Canada Valet API (12h cache, offline fallback, plus live slider/input adjustment inside the HTML report).
- **Interactive HTML Reports**: Self-contained single-file `.html` reports featuring bottle photos, LCBO promo badges, automatic 700ml break-even lines (`国内打平线` / `英淘打平线`), expandable deal evidence drawers, community buzz notes (`小红书` / `Reddit` / `知乎`), and `localStorage`-persisted manual price overrides.

## Development & Testing

```bash
uv run pytest
```
