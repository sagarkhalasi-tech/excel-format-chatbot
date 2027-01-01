from __future__ import annotations

import secrets
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class StoredArtifact:
    created_at: float
    schema_id: str
    records: list[dict[str, Any]]
    report: dict[str, Any]
    filename_stem: str = "corrected"


@dataclass
class ArtifactStore:
    ttl_seconds: int = 3600
    _items: dict[str, StoredArtifact] = field(default_factory=dict)

    def put(
        self,
        schema_id: str,
        records: list[dict[str, Any]],
        report: dict[str, Any],
        filename_stem: str = "corrected",
    ) -> str:
        self._purge()
        artifact_id = secrets.token_urlsafe(12)
        self._items[artifact_id] = StoredArtifact(
            created_at=time.time(),
            schema_id=schema_id,
            records=records,
            report=report,
            filename_stem=filename_stem,
        )
        return artifact_id

    def get(self, artifact_id: str) -> StoredArtifact | None:
        self._purge()
        return self._items.get(artifact_id)

    def _purge(self) -> None:
        now = time.time()
        expired = [
            key
            for key, value in self._items.items()
            if now - value.created_at > self.ttl_seconds
        ]
        for key in expired:
            del self._items[key]


artifact_store = ArtifactStore()
