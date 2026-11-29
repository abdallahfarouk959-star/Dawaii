"""Fail when frontend/src/types/api.ts drifts from backend/app/schemas.py (run in CI)."""

import re
import sys
from pathlib import Path

from pydantic import BaseModel

from app import schemas

TS_PATH = Path(__file__).resolve().parents[2] / "frontend" / "src" / "types" / "api.ts"
SKIP = {"Envelope", "ErrorEnvelope"}  # generic/transport wrappers, not mirrored as-is
IFACE = re.compile(r"export interface (\w+)(?: extends (\w+))? \{(.*?)\n?\}", re.S)
FIELD = re.compile(r"(?:^|[;{\n])\s*(\w+)\??\s*:")


def ts_interfaces(text: str) -> dict[str, set[str]]:
    own: dict[str, set[str]] = {}
    parent: dict[str, str | None] = {}
    for name, ext, body in IFACE.findall(text):
        own[name] = set(FIELD.findall(body))
        parent[name] = ext or None

    def full(n: str) -> set[str]:
        return own[n] | (full(parent[n]) if parent[n] else set())

    return {n: full(n) for n in own}


def main() -> int:
    ts = ts_interfaces(TS_PATH.read_text(encoding="utf-8"))
    problems: list[str] = []
    for name, obj in vars(schemas).items():
        if not (isinstance(obj, type) and issubclass(obj, BaseModel)) or name in SKIP:
            continue
        if obj.__module__ != schemas.__name__ or name == "BaseModel":
            continue
        if name not in ts:
            problems.append(f"missing TS interface: {name}")
            continue
        py_fields = set(obj.model_fields)
        if py_fields != ts[name]:
            problems.append(
                f"{name}: only in Python {sorted(py_fields - ts[name])}, only in TS {sorted(ts[name] - py_fields)}"
            )
    for p in problems:
        print("DRIFT:", p)
    print("types in sync" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
