# WhiskyCompare

Multi-region whisky price comparison CLI. Compares **LCBO (Ontario)** prices against Chinese e-commerce and overseas liquor sites.

## Install

```bash
uv sync
```

## Usage

```bash
# Compare all 26 tracked hot SKUs (LCBO prices + search links)
uv run whiskycompare compare

# Export to markdown
uv run whiskycompare compare --output comparison.md

# List all tracked SKUs
uv run whiskycompare list

# Show a single SKU
uv run whiskycompare show 12385

# Cache management
uv run whiskycompare cache-stats
uv run whiskycompare cache-clear
```

## Output

```
╭─────────────────────────────────────────────────┬─────────╮
│Product                                          │     LCBO│
├─────────────────────────────────────────────────┼─────────┤
│Glenfiddich 12 Year Old 12yr                     │   $79.95│
│Ardbeg 10 Year Old Islay 10yr                    │  $120.25│
│...                                              │         │
╰─────────────────────────────────────────────────┴─────────╯
```

Each product row includes LCBO price (CAD) and 🔗 search links to JD.com, Taobao, The Whisky Exchange, and Master of Malt for manual price checking.

## Why only LCBO prices?

LCBO provides a **public GraphQL API** (`lcbo.dev`) that returns real-time prices without authentication or anti-bot challenges. This is the only source we can query programmatically.

The other four providers — **JD.com (京东)**, **Taobao (淘宝)**, **The Whisky Exchange**, and **Master of Malt** — all employ aggressive anti-automation measures:

| Site | Protection | Result |
|------|-----------|--------|
| JD.com (京东) | CAPTCHA, JS challenges | Blocked |
| Taobao (淘宝) | Login wall, CAPTCHA | Blocked |
| The Whisky Exchange | Cloudflare | 403 |
| Master of Malt | Rate limiting | 429 |

Our approach: **don't fight anti-bot systems**. Instead, we generate clickable search links for each blocked site, so you can manually look up prices in your browser — the same way you would normally shop.

## SKU Selection

The 26 tracked whiskies are curated from three signals:

- **LCBO sales & ratings** (Ontario demand)
- **Chinese social media** — 小红书, 抖音, B站, 知乎 discussion volume
- **English social media** — Reddit (r/Scotch, r/whiskey), YouTube reviewers

All SKUs are verified as currently available at LCBO, in the $50–135 CAD range per 750ml.

## How It Works

```
hot_skus.json ──→ Orchestrator ──→ LCBO API (GraphQL) ──→ Prices
                      │
                      └──→ Link Providers ──→ Search URLs (JD/TB/TWE/MoM)
                                     │
                                     └──→ 🔗 Clickable links in output
```

- **LCBO**: Queries `api.lcbo.dev` GraphQL endpoint by SKU
- **Link providers**: Generate search URLs from product names (Chinese names for JD/Taobao, English for TWE/MoM)
- **Cache**: SQLite-backed, 1-hour TTL. Speeds up repeated runs.
- **Output**: Rich terminal table + optional markdown/JSON export

## Tech

Python 3.12+, [typer](https://typer.tiangolo.com/), [rich](https://rich.readthedocs.io/), [httpx](https://www.python-httpx.org/), [pydantic](https://docs.pydantic.dev/).
