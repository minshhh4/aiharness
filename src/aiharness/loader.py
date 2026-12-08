import re
from pathlib import Path

import yaml

from aiharness.models import Suite

_NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def load_suite_file(path: str | Path) -> Suite:
    with open(path, encoding="utf-8") as fh:
        return Suite.model_validate(yaml.safe_load(fh))


def list_suites(suites_dir: str | Path) -> list[str]:
    return sorted(p.stem for p in Path(suites_dir).glob("*.yaml"))


def load_suite(suites_dir: str | Path, name: str) -> Suite:
    # Strict allow-list also prevents path traversal ("../../etc/passwd").
    if not _NAME_RE.match(name):
        raise ValueError("invalid suite name")
    path = Path(suites_dir) / f"{name}.yaml"
    if not path.is_file():
        raise FileNotFoundError(name)
    return load_suite_file(path)
