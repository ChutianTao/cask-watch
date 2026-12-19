"""Self-contained HTML/CSS/JS templates for the 3 distinct report styles."""

from typing import Literal


def render_html_document(payload_json: str, style: Literal["amber", "editorial", "bento"]) -> str:
    css = _STYLES_CSS[style]
    title_map = {
        "amber": "CaskWatch · 琥珀酒窖跨区比价报告",
        "editorial": "CaskWatch · 威士忌跨区买手矩阵内参",
        "bento": "CaskWatch · 威士忌视觉比价画廊",
    }
    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-style="{style}">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title_map[style]}</title>
<style>
{_COMMON_RESET_CSS}
{css}
</style>
</head>
<body>
<div id="app"></div>
<script id="whisky-data" type="application/json">{payload_json}</script>
<script>
{_CLIENT_APP_JS}
</script>
</body>
</html>
"""


_COMMON_RESET_CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html { -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility; }
button, input, select { font: inherit; }
a { text-decoration: none; color: inherit; }
.mono { font-family: 'JetBrains Mono', 'IBM Plex Mono', 'SF Mono', ui-monospace, Menlo, Consolas, monospace; font-variant-numeric: tabular-nums; }
.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0,0,0,0); }
"""

_AMBER_CSS = """
:root {
  --bg: #0f0c0a;
  --surface: #181310;
  --surface-2: #221b16;
  --surface-3: #2c231c;
  --border: #352a21;
  --border-strong: #4d3c2e;
  --text: #f6efe6;
  --text-2: #b5a596;
  --text-3: #7d6d5f;
  --amber: #e59a38;
  --amber-soft: rgba(229, 154, 56, 0.14);
  --cn-win: #38c982;
  --cn-win-soft: rgba(56, 201, 130, 0.14);
  --ca-win: #f06a54;
  --ca-win-soft: rgba(240, 106, 84, 0.15);
  --radius: 14px;
}
body {
  background: radial-gradient(circle at 18% 0%, #241911 0%, var(--bg) 52%);
  color: var(--text);
  font-family: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Noto Sans SC', 'Inter', sans-serif;
  line-height: 1.5;
  min-height: 100vh;
  padding-bottom: 64px;
}
.container { max-width: 1240px; margin: 0 auto; padding: 32px 20px; }

/* Header */
.amber-hero {
  border: 1px solid var(--border);
  background: linear-gradient(135deg, rgba(38,28,20,0.92) 0%, rgba(21,16,13,0.96) 100%);
  border-radius: 20px;
  padding: 28px 32px;
  margin-bottom: 22px;
  box-shadow: 0 18px 48px rgba(0,0,0,0.45);
  position: relative;
  overflow: hidden;
}
.amber-hero::after {
  content: '';
  position: absolute; top: -80px; right: -80px; width: 260px; height: 260px;
  background: radial-gradient(circle, rgba(229,154,56,0.18), transparent 70%);
  pointer-events: none;
}
.eyebrow {
  display: inline-flex; align-items: center; gap: 8px;
  font-size: 12px; letter-spacing: 0.12em; text-transform: uppercase;
  color: var(--amber); background: var(--amber-soft);
  padding: 4px 12px; border-radius: 999px; border: 1px solid rgba(229,154,56,0.28);
  margin-bottom: 12px;
}
.hero-top { display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap; }
.hero-title {
  font-family: 'Georgia', 'Songti SC', 'Noto Serif SC', serif;
  font-size: 30px; font-weight: 700; color: #fffaf2; letter-spacing: -0.01em;
}
.hero-sub { color: var(--text-2); font-size: 14px; margin-top: 6px; }
.fx-box {
  display: flex; gap: 12px; flex-wrap: wrap; align-items: center;
  background: rgba(15,12,10,0.65); border: 1px solid var(--border);
  padding: 10px 14px; border-radius: 12px;
}
.fx-field { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--text-2); }
.fx-field input {
  width: 72px; background: var(--surface-2); border: 1px solid var(--border-strong);
  color: var(--amber); border-radius: 6px; padding: 3px 7px; text-align: right; font-weight: 600;
}

/* KPI strip */
.kpi-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 14px; margin-bottom: 22px;
}
.kpi-card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 16px 20px;
}
.kpi-label { font-size: 12px; color: var(--text-2); margin-bottom: 6px; }
.kpi-val { font-size: 24px; font-weight: 700; color: var(--text); }
.kpi-note { font-size: 12px; color: var(--text-3); margin-top: 4px; }

/* Controls */
.toolbar {
  display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 14px 18px; margin-bottom: 18px;
}
.pill-group { display: flex; flex-wrap: wrap; gap: 6px; }
.pill {
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text-2);
  padding: 6px 12px; border-radius: 999px; font-size: 12.5px; cursor: pointer; transition: 0.15s;
}
.pill:hover { border-color: var(--amber); color: var(--text); }
.pill.active { background: var(--amber); border-color: var(--amber); color: #16100b; font-weight: 600; }
.search-sort { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
.input-dark, .select-dark {
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
  padding: 7px 12px; border-radius: 9px; font-size: 13px;
}
.input-dark:focus, .select-dark:focus { outline: none; border-color: var(--amber); }

/* Connoisseur Rows */
.lounge-list { display: flex; flex-direction: column; gap: 12px; }
.lounge-card {
  background: var(--surface); border: 1px solid var(--border);
  border-radius: var(--radius); overflow: hidden; transition: border-color 0.18s;
}
.lounge-card:hover { border-color: var(--border-strong); }
.lounge-main {
  display: grid;
  grid-template-columns: 74px minmax(230px, 1.35fr) minmax(155px, 0.8fr) minmax(175px, 0.9fr) minmax(220px, 1.1fr);
  gap: 16px; align-items: center; padding: 16px 20px;
}
@media (max-width: 980px) {
  .lounge-main { grid-template-columns: 64px 1fr; }
}
.bottle-thumb {
  width: 66px; height: 84px; border-radius: 10px;
  background: radial-gradient(circle at 50% 35%, #2e231b, #140f0c);
  border: 1px solid var(--border); display: flex; align-items: center; justify-content: center;
  overflow: hidden; flex-shrink: 0;
}
.bottle-thumb img { width: 100%; height: 100%; object-fit: contain; padding: 4px; background: #fff; }
.title-cn { font-size: 16px; font-weight: 700; color: #fff8ee; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.title-en { font-size: 12.5px; color: var(--text-2); margin-top: 2px; }
.meta-badges { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 7px; }
.badge {
  font-size: 11px; padding: 2px 8px; border-radius: 6px;
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text-2);
}
.badge-amber { color: var(--amber); border-color: rgba(229,154,56,0.35); background: var(--amber-soft); }
.badge-oos { color: #f87171; border-color: rgba(248,113,113,0.35); }

.price-col-label { font-size: 11px; color: var(--text-3); text-transform: uppercase; letter-spacing: 0.05em; }
.price-big { font-size: 19px; font-weight: 700; margin-top: 2px; }
.price-sub { font-size: 12px; color: var(--text-2); margin-top: 2px; }
.price-range { font-size: 11px; color: var(--text-3); margin-top: 2px; }

/* Butterfly diverging bar */
.butterfly-wrap { display: flex; flex-direction: column; gap: 6px; }
.verdict-row { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.win-pill { font-size: 12px; font-weight: 700; padding: 3px 10px; border-radius: 999px; }
.win-cn { background: var(--cn-win-soft); color: var(--cn-win); border: 1px solid rgba(56,201,130,0.32); }
.win-ca { background: var(--ca-win-soft); color: var(--ca-win); border: 1px solid rgba(240,106,84,0.32); }
.win-tie { background: var(--surface-2); color: var(--text-2); }
.bfly-track {
  position: relative; height: 8px; background: var(--surface-3); border-radius: 999px; overflow: hidden;
}
.bfly-mid { position: absolute; left: 50%; top: 0; bottom: 0; width: 2px; background: var(--text-3); z-index: 2; }
.bfly-fill-cn { position: absolute; left: 50%; top: 0; bottom: 0; background: linear-gradient(90deg, #279b63, #38c982); border-radius: 0 999px 999px 0; }
.bfly-fill-ca { position: absolute; right: 50%; top: 0; bottom: 0; background: linear-gradient(270deg, #c94c38, #f06a54); border-radius: 999px 0 0 999px; }
.breakeven-line { font-size: 11.5px; color: var(--text-2); }
.drawer-btn {
  background: transparent; border: none; color: var(--amber); font-size: 12px;
  cursor: pointer; text-align: left; padding: 0; margin-top: 2px;
}
.drawer-btn:hover { text-decoration: underline; }

/* Expandable Drawer */
.lounge-drawer {
  border-top: 1px solid var(--border); background: #130f0c;
  padding: 16px 22px; display: none;
}
.lounge-card.open .lounge-drawer { display: block; }
.drawer-grid { display: grid; grid-template-columns: 1.2fr 1fr; gap: 20px; }
@media (max-width: 820px) { .drawer-grid { grid-template-columns: 1fr; } }
.drawer-h { font-size: 12px; font-weight: 600; color: var(--amber); margin-bottom: 8px; letter-spacing: 0.04em; }
.sample-list { display: flex; flex-direction: column; gap: 6px; }
.sample-item {
  display: flex; justify-content: space-between; align-items: center; gap: 10px;
  font-size: 12.5px; padding: 6px 10px; border-radius: 8px; background: var(--surface); border: 1px solid var(--border);
}
.sample-mall { font-size: 11px; color: var(--amber); background: var(--amber-soft); padding: 1px 6px; border-radius: 4px; white-space: nowrap; }
.sample-title { color: var(--text-2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
.sample-title:hover { color: var(--text); }
.buzz-box {
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  font-size: 13px; color: var(--text-2); margin-bottom: 12px;
}
.quick-links { display: flex; flex-wrap: wrap; gap: 7px; align-items: center; }
.qlink {
  font-size: 12px; padding: 5px 10px; border-radius: 7px;
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
}
.qlink:hover { border-color: var(--amber); color: var(--amber); }
.manual-box { display: flex; align-items: center; gap: 8px; margin-top: 10px; font-size: 12px; color: var(--text-2); }
.manual-box input {
  width: 86px; background: var(--surface-2); border: 1px solid var(--border-strong);
  color: var(--text); padding: 4px 8px; border-radius: 6px;
}
.btn-reset {
  background: transparent; border: 1px solid var(--border); color: var(--text-3);
  padding: 3px 8px; border-radius: 6px; cursor: pointer; font-size: 11px;
}
"""

_EDITORIAL_CSS = """
:root {
  --paper: #f6f4ee;
  --sheet: #ffffff;
  --ink: #161618;
  --ink-2: #52525b;
  --ink-3: #8a8a93;
  --rule: #dfdbd0;
  --rule-dark: #161618;
  --green: #146c43;
  --green-bg: #dcfce7;
  --rust: #b42318;
  --rust-bg: #fee4e2;
  --accent: #1d4ed8;
}
body {
  background: var(--paper); color: var(--ink);
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Noto Sans SC', sans-serif;
  line-height: 1.45; padding-bottom: 64px;
}
.container { max-width: 1280px; margin: 0 auto; padding: 28px 22px; }

.ed-masthead {
  border-top: 4px solid var(--rule-dark);
  border-bottom: 2px solid var(--rule-dark);
  padding: 18px 0 16px; margin-bottom: 20px;
}
.ed-kicker {
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;
  font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.1em; color: var(--ink-2);
  border-bottom: 1px solid var(--rule); padding-bottom: 8px; margin-bottom: 12px;
}
.ed-title-row { display: flex; justify-content: space-between; align-items: flex-end; gap: 20px; flex-wrap: wrap; }
.ed-title {
  font-family: 'Georgia', 'Times New Roman', 'Songti SC', 'Noto Serif SC', serif;
  font-size: 34px; font-weight: 700; letter-spacing: -0.02em; color: var(--ink);
}
.ed-dek { font-size: 14px; color: var(--ink-2); margin-top: 4px; }
.ed-controls-right { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
.ccy-toggle {
  display: inline-flex; border: 1.5px solid var(--ink); border-radius: 6px; overflow: hidden;
}
.ccy-btn {
  padding: 6px 12px; font-size: 12.5px; font-weight: 600; background: transparent; border: none; cursor: pointer;
}
.ccy-btn.active { background: var(--ink); color: #fff; }
.ed-fx { display: flex; gap: 10px; font-size: 12px; color: var(--ink-2); align-items: center; }
.ed-fx input {
  width: 68px; border: 1px solid var(--rule); background: var(--sheet);
  padding: 3px 6px; text-align: right; font-weight: 600; border-radius: 4px;
}

.ed-stats {
  display: grid; grid-template-columns: repeat(4, 1fr);
  background: var(--sheet); border: 1px solid var(--rule); margin-bottom: 18px;
}
@media (max-width: 780px) { .ed-stats { grid-template-columns: repeat(2, 1fr); } }
.ed-stat { padding: 14px 18px; border-right: 1px solid var(--rule); }
.ed-stat:last-child { border-right: none; }
.ed-stat-k { font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--ink-3); }
.ed-stat-v { font-size: 23px; font-weight: 700; margin-top: 4px; }
.ed-stat-s { font-size: 12px; color: var(--ink-2); margin-top: 2px; }

.ed-filterbar {
  display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap;
  margin-bottom: 14px;
}
.ed-tabs { display: flex; gap: 4px; flex-wrap: wrap; }
.ed-tab {
  padding: 5px 11px; font-size: 12.5px; background: transparent;
  border: 1px solid var(--rule); cursor: pointer; color: var(--ink-2); border-radius: 4px;
}
.ed-tab.active { background: var(--ink); color: #fff; border-color: var(--ink); font-weight: 600; }
.ed-inputs { display: flex; gap: 8px; flex-wrap: wrap; }
.ed-inputs input, .ed-inputs select {
  border: 1px solid var(--rule); background: var(--sheet); padding: 6px 10px; font-size: 12.5px; border-radius: 4px;
}

.ed-sheet {
  background: var(--sheet); border-top: 2px solid var(--ink); border-bottom: 2px solid var(--ink);
  box-shadow: 0 2px 10px rgba(0,0,0,0.03); overflow-x: auto;
}
table.ed-table { width: 100%; border-collapse: collapse; font-size: 13px; min-width: 920px; }
.ed-table th {
  text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em;
  color: var(--ink-2); padding: 11px 12px; border-bottom: 1.5px solid var(--ink); background: #faf9f5;
  white-space: nowrap;
}
.ed-table th.num, .ed-table td.num { text-align: right; }
.ed-table td { padding: 11px 12px; border-bottom: 1px solid var(--rule); vertical-align: middle; }
.ed-row { cursor: pointer; transition: background 0.12s; }
.ed-row:hover { background: #faf8f2; }
.ed-rank { color: var(--ink-3); font-size: 12px; width: 32px; }
.ed-prod-wrap { display: flex; align-items: center; gap: 10px; }
.ed-mini-img { width: 32px; height: 42px; object-fit: contain; border: 1px solid var(--rule); border-radius: 4px; background: #fff; flex-shrink: 0; }
.ed-cn { font-weight: 700; color: var(--ink); font-size: 13.5px; }
.ed-en { font-size: 11.5px; color: var(--ink-2); }
.ed-tag {
  display: inline-block; font-size: 10.5px; padding: 1px 6px; border: 1px solid var(--rule);
  border-radius: 3px; color: var(--ink-2); margin-left: 6px; font-weight: 500;
}
.verdict-tag {
  display: inline-block; padding: 3px 8px; border-radius: 4px; font-weight: 700; font-size: 12px; white-space: nowrap;
}
.v-cn { background: var(--green-bg); color: var(--green); }
.v-ca { background: var(--rust-bg); color: var(--rust); }
.v-tie { background: #f1f5f9; color: #475569; }

/* Range sparkline */
.spark-wrap { width: 128px; display: inline-block; vertical-align: middle; }
.spark-bar { position: relative; height: 6px; background: #eeeae0; border-radius: 3px; margin-bottom: 3px; }
.spark-range { position: absolute; top: 0; bottom: 0; background: #94a3b8; border-radius: 3px; }
.spark-med { position: absolute; top: -3px; width: 4px; height: 12px; background: var(--ink); border-radius: 2px; transform: translateX(-50%); }
.spark-lcbo { position: absolute; top: -4px; width: 2px; height: 14px; background: var(--rust); transform: translateX(-50%); }
.spark-cap { font-size: 10.5px; color: var(--ink-3); display: flex; justify-content: space-between; }

.ed-links a {
  display: inline-block; font-size: 11.5px; color: var(--ink-2); border: 1px solid var(--rule);
  padding: 2px 6px; border-radius: 3px; margin-left: 3px;
}
.ed-links a:hover { border-color: var(--ink); color: var(--ink); }

.ed-detail-row { display: none; background: #faf9f5; }
.ed-detail-row.open { display: table-row; }
.ed-detail-box { padding: 14px 18px; display: flex; justify-content: space-between; gap: 24px; flex-wrap: wrap; }
.ed-samples { flex: 1.3; min-width: 280px; }
.ed-sample-line {
  display: flex; justify-content: space-between; font-size: 12px; padding: 4px 0;
  border-bottom: 1px dashed var(--rule); gap: 10px;
}
.ed-buzz { flex: 1; min-width: 240px; font-size: 12.5px; color: var(--ink-2); }
.ed-manual { margin-top: 10px; display: flex; align-items: center; gap: 8px; font-size: 12px; }
.ed-manual input { width: 82px; padding: 3px 6px; border: 1px solid var(--ink-3); border-radius: 3px; }
"""

_BENTO_CSS = """
:root {
  --bg: #f1f4f9;
  --card: #ffffff;
  --pedestal: #f8f6f2;
  --ink: #0f172a;
  --ink-2: #475569;
  --ink-3: #94a3b8;
  --line: #e2e8f0;
  --mint: #059669;
  --mint-bg: #ecfdf5;
  --rose: #e11d48;
  --rose-bg: #fff1f2;
  --indigo: #2563eb;
}
body {
  background: var(--bg); color: var(--ink);
  font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Noto Sans SC', sans-serif;
  line-height: 1.5; padding-bottom: 72px;
}
.container { max-width: 1280px; margin: 0 auto; padding: 28px 20px; }

.bento-nav {
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 16px;
  margin-bottom: 20px;
}
.bento-brand { display: flex; align-items: center; gap: 12px; }
.bento-logo {
  width: 42px; height: 42px; border-radius: 13px;
  background: linear-gradient(135deg, #1e293b, #0f172a); color: #fbbf24;
  display: flex; align-items: center; justify-content: center; font-size: 20px; font-weight: 800;
  box-shadow: 0 6px 16px rgba(15,23,42,0.14);
}
.bento-h1 { font-size: 22px; font-weight: 800; letter-spacing: -0.02em; }
.bento-sub { font-size: 12.5px; color: var(--ink-2); }
.bento-fx-pill {
  display: flex; gap: 12px; align-items: center; background: var(--card);
  padding: 8px 14px; border-radius: 999px; box-shadow: 0 2px 10px rgba(15,23,42,0.05);
  font-size: 12px; color: var(--ink-2);
}
.bento-fx-pill input {
  width: 66px; border: 1px solid var(--line); border-radius: 8px;
  padding: 3px 6px; text-align: right; font-weight: 700; color: var(--ink);
}

/* Asymmetric Hero Bento */
.hero-bento {
  display: grid; grid-template-columns: 1.1fr 1.1fr 1fr; gap: 16px; margin-bottom: 22px;
}
@media (max-width: 960px) { .hero-bento { grid-template-columns: 1fr; } }
.bento-tile {
  background: var(--card); border-radius: 22px; padding: 20px 22px;
  box-shadow: 0 4px 20px rgba(15,23,42,0.04); border: 1px solid rgba(226,232,240,0.8);
}
.tile-tag { font-size: 11.5px; font-weight: 700; padding: 3px 10px; border-radius: 999px; display: inline-block; margin-bottom: 10px; }
.tag-mint { background: var(--mint-bg); color: var(--mint); }
.tag-rose { background: var(--rose-bg); color: var(--rose); }
.tag-slate { background: #f1f5f9; color: #334155; }
.top-steal-list { display: flex; flex-direction: column; gap: 8px; }
.steal-item { display: flex; justify-content: space-between; align-items: center; font-size: 13px; }
.steal-name { font-weight: 600; color: var(--ink); }
.split-meter { height: 12px; border-radius: 999px; background: var(--rose); overflow: hidden; display: flex; margin: 12px 0 8px; }
.split-cn { background: var(--mint); height: 100%; }

/* Filter Bar */
.bento-controls {
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
  margin-bottom: 20px;
}
.chip-row { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  background: var(--card); border: 1px solid var(--line); color: var(--ink-2);
  padding: 7px 14px; border-radius: 999px; font-size: 12.5px; font-weight: 600; cursor: pointer;
  box-shadow: 0 1px 3px rgba(15,23,42,0.03); transition: 0.15s;
}
.chip.active { background: var(--ink); color: #fff; border-color: var(--ink); }
.bento-search { display: flex; gap: 8px; flex-wrap: wrap; }
.bento-search input, .bento-search select {
  background: var(--card); border: 1px solid var(--line); border-radius: 12px;
  padding: 8px 12px; font-size: 13px; color: var(--ink);
}

/* 3-Column Bottle Showcase Grid */
.bottle-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 18px;
}
.bcard {
  background: var(--card); border-radius: 22px; overflow: hidden;
  box-shadow: 0 6px 24px rgba(15,23,42,0.05); border: 1px solid rgba(226,232,240,0.75);
  display: flex; flex-direction: column; transition: transform 0.18s, box-shadow 0.18s;
}
.bcard:hover { transform: translateY(-3px); box-shadow: 0 14px 32px rgba(15,23,42,0.09); }
.bcard-stage {
  position: relative; height: 176px; background: linear-gradient(180deg, #fbfaf7 0%, #f1ede4 100%);
  display: flex; align-items: center; justify-content: center; padding: 14px;
}
.bcard-stage img { max-height: 148px; max-width: 120px; object-fit: contain; mix-blend-mode: multiply; }
.float-top-left { position: absolute; top: 12px; left: 12px; display: flex; gap: 5px; flex-wrap: wrap; }
.float-pill {
  background: rgba(255,255,255,0.88); backdrop-filter: blur(6px);
  padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; color: var(--ink-2);
  border: 1px solid rgba(15,23,42,0.06);
}
.float-win { position: absolute; top: 12px; right: 12px; padding: 4px 11px; border-radius: 999px; font-size: 12px; font-weight: 800; }
.fwin-cn { background: var(--mint); color: #fff; }
.fwin-ca { background: var(--rose); color: #fff; }
.fwin-tie { background: #64748b; color: #fff; }

.bcard-body { padding: 18px 20px; display: flex; flex-direction: column; flex: 1; }
.bcard-cn { font-size: 16.5px; font-weight: 800; color: var(--ink); line-height: 1.3; }
.bcard-en { font-size: 12px; color: var(--ink-3); margin-top: 2px; margin-bottom: 12px; }

.capsule-duo { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 12px; }
.cap-box {
  border: 1px solid var(--line); border-radius: 14px; padding: 10px 12px; background: #fafbfd;
}
.cap-box.winner-cn { border-color: rgba(5,150,105,0.45); background: #f2fdf8; }
.cap-box.winner-ca { border-color: rgba(225,29,72,0.4); background: #fff5f7; }
.cap-head { font-size: 11px; font-weight: 700; color: var(--ink-2); display: flex; justify-content: space-between; }
.cap-main { font-size: 18px; font-weight: 800; margin-top: 3px; color: var(--ink); }
.cap-sub { font-size: 11px; color: var(--ink-3); margin-top: 2px; }

.bcard-ref {
  font-size: 11.5px; color: var(--ink-2); background: #f8fafc; border-radius: 10px;
  padding: 7px 10px; margin-bottom: 10px; display: flex; justify-content: space-between;
}
.bcard-buzz { font-size: 12px; color: var(--ink-2); margin-bottom: 12px; line-height: 1.45; flex: 1; }
.social-tags { display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 8px; }
.stag { font-size: 10.5px; background: #f1f5f9; color: #475569; padding: 2px 7px; border-radius: 6px; font-weight: 600; }

.bcard-foot {
  border-top: 1px solid var(--line); padding-top: 10px;
  display: flex; justify-content: space-between; align-items: center; gap: 6px; flex-wrap: wrap;
}
.blink-group { display: flex; gap: 5px; flex-wrap: wrap; }
.blink {
  font-size: 11.5px; font-weight: 600; padding: 4px 8px; border-radius: 8px;
  background: #f1f5f9; color: var(--ink-2);
}
.blink:hover { background: var(--ink); color: #fff; }
.bmore-btn {
  background: none; border: none; font-size: 11.5px; font-weight: 700; color: var(--indigo); cursor: pointer;
}
.bcard-drawer {
  display: none; margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--line); font-size: 12px;
}
.bcard.open .bcard-drawer { display: block; }
.bsample { display: flex; justify-content: space-between; gap: 8px; padding: 3px 0; color: var(--ink-2); }
.bmanual { display: flex; align-items: center; gap: 6px; margin-top: 8px; }
.bmanual input { width: 78px; border: 1px solid var(--line); border-radius: 6px; padding: 3px 6px; }
"""

_STYLES_CSS = {
    "amber": _AMBER_CSS,
    "editorial": _EDITORIAL_CSS,
    "bento": _BENTO_CSS,
}

_CLIENT_APP_JS = r"""
(function() {
  const RAW = JSON.parse(document.getElementById('whisky-data').textContent);
  const STYLE = document.documentElement.getAttribute('data-style') || 'amber';
  const STORAGE_KEY = 'cask_watch_manual_cny_v1';

  let manualOverrides = {};
  try {
    manualOverrides = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') || {};
  } catch (_) { manualOverrides = {}; }

  const state = {
    rateCny: RAW.rate_cny_to_cad || 0.19,
    rateGbp: RAW.rate_gbp_to_cad || 1.72,
    category: 'ALL',
    winner: 'ALL',
    query: '',
    sort: 'spread_desc',
    displayCcy: 'CAD', // For editorial dual-currency toggle ('CAD' | 'CNY')
    openSkus: new Set(),
  };

  const BOTTLE_SVG = "data:image/svg+xml;utf8," + encodeURIComponent(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 120" fill="none">' +
    '<rect x="25" y="6" width="14" height="10" rx="2" fill="#c58b3c"/>' +
    '<path d="M27 16h10v16l11 14v62a6 6 0 0 1-6 6H22a6 6 0 0 1-6-6V46l11-14V16z" fill="#d99b43" fill-opacity="0.22" stroke="#c58b3c" stroke-width="2"/>' +
    '<rect x="20" y="58" width="24" height="30" rx="2" fill="#c58b3c" fill-opacity="0.35"/>' +
    '</svg>'
  );

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function saveManual(sku, val) {
    if (val === '' || val == null || isNaN(Number(val)) || Number(val) <= 0) {
      delete manualOverrides[sku];
    } else {
      manualOverrides[sku] = Number(val);
    }
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(manualOverrides)); } catch (_) {}
    render();
  }

  function computeItems() {
    return RAW.items.map(item => {
      const lcboLocal = item.lcbo ? item.lcbo.price_local : null;
      const lcboVol = item.lcbo ? (item.lcbo.volume_ml || 750) : 750;
      const lcboCad750 = lcboLocal != null ? (lcboLocal / lcboVol) * 750 : null;
      const lcboCny700 = lcboCad750 != null && state.rateCny > 0
        ? (lcboCad750 * (700 / 750)) / state.rateCny : null;
      const breakEvenCny700 = lcboCny700;
      const breakEvenGbp700 = lcboCad750 != null && state.rateGbp > 0
        ? (lcboCad750 * (700 / 750)) / state.rateGbp : null;

      const manualCny = manualOverrides[item.sku];
      const hasManual = manualCny != null && manualCny > 0;
      const baseCnCny = hasManual ? manualCny : (item.cn ? item.cn.price_cny : null);
      const cnVol = hasManual ? 700 : (item.cn ? (item.cn.volume_ml || 700) : 700);
      const cnCad750 = baseCnCny != null ? ((baseCnCny * state.rateCny) / cnVol) * 750 : null;
      const cnCny700 = baseCnCny != null ? (baseCnCny / cnVol) * 700 : null;

      // Positive savingsPct => CN is cheaper than LCBO by X%
      // Negative savingsPct => LCBO is cheaper than CN by |X|%
      let savingsPct = null;
      let diffCad750 = null;
      if (lcboCad750 != null && cnCad750 != null && lcboCad750 > 0) {
        diffCad750 = lcboCad750 - cnCad750;
        savingsPct = (diffCad750 / lcboCad750) * 100;
      }

      let winner = 'NONE';
      if (savingsPct != null) {
        if (savingsPct >= 3) winner = 'CN';
        else if (savingsPct <= -3) winner = 'CA';
        else winner = 'TIE';
      }

      return Object.assign({}, item, {
        _lcboCad750: lcboCad750,
        _lcboCny700: lcboCny700,
        _cnCny700: cnCny700,
        _cnCad750: cnCad750,
        _hasManual: hasManual,
        _manualVal: hasManual ? manualCny : '',
        _breakEvenCny: breakEvenCny700,
        _breakEvenGbp: breakEvenGbp700,
        _savingsPct: savingsPct,
        _diffCad750: diffCad750,
        _winner: winner,
      });
    });
  }

  function filterAndSort(enriched) {
    const q = state.query.trim().toLowerCase();
    let list = enriched.filter(it => {
      if (state.category !== 'ALL') {
        if (state.category === 'UNDER_60') {
          const bestCad = Math.min(it._lcboCad750 || 9999, it._cnCad750 || 9999);
          if (bestCad > 65) return false;
        } else if (it.category !== state.category) {
          return false;
        }
      }
      if (state.winner === 'CN' && it._winner !== 'CN') return false;
      if (state.winner === 'CA' && it._winner !== 'CA') return false;
      if (q) {
        const hay = (it.brand + ' ' + it.label_en + ' ' + it.name_cn + ' ' + it.buzz_notes + ' ' + it.category).toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    list.sort((a, b) => {
      switch (state.sort) {
        case 'cn_cheaper':
          return (b._savingsPct ?? -999) - (a._savingsPct ?? -999);
        case 'ca_cheaper':
          return (a._savingsPct ?? 999) - (b._savingsPct ?? 999);
        case 'lcbo_asc':
          return (a._lcboCad750 ?? 9999) - (b._lcboCad750 ?? 9999);
        case 'cn_asc':
          return (a._cnCad750 ?? 9999) - (b._cnCad750 ?? 9999);
        case 'age_desc':
          return (b.age_years ?? 0) - (a.age_years ?? 0);
        case 'spread_desc':
        default:
          return Math.abs(b._savingsPct ?? 0) - Math.abs(a._savingsPct ?? 0);
      }
    });
    return list;
  }

  function summarize(all) {
    const withBoth = all.filter(i => i._savingsPct != null);
    const cnWins = withBoth.filter(i => i._winner === 'CN');
    const caWins = withBoth.filter(i => i._winner === 'CA');
    const inStock = all.filter(i => i.lcbo && i.lcbo.in_stock).length;
    const liveDeals = all.filter(i => i.cn && !i.cn.is_reference).length;
    const topCn = [...withBoth].sort((a, b) => b._savingsPct - a._savingsPct).slice(0, 3);
    const topCa = [...withBoth].sort((a, b) => a._savingsPct - b._savingsPct).slice(0, 3);
    return { total: all.length, inStock, liveDeals, cnWins: cnWins.length, caWins: caWins.length, topCn, topCa };
  }

  function buzzLabel(src) {
    const map = {
      'xiaohongshu': '小红书', 'douyin': '抖音', 'bilibili': 'B站',
      'zhihu': '知乎', 'youtube': 'YouTube', 'reddit-r/Scotch': 'r/Scotch', 'reddit-r/whiskey': 'r/whiskey'
    };
    return map[src] || src;
  }

  function categoriesFrom(all) {
    const set = new Set(all.map(i => i.category));
    return ['ALL', ...Array.from(set)];
  }

  /* ==================== STYLE A: AMBER LOUNGE ==================== */
  function renderAmber(all, visible, stats) {
    const cats = categoriesFrom(all);
    return `
      <div class="container">
        <header class="amber-hero">
          <div class="eyebrow">🥃 WHISKY CONNOISSEUR ARBITRAGE · 琥珀酒窖跨区比价</div>
          <div class="hero-top">
            <div>
              <h1 class="hero-title">安省 LCBO vs 国内实际成交价</h1>
              <p class="hero-sub">统一折算为 <strong>750ml 等价加币</strong> · 国内数据取自京东自营 / 天猫 / 拼多多近期真实好价中位数 · 更新于 ${esc(RAW.generated_at)}</p>
            </div>
            <div class="fx-box">
              <label class="fx-field">1 CNY = <input class="mono" type="number" step="0.001" data-fx="cny" value="${state.rateCny}" /> CAD</label>
              <label class="fx-field">1 GBP = <input class="mono" type="number" step="0.01" data-fx="gbp" value="${state.rateGbp}" /> CAD</label>
            </div>
          </div>
        </header>

        <section class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label">追踪热门酒款 / LCBO有货</div>
            <div class="kpi-val mono">${stats.inStock} <span style="font-size:15px;color:var(--text-2)">/ ${stats.total}</span></div>
            <div class="kpi-note">${stats.liveDeals} 款抓到近期电商爆料中位价</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">🇨🇳 国内买更划算</div>
            <div class="kpi-val mono" style="color:var(--cn-win)">${stats.cnWins} 款</div>
            <div class="kpi-note">${stats.topCn[0] ? '最大价差: ' + esc(stats.topCn[0].name_cn.slice(0,10)) + ' (省' + stats.topCn[0]._savingsPct.toFixed(0) + '%)' : '—'}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">🇨🇦 加拿大 LCBO 更划算</div>
            <div class="kpi-val mono" style="color:var(--ca-win)">${stats.caWins} 款</div>
            <div class="kpi-note">${stats.topCa[0] ? '带回首选: ' + esc(stats.topCa[0].name_cn.slice(0,10)) + ' (省' + Math.abs(stats.topCa[0]._savingsPct).toFixed(0) + '%)' : '—'}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">当前折算基准</div>
            <div class="kpi-val mono" style="color:var(--amber)">¥${(1 / state.rateCny).toFixed(2)}</div>
            <div class="kpi-note">每 $1.00 CAD 约合人民币 (含税到手比)</div>
          </div>
        </section>

        <section class="toolbar">
          <div class="pill-group">
            ${cats.map(c => `<button class="pill ${state.category === c ? 'active' : ''}" data-cat="${esc(c)}">${c === 'ALL' ? '全部品类' : esc(c)}</button>`).join('')}
            <button class="pill ${state.winner === 'CN' ? 'active' : ''}" data-win="${state.winner === 'CN' ? 'ALL' : 'CN'}">仅看国内划算</button>
            <button class="pill ${state.winner === 'CA' ? 'active' : ''}" data-win="${state.winner === 'CA' ? 'ALL' : 'CA'}">仅看加拿大划算</button>
          </div>
          <div class="search-sort">
            <input class="input-dark" type="search" placeholder="搜索品牌 / 中文名 / 口碑关键词..." data-search value="${esc(state.query)}" />
            <select class="select-dark" data-sort>
              <option value="spread_desc" ${state.sort === 'spread_desc' ? 'selected' : ''}>按跨区价差幅度</option>
              <option value="cn_cheaper" ${state.sort === 'cn_cheaper' ? 'selected' : ''}>国内最划算优先</option>
              <option value="ca_cheaper" ${state.sort === 'ca_cheaper' ? 'selected' : ''}>LCBO 最划算优先</option>
              <option value="lcbo_asc" ${state.sort === 'lcbo_asc' ? 'selected' : ''}>LCBO 价格从低到高</option>
              <option value="cn_asc" ${state.sort === 'cn_asc' ? 'selected' : ''}>国内成交从低到高</option>
              <option value="age_desc" ${state.sort === 'age_desc' ? 'selected' : ''}>年份从高到低</option>
            </select>
          </div>
        </section>

        <section class="lounge-list">
          ${visible.map(it => renderAmberCard(it)).join('')}
        </section>
      </div>
    `;
  }

  function renderAmberCard(it) {
    const isOpen = state.openSkus.has(it.sku);
    const imgSrc = it.thumbnail_url || BOTTLE_SVG;
    const pct = it._savingsPct;
    const barWidth = pct != null ? Math.min(48, Math.max(3, Math.abs(pct) * 0.75)) : 0;

    let winBadge = '<span class="win-pill win-tie">基本持平</span>';
    if (it._winner === 'CN') winBadge = `<span class="win-pill win-cn">🇨🇳 国内省 ${pct.toFixed(0)}% (-$${it._diffCad750.toFixed(0)})</span>`;
    else if (it._winner === 'CA') winBadge = `<span class="win-pill win-ca">🇨🇦 LCBO 省 ${Math.abs(pct).toFixed(0)}% (-$${Math.abs(it._diffCad750).toFixed(0)})</span>`;

    const cnNote = it._hasManual ? '✍️ 手填实测价 (700ml)' : (it.cn ? it.cn.note : '暂无成交记录');
    const cnRange = (!it._hasManual && it.cn && it.cn.low_cny && it.cn.high_cny)
      ? `好价区间 ¥${it.cn.low_cny.toFixed(0)} ~ ¥${it.cn.high_cny.toFixed(0)}` : '';

    return `
      <article class="lounge-card ${isOpen ? 'open' : ''}">
        <div class="lounge-main">
          <div class="bottle-thumb">
            <img src="${esc(imgSrc)}" alt="${esc(it.name_cn)}" loading="lazy" onerror="this.onerror=null;this.src='${BOTTLE_SVG}'" />
          </div>

          <div>
            <div class="title-cn">
              <span>${esc(it.name_cn)}</span>
              ${it.lcbo && !it.lcbo.in_stock ? '<span class="badge badge-oos">LCBO 缺货</span>' : ''}
            </div>
            <div class="title-en">${esc(it.label_en)} · SKU #${esc(it.sku)}</div>
            <div class="meta-badges">
              <span class="badge badge-amber">${esc(it.category)}</span>
              <span class="badge mono">${it.age_years ? it.age_years + ' YR' : 'NAS'}</span>
              ${it.abv ? `<span class="badge mono">${it.abv}% ABV</span>` : ''}
              ${it.buzz_sources.slice(0, 3).map(s => `<span class="badge">${esc(buzzLabel(s))}</span>`).join('')}
            </div>
          </div>

          <div>
            <div class="price-col-label">🇨🇦 LCBO 实时含税</div>
            <div class="price-big mono">${it.lcbo ? '$' + it.lcbo.price_local.toFixed(2) : '—'}</div>
            <div class="price-sub mono">${it._lcboCad750 != null ? '$' + it._lcboCad750.toFixed(2) + ' / 750ml' : ''}</div>
            <div class="price-range">${it.lcbo ? it.lcbo.volume_ml + 'ml 标准装' : ''}</div>
          </div>

          <div>
            <div class="price-col-label">🇨🇳 国内实际成交</div>
            <div class="price-big mono" style="color:${it._winner === 'CN' ? 'var(--cn-win)' : 'var(--text)'}">
              ${it._cnCny700 != null ? '¥' + it._cnCny700.toFixed(0) : '—'}
              ${it._cnCad750 != null ? `<span style="font-size:13px;font-weight:500;color:var(--text-2)"> (≈$${it._cnCad750.toFixed(0)})</span>` : ''}
            </div>
            <div class="price-sub">${esc(cnNote)}</div>
            <div class="price-range mono">${esc(cnRange)}</div>
          </div>

          <div class="butterfly-wrap">
            <div class="verdict-row">${winBadge}</div>
            <div class="bfly-track" title="左偏=加拿大更划算，右偏=国内更划算">
              <div class="bfly-mid"></div>
              ${pct != null && pct > 0 ? `<div class="bfly-fill-cn" style="width:${barWidth}%"></div>` : ''}
              ${pct != null && pct < 0 ? `<div class="bfly-fill-ca" style="width:${barWidth}%"></div>` : ''}
            </div>
            <div class="breakeven-line mono">
              ${it._breakEvenCny ? `700ml打平线: ≤ ¥${it._breakEvenCny.toFixed(0)} · 英淘 ≤ £${it._breakEvenGbp.toFixed(1)}` : ''}
            </div>
            <button class="drawer-btn" data-toggle="${esc(it.sku)}">
              ${isOpen ? '▲ 收起成交明细与口碑' : `▼ 查看 ${it.cn && it.cn.samples.length ? it.cn.samples.length + ' 条近期好价 & ' : ''}社区点评 / 手填比价`}
            </button>
          </div>
        </div>

        <div class="lounge-drawer">
          <div class="drawer-grid">
            <div>
              <div class="drawer-h">近期国内真实爆料样本（已自动过滤小酒版与多瓶套装折算）</div>
              ${it.cn && it.cn.samples.length ? `
                <div class="sample-list">
                  ${it.cn.samples.map(s => `
                    <a class="sample-item" href="${esc(s.url || it.links.cn_market)}" target="_blank" rel="noopener">
                      <span class="sample-mall">${esc(s.mall)}</span>
                      <span class="sample-title">${esc(s.title)}</span>
                      <span class="mono" style="color:#fff;font-weight:600">¥${s.price_700.toFixed(0)}<span style="color:var(--text-3);font-size:11px">/700ml</span></span>
                      <span style="color:var(--text-3);font-size:11px;white-space:nowrap">${esc(s.published_at)}</span>
                    </a>
                  `).join('')}
                </div>
              ` : `<div class="buzz-box">当前酒款在促销聚合站近期爆料较少，当前展示为跨境/第三方酒行常规成交参考价。你可以点击右侧直达京东/值得买核验最新券后价。</div>`}
            </div>
            <div>
              <div class="drawer-h">社区口碑与快捷查价</div>
              ${it.buzz_notes ? `<div class="buzz-box">💬 ${esc(it.buzz_notes)}</div>` : ''}
              <div class="quick-links">
                ${it.links.lcbo ? `<a class="qlink" href="${esc(it.links.lcbo)}" target="_blank" rel="noopener">🇨🇦 LCBO</a>` : ''}
                ${it.links.jd ? `<a class="qlink" href="${esc(it.links.jd)}" target="_blank" rel="noopener">京东搜价</a>` : ''}
                ${it.links.taobao ? `<a class="qlink" href="${esc(it.links.taobao)}" target="_blank" rel="noopener">淘宝/天猫</a>` : ''}
                ${it.links.smzdm ? `<a class="qlink" href="${esc(it.links.smzdm)}" target="_blank" rel="noopener">什么值得买</a>` : ''}
                ${it.links.twe ? `<a class="qlink" href="${esc(it.links.twe)}" target="_blank" rel="noopener">🇬🇧 TWE</a>` : ''}
                ${it.links.mom ? `<a class="qlink" href="${esc(it.links.mom)}" target="_blank" rel="noopener">🇬🇧 MoM</a>` : ''}
              </div>
              <div class="manual-box">
                <span>手填实测好价 (¥/700ml):</span>
                <input class="mono" type="number" placeholder="如 238" data-manual="${esc(it.sku)}" value="${esc(it._manualVal)}" />
                ${it._hasManual ? `<button class="btn-reset" data-reset="${esc(it.sku)}">恢复抓取价</button>` : ''}
              </div>
            </div>
          </div>
        </div>
      </article>
    `;
  }

  /* ==================== STYLE B: EDITORIAL MATRIX ==================== */
  function renderEditorial(all, visible, stats) {
    const cats = categoriesFrom(all);
    const inCad = state.displayCcy === 'CAD';
    return `
      <div class="container">
        <header class="ed-masthead">
          <div class="ed-kicker">
            <span>ONTARIO × CHINA SPIRITS ARBITRAGE DESK · 威士忌跨区买手内参</span>
            <span class="mono">GENERATED ${esc(RAW.generated_at)} · NORMALIZED TO ${inCad ? '750ML CAD (TAX-IN)' : '700ML CNY EQUIVALENT'}</span>
          </div>
          <div class="ed-title-row">
            <div>
              <h1 class="ed-title">The Whisky Arbitrage Matrix</h1>
              <p class="ed-dek">对比安省 LCBO 零售价与国内电商真实成交中位价（剔除虚高官方标价）。点击任意行展开近期成交证据链或手填实付价。</p>
            </div>
            <div class="ed-controls-right">
              <div class="ccy-toggle">
                <button class="ccy-btn ${inCad ? 'active' : ''}" data-ccy="CAD">CAD $ 加币视角</button>
                <button class="ccy-btn ${!inCad ? 'active' : ''}" data-ccy="CNY">CNY ¥ 人民币视角</button>
              </div>
              <div class="ed-fx mono">
                <span>1 CNY = <input type="number" step="0.001" data-fx="cny" value="${state.rateCny}" /> CAD</span>
              </div>
            </div>
          </div>
        </header>

        <section class="ed-stats">
          <div class="ed-stat">
            <div class="ed-stat-k">样本覆盖率 (Coverage)</div>
            <div class="ed-stat-v mono">${stats.total} SKUs</div>
            <div class="ed-stat-s">LCBO 有货 ${stats.inStock} · 实时爆料 ${stats.liveDeals}</div>
          </div>
          <div class="ed-stat">
            <div class="ed-stat-k">国内渠道胜出 (Buy in China)</div>
            <div class="ed-stat-v mono" style="color:var(--green)">${stats.cnWins} 款</div>
            <div class="ed-stat-s">${stats.topCn[0] ? '首选: ' + esc(stats.topCn[0].name_cn.slice(0,11)) + ' (-' + stats.topCn[0]._savingsPct.toFixed(0) + '%)' : '—'}</div>
          </div>
          <div class="ed-stat">
            <div class="ed-stat-k">安省带回胜出 (Suitcase Carry)</div>
            <div class="ed-stat-v mono" style="color:var(--rust)">${stats.caWins} 款</div>
            <div class="ed-stat-s">${stats.topCa[0] ? '首选: ' + esc(stats.topCa[0].name_cn.slice(0,11)) + ' (-' + Math.abs(stats.topCa[0]._savingsPct).toFixed(0) + '%)' : '—'}</div>
          </div>
          <div class="ed-stat">
            <div class="ed-stat-k">隐含汇率锚点 (FX Anchor)</div>
            <div class="ed-stat-v mono">1 CAD = ¥${(1 / state.rateCny).toFixed(2)}</div>
            <div class="ed-stat-s">加拿大央行基准 · 支持右上角微调</div>
          </div>
        </section>

        <section class="ed-filterbar">
          <div class="ed-tabs">
            ${cats.map(c => `<button class="ed-tab ${state.category === c ? 'active' : ''}" data-cat="${esc(c)}">${c === 'ALL' ? '全部 (' + all.length + ')' : esc(c)}</button>`).join('')}
            <button class="ed-tab ${state.winner === 'CA' ? 'active' : ''}" data-win="${state.winner === 'CA' ? 'ALL' : 'CA'}">🇨🇦 适合带回国</button>
            <button class="ed-tab ${state.winner === 'CN' ? 'active' : ''}" data-win="${state.winner === 'CN' ? 'ALL' : 'CN'}">🇨🇳 适合国内买</button>
          </div>
          <div class="ed-inputs">
            <input type="search" placeholder="检索酒款 / 品牌..." data-search value="${esc(state.query)}" />
            <select data-sort>
              <option value="spread_desc" ${state.sort === 'spread_desc' ? 'selected' : ''}>排序: 套利价差最大</option>
              <option value="ca_cheaper" ${state.sort === 'ca_cheaper' ? 'selected' : ''}>排序: 行李箱带回榜 (LCBO最香)</option>
              <option value="cn_cheaper" ${state.sort === 'cn_cheaper' ? 'selected' : ''}>排序: 国内好价榜 (国内最香)</option>
              <option value="lcbo_asc" ${state.sort === 'lcbo_asc' ? 'selected' : ''}>排序: LCBO 价格 ↑</option>
              <option value="cn_asc" ${state.sort === 'cn_asc' ? 'selected' : ''}>排序: 国内成交价 ↑</option>
            </select>
          </div>
        </section>

        <div class="ed-sheet">
          <table class="ed-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Whisky 酒款规格</th>
                <th class="num">LCBO 标价</th>
                <th class="num">国内成交中位 (700ml)</th>
                <th class="num">${inCad ? '折算等价 (CAD/750ml)' : '折算等价 (CNY/700ml)'}</th>
                <th>国内区间 vs LCBO红线</th>
                <th class="num">套利结论</th>
                <th class="num">核验直达</th>
              </tr>
            </thead>
            <tbody>
              ${visible.map((it, idx) => renderEditorialRow(it, idx + 1, inCad)).join('')}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  function renderEditorialRow(it, idx, inCad) {
    const isOpen = state.openSkus.has(it.sku);
    const pct = it._savingsPct;
    let vTag = '<span class="verdict-tag v-tie">持平</span>';
    if (it._winner === 'CN') vTag = `<span class="verdict-tag v-cn">🇨🇳 国内 -${pct.toFixed(0)}%</span>`;
    else if (it._winner === 'CA') vTag = `<span class="verdict-tag v-ca">🇨🇦 安省 -${Math.abs(pct).toFixed(0)}%</span>`;

    const eqCol = inCad
      ? (it._lcboCad750 != null && it._cnCad750 != null ? `CA $${it._lcboCad750.toFixed(0)} vs CN $${it._cnCad750.toFixed(0)}` : '—')
      : (it._lcboCny700 != null && it._cnCny700 != null ? `CA ¥${it._lcboCny700.toFixed(0)} vs CN ¥${it._cnCny700.toFixed(0)}` : '—');

    // Spark bar calculation (in CNY 700ml space)
    const low = it.cn ? it.cn.low_cny : it._cnCny700;
    const high = it.cn ? it.cn.high_cny : it._cnCny700;
    const med = it._cnCny700;
    const lcboRef = it._breakEvenCny;
    let sparkHtml = '—';
    if (med && lcboRef) {
      const minV = Math.min(low || med, lcboRef) * 0.85;
      const maxV = Math.max(high || med, lcboRef) * 1.1;
      const span = Math.max(1, maxV - minV);
      const pos = v => Math.min(98, Math.max(2, ((v - minV) / span) * 100));
      const lPct = pos(low || med);
      const hPct = pos(high || med);
      sparkHtml = `
        <div class="spark-wrap" title="黑标=国内中位价 ¥${med.toFixed(0)} | 红线=LCBO打平线 ¥${lcboRef.toFixed(0)}">
          <div class="spark-bar">
            <div class="spark-range" style="left:${lPct}%;width:${Math.max(3, hPct - lPct)}%"></div>
            <div class="spark-med" style="left:${pos(med)}%"></div>
            <div class="spark-lcbo" style="left:${pos(lcboRef)}%"></div>
          </div>
          <div class="spark-cap mono"><span>¥${(low || med).toFixed(0)}</span><span>红线¥${lcboRef.toFixed(0)}</span></div>
        </div>
      `;
    }

    return `
      <tr class="ed-row" data-toggle="${esc(it.sku)}">
        <td class="ed-rank mono">${idx}</td>
        <td>
          <div class="ed-prod-wrap">
            <img class="ed-mini-img" src="${esc(it.thumbnail_url || BOTTLE_SVG)}" alt="" loading="lazy" onerror="this.onerror=null;this.src='${BOTTLE_SVG}'" />
            <div>
              <div class="ed-cn">${esc(it.name_cn)}<span class="ed-tag">${esc(it.category)}</span></div>
              <div class="ed-en">${esc(it.label_en)} · ${it.age_years ? it.age_years + 'yo' : 'NAS'} · ${it.abv || '—'}%</div>
            </div>
          </div>
        </td>
        <td class="num mono">
          <strong>${it.lcbo ? '$' + it.lcbo.price_local.toFixed(2) : '—'}</strong>
          <div style="font-size:11px;color:var(--ink-3)">${it.lcbo ? (it.lcbo.in_stock ? it.lcbo.volume_ml + 'ml 有货' : '缺货') : ''}</div>
        </td>
        <td class="num mono">
          <strong>${it._cnCny700 != null ? '¥' + it._cnCny700.toFixed(0) : '—'}</strong>
          <div style="font-size:11px;color:var(--ink-3)">${it._hasManual ? '✍️ 手填覆盖' : (it.cn && !it.cn.is_reference ? it.cn.sample_count + '条好价中位' : '参考成交')}</div>
        </td>
        <td class="num mono" style="font-size:12px;color:var(--ink-2)">${eqCol}</td>
        <td>${sparkHtml}</td>
        <td class="num">${vTag}</td>
        <td class="num ed-links" onclick="event.stopPropagation()">
          <a href="${esc(it.links.jd)}" target="_blank" rel="noopener">京</a>
          <a href="${esc(it.links.taobao)}" target="_blank" rel="noopener">淘</a>
          <a href="${esc(it.links.smzdm)}" target="_blank" rel="noopener">值</a>
          <a href="${esc(it.links.lcbo)}" target="_blank" rel="noopener">CA</a>
        </td>
      </tr>
      <tr class="ed-detail-row ${isOpen ? 'open' : ''}">
        <td colspan="8">
          <div class="ed-detail-box">
            <div class="ed-samples">
              <strong style="font-size:12px">近期国内真实成交爆料样本 (点击跳转原帖):</strong>
              ${it.cn && it.cn.samples.length ? it.cn.samples.map(s => `
                <a class="ed-sample-line" href="${esc(s.url || it.links.cn_market)}" target="_blank" rel="noopener">
                  <span>[${esc(s.mall)}] ${esc(s.title)}</span>
                  <span class="mono"><strong>¥${s.price_700.toFixed(0)}</strong>/700ml · ${esc(s.published_at)}</span>
                </a>
              `).join('') : '<div style="font-size:12px;color:var(--ink-3);margin-top:4px">近期无集中促销爆料，采用跨境常规成交参考价。</div>'}
            </div>
            <div class="ed-buzz">
              <div><strong>社区风评:</strong> ${esc(it.buzz_notes || '—')}</div>
              <div style="margin-top:6px;font-size:11.5px">英淘700ml打平线: <strong class="mono">≤ £${it._breakEvenGbp ? it._breakEvenGbp.toFixed(1) : '—'}</strong> ·
                <a href="${esc(it.links.twe)}" target="_blank" rel="noopener" style="text-decoration:underline">TWE</a> /
                <a href="${esc(it.links.mom)}" target="_blank" rel="noopener" style="text-decoration:underline">MoM</a>
              </div>
              <div class="ed-manual">
                <span>手填实付价 (¥/700ml):</span>
                <input class="mono" type="number" placeholder="¥" data-manual="${esc(it.sku)}" value="${esc(it._manualVal)}" />
                ${it._hasManual ? `<button class="ed-tab" data-reset="${esc(it.sku)}">重置</button>` : ''}
              </div>
            </div>
          </div>
        </td>
      </tr>
    `;
  }

  /* ==================== STYLE C: BENTO GALLERY ==================== */
  function renderBento(all, visible, stats) {
    const cats = categoriesFrom(all);
    const cnShare = stats.cnWins + stats.caWins > 0
      ? Math.round((stats.cnWins / (stats.cnWins + stats.caWins)) * 100) : 50;

    return `
      <div class="container">
        <nav class="bento-nav">
          <div class="bento-brand">
            <div class="bento-logo">C</div>
            <div>
              <h1 class="bento-h1">CaskWatch 买酒比价画廊</h1>
              <div class="bento-sub">LCBO 含税实价 vs 国内京东/天猫真实好价中位数 · ${esc(RAW.generated_at)}</div>
            </div>
          </div>
          <div class="bento-fx-pill">
            <span>汇率微调: 1 CNY = <input class="mono" type="number" step="0.001" data-fx="cny" value="${state.rateCny}" /> CAD</span>
            <span>1 GBP = <input class="mono" type="number" step="0.01" data-fx="gbp" value="${state.rateGbp}" /> CAD</span>
          </div>
        </nav>

        <section class="hero-bento">
          <div class="bento-tile">
            <span class="tile-tag tag-mint">🇨🇳 国内直接买最香 TOP 3</span>
            <div class="top-steal-list">
              ${stats.topCn.map(x => `
                <div class="steal-item">
                  <span class="steal-name">${esc(x.name_cn.slice(0, 14))}</span>
                  <span class="mono" style="color:var(--mint);font-weight:800">¥${x._cnCny700.toFixed(0)} vs $${x._lcboCad750.toFixed(0)} (省${x._savingsPct.toFixed(0)}%)</span>
                </div>
              `).join('')}
            </div>
          </div>

          <div class="bento-tile">
            <span class="tile-tag tag-rose">🇨🇦 加拿大带回国最香 TOP 3</span>
            <div class="top-steal-list">
              ${stats.topCa.map(x => `
                <div class="steal-item">
                  <span class="steal-name">${esc(x.name_cn.slice(0, 14))}</span>
                  <span class="mono" style="color:var(--rose);font-weight:800">$${x._lcboCad750.toFixed(0)} vs ¥${x._cnCny700.toFixed(0)} (省${Math.abs(x._savingsPct).toFixed(0)}%)</span>
                </div>
              `).join('')}
            </div>
          </div>

          <div class="bento-tile">
            <span class="tile-tag tag-slate">📊 ${stats.total} 款热门威士忌跨区胜负比</span>
            <div class="split-meter">
              <div class="split-cn" style="width:${cnShare}%"></div>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:12.5px;font-weight:700">
              <span style="color:var(--mint)">国内更便宜 ${stats.cnWins} 款</span>
              <span style="color:var(--rose)">LCBO 更便宜 ${stats.caWins} 款</span>
            </div>
            <div style="font-size:11.5px;color:var(--ink-3);margin-top:6px">已统一折算 700ml / 750ml 容量差与实时汇率</div>
          </div>
        </section>

        <section class="bento-controls">
          <div class="chip-row">
            ${cats.map(c => `<button class="chip ${state.category === c ? 'active' : ''}" data-cat="${esc(c)}">${c === 'ALL' ? '全部酒款' : esc(c)}</button>`).join('')}
            <button class="chip ${state.category === 'UNDER_60' ? 'active' : ''}" data-cat="${state.category === 'UNDER_60' ? 'ALL' : 'UNDER_60'}">🔥 口粮好价 (≤$65)</button>
            <button class="chip ${state.winner === 'CN' ? 'active' : ''}" data-win="${state.winner === 'CN' ? 'ALL' : 'CN'}">🇨🇳 国内赢</button>
            <button class="chip ${state.winner === 'CA' ? 'active' : ''}" data-win="${state.winner === 'CA' ? 'ALL' : 'CA'}">🇨🇦 加拿大赢</button>
          </div>
          <div class="bento-search">
            <input type="search" placeholder="搜酒名 / 风味 / 小红书热词..." data-search value="${esc(state.query)}" />
            <select data-sort>
              <option value="spread_desc" ${state.sort === 'spread_desc' ? 'selected' : ''}>按价差幅度排序</option>
              <option value="cn_cheaper" ${state.sort === 'cn_cheaper' ? 'selected' : ''}>国内最便宜优先</option>
              <option value="ca_cheaper" ${state.sort === 'ca_cheaper' ? 'selected' : ''}>加拿大最便宜优先</option>
              <option value="lcbo_asc" ${state.sort === 'lcbo_asc' ? 'selected' : ''}>价格从低到高</option>
            </select>
          </div>
        </section>

        <section class="bottle-grid">
          ${visible.map(it => renderBentoCard(it)).join('')}
        </section>
      </div>
    `;
  }

  function renderBentoCard(it) {
    const isOpen = state.openSkus.has(it.sku);
    const pct = it._savingsPct;
    let fwin = '<div class="float-win fwin-tie">持平</div>';
    if (it._winner === 'CN') fwin = `<div class="float-win fwin-cn">国内省 ${pct.toFixed(0)}%</div>`;
    else if (it._winner === 'CA') fwin = `<div class="float-win fwin-ca">LCBO 省 ${Math.abs(pct).toFixed(0)}%</div>`;

    return `
      <article class="bcard ${isOpen ? 'open' : ''}">
        <div class="bcard-stage">
          <div class="float-top-left">
            <span class="float-pill">${esc(it.category)}</span>
            <span class="float-pill mono">${it.age_years ? it.age_years + '年' : 'NAS'}${it.abv ? ' · ' + it.abv + '%' : ''}</span>
          </div>
          ${fwin}
          <img src="${esc(it.thumbnail_url || BOTTLE_SVG)}" alt="${esc(it.name_cn)}" loading="lazy" onerror="this.onerror=null;this.src='${BOTTLE_SVG}'" />
        </div>

        <div class="bcard-body">
          <div class="bcard-cn">${esc(it.name_cn)}</div>
          <div class="bcard-en">${esc(it.label_en)}</div>

          <div class="capsule-duo">
            <div class="cap-box ${it._winner === 'CA' ? 'winner-ca' : ''}">
              <div class="cap-head"><span>🇨🇦 LCBO</span><span>${it.lcbo && !it.lcbo.in_stock ? '缺货' : (it.lcbo ? it.lcbo.volume_ml + 'ml' : '')}</span></div>
              <div class="cap-main mono">${it.lcbo ? '$' + it.lcbo.price_local.toFixed(2) : '—'}</div>
              <div class="cap-sub mono">${it._lcboCad750 ? '$' + it._lcboCad750.toFixed(2) + ' / 750ml' : ''}</div>
            </div>
            <div class="cap-box ${it._winner === 'CN' ? 'winner-cn' : ''}">
              <div class="cap-head"><span>🇨🇳 国内成交</span><span>700ml</span></div>
              <div class="cap-main mono">${it._cnCny700 != null ? '¥' + it._cnCny700.toFixed(0) : '—'}</div>
              <div class="cap-sub mono">${it._cnCad750 != null ? '≈ $' + it._cnCad750.toFixed(2) + ' / 750ml' : ''}</div>
            </div>
          </div>

          <div class="bcard-ref mono">
            <span>打平线: 国内 ≤ ¥${it._breakEvenCny ? it._breakEvenCny.toFixed(0) : '—'}</span>
            <span>${it.cn && it.cn.low_cny ? '区间 ¥' + it.cn.low_cny.toFixed(0) + '~' + it.cn.high_cny.toFixed(0) : ''}</span>
          </div>

          <div class="social-tags">
            ${it.buzz_sources.map(s => `<span class="stag">${esc(buzzLabel(s))}</span>`).join('')}
          </div>
          <div class="bcard-buzz">${esc(it.buzz_notes)}</div>

          <div class="bcard-foot">
            <div class="blink-group">
              <a class="blink" href="${esc(it.links.jd)}" target="_blank" rel="noopener">京东</a>
              <a class="blink" href="${esc(it.links.taobao)}" target="_blank" rel="noopener">淘宝</a>
              <a class="blink" href="${esc(it.links.smzdm)}" target="_blank" rel="noopener">值得买</a>
              <a class="blink" href="${esc(it.links.lcbo)}" target="_blank" rel="noopener">LCBO</a>
            </div>
            <button class="bmore-btn" data-toggle="${esc(it.sku)}">
              ${isOpen ? '收起 ▲' : `好价明细 (${it.cn ? it.cn.samples.length : 0}) ▼`}
            </button>
          </div>

          <div class="bcard-drawer">
            ${it.cn && it.cn.samples.length ? it.cn.samples.slice(0, 4).map(s => `
              <a class="bsample" href="${esc(s.url || it.links.cn_market)}" target="_blank" rel="noopener">
                <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">[${esc(s.mall)}] ${esc(s.title)}</span>
                <span class="mono" style="font-weight:700;white-space:nowrap">¥${s.price_700.toFixed(0)}</span>
              </a>
            `).join('') : '<div style="color:var(--ink-3)">暂无近期爆料帖，当前使用跨境常规成交价。</div>'}
            <div class="bmanual">
              <span>手填好价(¥):</span>
              <input class="mono" type="number" placeholder="700ml价" data-manual="${esc(it.sku)}" value="${esc(it._manualVal)}" />
              ${it._hasManual ? `<button class="blink" data-reset="${esc(it.sku)}">重置</button>` : ''}
            </div>
          </div>
        </div>
      </article>
    `;
  }

  function render() {
    const activeEl = document.activeElement;
    const focusAttr = activeEl ? (activeEl.getAttribute('data-search') != null ? 'search' : activeEl.getAttribute('data-fx')) : null;
    const cursorPos = (activeEl && typeof activeEl.selectionStart === 'number') ? activeEl.selectionStart : null;

    const all = computeItems();
    const visible = filterAndSort(all);
    const stats = summarize(all);

    const root = document.getElementById('app');
    if (STYLE === 'editorial') root.innerHTML = renderEditorial(all, visible, stats);
    else if (STYLE === 'bento') root.innerHTML = renderBento(all, visible, stats);
    else root.innerHTML = renderAmber(all, visible, stats);

    if (focusAttr === 'search') {
      const el = root.querySelector('[data-search]');
      if (el) { el.focus(); if (cursorPos != null) el.setSelectionRange(cursorPos, cursorPos); }
    } else if (focusAttr) {
      const el = root.querySelector(`[data-fx="${focusAttr}"]`);
      if (el) el.focus();
    }
  }

  // Delegated event handling
  document.addEventListener('click', e => {
    const catBtn = e.target.closest('[data-cat]');
    if (catBtn) { state.category = catBtn.getAttribute('data-cat'); render(); return; }

    const winBtn = e.target.closest('[data-win]');
    if (winBtn) { state.winner = winBtn.getAttribute('data-win'); render(); return; }

    const ccyBtn = e.target.closest('[data-ccy]');
    if (ccyBtn) { state.displayCcy = ccyBtn.getAttribute('data-ccy'); render(); return; }

    const resetBtn = e.target.closest('[data-reset]');
    if (resetBtn) { e.stopPropagation(); saveManual(resetBtn.getAttribute('data-reset'), ''); return; }

    const toggleEl = e.target.closest('[data-toggle]');
    if (toggleEl && !e.target.closest('a, input, button:not([data-toggle])')) {
      const sku = toggleEl.getAttribute('data-toggle');
      if (state.openSkus.has(sku)) state.openSkus.delete(sku);
      else state.openSkus.add(sku);
      render();
    }
  });

  document.addEventListener('input', e => {
    if (e.target.matches('[data-search]')) {
      state.query = e.target.value;
      render();
    }
  });

  document.addEventListener('change', e => {
    if (e.target.matches('[data-sort]')) {
      state.sort = e.target.value;
      render();
    } else if (e.target.matches('[data-fx]')) {
      const which = e.target.getAttribute('data-fx');
      const v = parseFloat(e.target.value);
      if (v > 0) {
        if (which === 'cny') state.rateCny = v;
        if (which === 'gbp') state.rateGbp = v;
        render();
      }
    } else if (e.target.matches('[data-manual]')) {
      saveManual(e.target.getAttribute('data-manual'), e.target.value);
    }
  });

  render();
})();
"""
