"""SQLite-backed run store behind a tiny interface (swap for Postgres to scale horizontally)."""

import sqlite3
import threading
from pathlib import Path

from aiharness.models import Run


class RunStore:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.execute(
                "CREATE TABLE IF NOT EXISTS runs ("
                "id TEXT PRIMARY KEY, created_at TEXT NOT NULL, data TEXT NOT NULL)"
            )
            self._db.commit()

    def save(self, run: Run) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO runs (id, created_at, data) VALUES (?, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
                (run.id, run.created_at.isoformat(), run.model_dump_json()),
            )
            self._db.commit()

    def get(self, run_id: str) -> Run | None:
        with self._lock:
            row = self._db.execute("SELECT data FROM runs WHERE id = ?", (run_id,)).fetchone()
        return Run.model_validate_json(row[0]) if row else None

    def list(self, limit: int = 50) -> list[Run]:
        with self._lock:
            rows = self._db.execute(
                "SELECT data FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [Run.model_validate_json(r[0]) for r in rows]

    def ping(self) -> bool:
        with self._lock:
            self._db.execute("SELECT 1")
        return True

    def close(self) -> None:
        with self._lock:
            self._db.close()
