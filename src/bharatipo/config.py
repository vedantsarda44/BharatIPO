from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", override=False)


@dataclass(frozen=True)
class Settings:
    data_path: Path
    db_path: Path
    index_path: Path
    api_key: str
    base_url: str
    model: str
    cutoff: datetime | None

    @classmethod
    def from_env(cls) -> "Settings":
        def local_path(name: str, default: str) -> Path:
            value = Path(os.getenv(name, default))
            return value if value.is_absolute() else ROOT / value

        cutoff_raw = os.getenv("BHARATIPO_CUTOFF", "").strip()
        try:
            cutoff = datetime.fromisoformat(cutoff_raw) if cutoff_raw else None
        except ValueError as exc:
            raise ValueError("BHARATIPO_CUTOFF must be an ISO-8601 timestamp or blank") from exc
        return cls(
            data_path=local_path("BHARATIPO_DATA_PATH", "data/content.json"),
            db_path=local_path("BHARATIPO_DB_PATH", "data/bharatipo.sqlite3"),
            index_path=local_path("BHARATIPO_INDEX_PATH", "data/param2-index.npz"),
            api_key=os.getenv("BHARATGEN_API_KEY", "").strip(),
            base_url=os.getenv("BHARATGEN_BASE_URL", "https://api-3cf4b59f.bharatgen.com").rstrip("/"),
            model=os.getenv("BHARATGEN_MODEL", "param2-embedding").strip(),
            cutoff=cutoff,
        )
