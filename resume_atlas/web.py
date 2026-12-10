"""Render a standalone report. No server, external resources, or templating runtime."""

import base64
import hashlib
import json
from importlib.resources import files


def _digest(value):
    return base64.b64encode(hashlib.sha256(value.encode("utf-8")).digest()).decode("ascii")


def render_report(report: dict, share: dict | None = None) -> str:
    """Embed a report and, optionally, a precomputed redacted projection from the engine.

    The local HTML contains local identifiers. Only the redacted projection is
    downloadable from its share dialog. Never render imported strings as markup.
    """
    if share is not None and share.get("sharing") != "redacted":
        raise ValueError("Share data must be the engine's redacted projection")
    root = files("resume_atlas").joinpath("assets")
    def read(name):
        return root.joinpath(name).read_text(encoding="utf-8")

    css, js = read("workbench.css"), read("workbench.js")
    payload = json.dumps([report, share], ensure_ascii=True, separators=(",", ":"),
                         allow_nan=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return (read("workbench.html").replace("{{STYLE_HASH}}", _digest(css))
            .replace("{{SCRIPT_HASH}}", _digest(js)).replace("{{CSS}}", css)
            .replace("{{JS}}", js).replace("{{DATA}}", payload))
