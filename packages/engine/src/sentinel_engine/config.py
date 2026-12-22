"""Analysis configuration, from defaults, `.sentinel.yml` and platform settings."""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

import yaml

CONFIG_NAMES = (".sentinel.yml", ".sentinel.yaml")


class ConfigError(ValueError):
    pass


@dataclass(slots=True)
class Thresholds:
    function_loc: int = 60
    class_loc: int = 300
    class_methods: int = 20
    parameters: int = 5
    nesting: int = 4
    cyclomatic: int = 10
    cognitive: int = 15
    boolean_operators: int = 4
    branch_chain: int = 7
    module_imports: int = 20
    magic_numbers: int = 3
    duplicate_tokens: int = 70
    duplicate_lines: int = 6
    maintainability: int = 10
    coupling: int = 20
    controller_cyclomatic: int = 8
    coverage_percent: int = 50


@dataclass(slots=True)
class ArchitectureRule:
    id: str
    name: str
    source: str
    target: str
    condition: str = "must_not_import"
    severity: str = "medium"
    description: str = ""


CONDITIONS = ("must_not_import", "may_only_import")
SEVERITIES = ("critical", "high", "medium", "low", "info")


@dataclass(slots=True)
class Config:
    thresholds: Thresholds = field(default_factory=Thresholds)
    exclude: list[str] = field(default_factory=list)
    disabled_rules: set[str] = field(default_factory=set)
    architecture: list[ArchitectureRule] = field(default_factory=list)
    max_file_bytes: int = 1_000_000
    max_files: int = 20_000

    def merge(self, raw: dict[str, Any]) -> Config:
        self._merge_thresholds(raw.get("thresholds") or {})
        self.exclude.extend(_strings(raw.get("exclude"), "exclude"))
        self.disabled_rules.update(_strings(raw.get("disabled_rules"), "disabled_rules"))
        rules = raw.get("architecture") or []
        if not isinstance(rules, list):
            raise ConfigError("architecture must be a list")
        self.architecture.extend(_architecture_rule(item) for item in rules)
        return self

    def _merge_thresholds(self, raw: Any) -> None:
        if not isinstance(raw, dict):
            raise ConfigError("thresholds must be a mapping")
        known = {f.name for f in fields(Thresholds)}
        for key, value in raw.items():
            if key not in known:
                raise ConfigError(f"unknown threshold: {key}")
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ConfigError(f"threshold {key} must be a positive integer")
            setattr(self.thresholds, key, value)


def _strings(value: Any, name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ConfigError(f"{name} must be a list of strings")
    return value


def _architecture_rule(raw: Any) -> ArchitectureRule:
    if not isinstance(raw, dict):
        raise ConfigError("each architecture rule must be a mapping")
    missing = {"id", "name", "source", "target"} - raw.keys()
    if missing:
        raise ConfigError(f"architecture rule is missing: {', '.join(sorted(missing))}")
    known = {f.name for f in fields(ArchitectureRule)}
    rule = ArchitectureRule(**{k: str(v) for k, v in raw.items() if k in known})
    if rule.condition not in CONDITIONS:
        raise ConfigError(f"unknown condition: {rule.condition}")
    if rule.severity not in SEVERITIES:
        raise ConfigError(f"unknown severity: {rule.severity}")
    return rule


def load(root: Path) -> Config:
    config = Config()
    for name in CONFIG_NAMES:
        path = root / name
        if path.is_file() and not path.is_symlink():
            try:
                raw = yaml.safe_load(path.read_text("utf-8")) or {}
            except (yaml.YAMLError, UnicodeDecodeError) as error:
                raise ConfigError(f"{name} is not valid YAML") from error
            if not isinstance(raw, dict):
                raise ConfigError(f"{name} must be a mapping")
            return config.merge(raw)
    return config
