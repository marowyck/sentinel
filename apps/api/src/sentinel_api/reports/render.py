from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_HERE = Path(__file__).parent
_FONT = _HERE / "MartianMono.ttf"
_PDF_LIMIT = 400
_environment = Environment(
    loader=FileSystemLoader(_HERE), autoescape=True, undefined=StrictUndefined,
    trim_blocks=True, lstrip_blocks=True,
)  # fmt: skip


def to_json(data: dict[str, Any]) -> bytes:
    return json.dumps(data, indent=2, default=str).encode()


def to_html(data: dict[str, Any]) -> bytes:
    return _html(data, len(data["findings"]), "").encode()


def to_pdf(data: dict[str, Any]) -> bytes:
    from weasyprint import HTML  # loads native libraries, so only when needed

    markup = _html(data, _PDF_LIMIT, _FONT.as_uri())
    return HTML(string=markup, url_fetcher=_only_our_font).write_pdf()


def _html(data: dict[str, Any], limit: int, font: str) -> str:
    template = _environment.get_template("report.html.j2")
    return template.render(**data, shown=data["findings"][:limit], font=font)


def _only_our_font(url: str, *_: Any, **__: Any) -> dict[str, Any]:
    """Reports contain text from untrusted code, so nothing else may be loaded."""
    if url != _FONT.as_uri():
        raise ValueError("external resources are not allowed in reports")
    return {"string": _FONT.read_bytes(), "mime_type": "font/ttf"}


def to_markdown(data: dict[str, Any]) -> bytes:
    score, analysis, summary = data["score"], data["analysis"], data["summary"]
    grade = f"{score['value']} / 100 ({score['grade']})" if score["grade"] else "not available"
    lines = [
        f"# Sentinel report: {_text(data['repository']['name'])}",
        "",
        f"- Health score: **{grade}**",
        f"- Analysed: {analysis['date']}",
        f"- Commit: {analysis['commit'] or 'not available'}",
        f"- Branch: {_text(analysis['branch'] or 'not available')}",
        f"- Engine: {analysis['engine_version']}",
        "",
        "## Score",
        "",
        "| Component | Weight | Score | Basis |",
        "| --- | ---: | ---: | --- |",
        *(
            f"| {c['name']} | {c['weight']} | {'n/a' if c['score'] is None else c['score']} "
            f"| {c['detail']} |"
            for c in score["components"]
        ),
        "",
    ]
    if score["cap"]:
        lines += [f"Limited to {score['cap']['limit']}: {score['cap']['reason']}.", ""]
    lines += ["## Metrics", "", "| Metric | Value |", "| --- | ---: |"]
    lines += [
        f"| {name.replace('_', ' ')} | {'n/a' if value is None else value} |"
        for name, value in summary.items()
    ]
    lines += ["", "## Findings", ""]
    if not data["findings"]:
        lines += ["No findings.", ""]
    for item in data["findings"]:
        lines += [
            f"### {item['severity'].upper()}: {_text(item['title'])}",
            "",
            f"- Rule: {item['rule_id']} ({item['origin']}, confidence {item['confidence']:.0%})",
            f"- Location: {_code(item['path'] + ':' + str(item['start_line']))}",
            f"- Status: {item['status'].replace('_', ' ')}",
            f"- What: {_text(item['message'])}",
            f"- Do: {_text(item['recommendation'])}",
            "",
            *_block(item["evidence"]),
        ]
    lines += ["## Methodology", "", *(f"- {text}" for text in data["methodology"]), ""]
    lines += ["## Limitations", "", *(f"- {_text(text)}" for text in data["limitations"]), ""]
    return "\n".join(lines).encode()


def _text(value: str) -> str:
    """Analysed code must not be able to add markup, links or images to the report."""
    return re.sub(r"([\\*_\[\]<>|#!])", r"\\\1", " ".join(value.split()))


def _code(value: str) -> str:
    return "`` " + value.replace("`", "'") + " ``"


def _block(evidence: str) -> list[str]:
    if not evidence:
        return []
    longest = max((len(run) for run in re.findall(r"`+", evidence)), default=0)
    fence = "`" * max(3, longest + 1)
    return [fence, evidence, fence, ""]


RENDERERS: dict[str, tuple[Callable[[dict[str, Any]], bytes], str]] = {
    "pdf": (to_pdf, "application/pdf"),
    "html": (to_html, "text/html; charset=utf-8"),
    "json": (to_json, "application/json"),
    "md": (to_markdown, "text/markdown; charset=utf-8"),
}
