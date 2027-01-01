from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from app.models import SchemaConfig

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"


@lru_cache(maxsize=16)
def load_schema(schema_id: str) -> SchemaConfig:
    path = SCHEMAS_DIR / f"{schema_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Schema '{schema_id}' not found at {path}")
    with path.open(encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    return SchemaConfig.model_validate(raw)


def list_schemas() -> list[SchemaConfig]:
    schemas: list[SchemaConfig] = []
    for path in sorted(SCHEMAS_DIR.glob("*.yaml")):
        schemas.append(load_schema(path.stem))
    return schemas

