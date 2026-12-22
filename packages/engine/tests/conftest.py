from pathlib import Path

import pytest

from sentinel_engine.config import Config, load
from sentinel_engine.pipeline import Options, analyse

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"


@pytest.fixture
def scan(tmp_path):
    """Write files, analyse them without external scanners and return the result."""

    def run(files: dict[str, str], config: Config | None = None, **options):
        for name, content in files.items():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, "utf-8")
        settings = Options(security=False, **options)
        return analyse(tmp_path, config or load(tmp_path), settings)

    return run


def ids(result) -> set[str]:
    return {f["rule_id"] for f in result["findings"]}


def of(result, rule_id: str) -> list[dict]:
    return [f for f in result["findings"] if f["rule_id"] == rule_id]
