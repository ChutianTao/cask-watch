"""Self-contained interactive HTML/CSS/JS template loader for the CaskWatch report."""

from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=1)
def _load_assets() -> tuple[str, str, str]:
    assets = resources.files("cask_watch.output.assets")
    html_tpl = assets.joinpath("report.html").read_text(encoding="utf-8")
    css = assets.joinpath("report.css").read_text(encoding="utf-8")
    js = assets.joinpath("report.js").read_text(encoding="utf-8")
    return html_tpl, css, js


def render_html_document(payload_json: str) -> str:
    """Inline static CSS/JS assets and JSON payload into a single standalone HTML file."""
    html_tpl, css, js = _load_assets()
    return (
        html_tpl.replace("/*__CSS__*/", css)
        .replace("__PAYLOAD_JSON__", payload_json)
        .replace("/*__JS__*/", js)
    )
