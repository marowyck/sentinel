"""Command line: `sentinel scan`, `sentinel rules` and `sentinel push`."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from .config import ConfigError
from .model import Severity
from .pipeline import Options, analyse
from .push import PushError, push
from .rules import specs

_ORDER = [s.value for s in Severity]


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        return arguments.run(arguments)
    except (ConfigError, PushError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sentinel", description="Audit a codebase without running it."
    )
    commands = parser.add_subparsers(required=True)
    scan = commands.add_parser("scan", help="analyse a local directory")
    scan.add_argument("path", type=Path)
    scan.add_argument("--json", type=Path, metavar="FILE", help="write the full result")
    scan.add_argument("--fail-on", choices=_ORDER, help="exit with 1 at this severity or above")
    scan.add_argument("--no-security", action="store_true", help="skip external scanners")
    scan.add_argument("--limit", type=int, default=20, help="findings to print (default 20)")
    scan.set_defaults(run=_scan)
    rules = commands.add_parser("rules", help="list every rule")
    rules.add_argument("--json", action="store_true")
    rules.set_defaults(run=_rules)
    upload = commands.add_parser("push", help="send a local directory to a Sentinel server")
    upload.add_argument("path", type=Path)
    upload.add_argument(
        "--server", default=os.environ.get("SENTINEL_SERVER", "http://localhost:3000")
    )
    upload.add_argument("--repository", required=True, help="repository id shown in its settings")
    upload.set_defaults(run=_push)
    return parser


def _scan(arguments: argparse.Namespace) -> int:
    if not arguments.path.is_dir():
        raise ConfigError(f"not a directory: {arguments.path}")
    result = analyse(arguments.path, options=Options(security=not arguments.no_security))
    if arguments.json:
        arguments.json.write_text(json.dumps(result, indent=2, default=str), "utf-8")
    _print(result, arguments.limit)
    if arguments.fail_on:
        limit = _ORDER.index(arguments.fail_on)
        return int(any(_ORDER.index(f["severity"]) <= limit for f in result["findings"]))
    return 0


def _print(result: dict[str, Any], limit: int) -> None:
    summary, score, findings = result["summary"], result["score"], result["findings"]
    print(
        f"Health   {score['value']} ({score['grade']})"
        if score["grade"]
        else "Health   no source code"
    )
    print(f"Files    {summary['source_files']} source, {summary['test_files']} test")
    print(f"Lines    {summary['loc']:,}")
    counts = Counter(f["severity"] for f in findings)
    print("Findings " + ", ".join(f"{counts[s]} {s}" for s in _ORDER))
    for tool in result["tools"]:
        print(
            f"{tool['tool']:<12} {tool['status']}{': ' + tool['reason'] if tool['reason'] else ''}"
        )
    print()
    for item in findings[:limit]:
        mark = "" if item["origin"] == "deterministic" else f" [{item['origin']}]"
        print(
            f"{item['severity'].upper():<9}{item['rule_id']}  {item['path']}:{item['start_line']}{mark}"
        )
        print(f"         {item['title']}: {item['message']}")
    if len(findings) > limit:
        print(f"\n{len(findings) - limit} more. Use --limit or --json to see them.")


def _rules(arguments: argparse.Namespace) -> int:
    if arguments.json:
        print(json.dumps([s.to_dict() for s in specs()], indent=2))
    else:
        for spec in specs():
            print(f"{spec.id}  {spec.severity:<8} {spec.origin:<13} {spec.name}")
    return 0


def _push(arguments: argparse.Namespace) -> int:
    token = os.environ.get("SENTINEL_TOKEN")
    if not token:
        raise PushError("set SENTINEL_TOKEN to an API token created in Settings")
    print(push(arguments.path, arguments.server, arguments.repository, token))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
