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
hot_skus.json ──→ Concurrent Orchestrator ──┬──→ LCBO GraphQL API (api.lcbo.dev) ──→ Retail CAD + Stock + Bottle Image
                                            ├──→ Bank of Canada Valet API ─────────→ Live FX Rates (CNY/GBP/EUR/USD → CAD)
                                            ├──→ CN Market Provider ───────────────→ Actual Deal Median (CNY/700ml → CAD/750ml)
                                            └──→ Link Providers ───────────────────→ Encoded Search URLs (JD/TB/SMZDM/TWE/MoM)
```

- **LCBO**: Queries `api.lcbo.dev` GraphQL endpoint by SKU for real-time tax-in CAD prices, bottle volume, stock status, and bottle thumbnails.
- **Chinese Actual Transaction Prices (`cn_market`)**: Rather than using inflated flagship MSRP, aggregates recent verified buyer deal prices across JD Self-Operated, Tmall, and Pinduoduo via public SSR deal feeds (`guangdiu.com`), automatically normalizing multi-bottle bundles & bottle volumes (`500ml` / `700ml` / `1L`), filtering out miniatures & outliers via IQR, and computing the **median 700ml transaction price**.
- **Live Exchange Rates**: Automatically fetches official daily CAD exchange rates from the Bank of Canada Valet API (12h cache, offline fallback, plus live slider/input adjustment inside the HTML report).
- **Interactive HTML Reports**: Self-contained single-file `.html` reports featuring bottle photos, automatic 700ml break-even lines (`国内打平线` / `英淘打平线`), expandable deal evidence drawers, community buzz notes (`小红书` / `Reddit` / `知乎`), and `localStorage`-persisted manual price overrides.

## Development & Testing

```bash
uv run pytest
```
