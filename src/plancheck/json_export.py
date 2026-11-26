"""Versionierter JSON-Export des Analysemodells."""

import json
from dataclasses import fields, is_dataclass
from pathlib import Path

from .compare import ComparisonResult
from .model import Document


class _ModelEncoder(json.JSONEncoder):
    def default(self, value):
        if is_dataclass(value):
            return {field.name: getattr(value, field.name) for field in fields(value)}
        return super().default(value)


def write_json(document: Document | ComparisonResult, destination: str | Path) -> None:
    with Path(destination).open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(document, stream, cls=_ModelEncoder, ensure_ascii=False, allow_nan=False, indent=2)
        stream.write("\n")
