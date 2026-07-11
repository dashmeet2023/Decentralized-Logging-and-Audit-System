"""
Storage layer – each "node" is an independent SQLite database file.

The module is intentionally low-level (plain sqlite3) so there is zero ORM
overhead and the on-disk format is inspectable with standard tools.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional


# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS audit_log (
    idx          INTEGER PRIMARY KEY,   -- zero-based chain index
    timestamp    TEXT    NOT NULL,
    actor        TEXT    NOT NULL,
    action       TEXT    NOT NULL,
    resource     TEXT    NOT NULL,
    metadata     TEXT    NOT NULL,      -- JSON-serialised dict
    prev_hash    TEXT    NOT NULL,
    entry_hash   TEXT    NOT NULL UNIQUE
);
"""

_CREATE_IDX_ACTOR  = "CREATE INDEX IF NOT EXISTS idx_actor  ON audit_log(actor);"
_CREATE_IDX_ACTION = "CREATE INDEX IF NOT EXISTS idx_action ON audit_log(action);"


# ---------------------------------------------------------------------------
# Node class
# ---------------------------------------------------------------------------

class StorageNode:
    """Wraps a single SQLite file acting as one storage replica."""

    def __init__(self, node_id: int, db_path: Path) -> None:
        self.node_id = node_id
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._initialise()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _initialise(self) -> None:
        with self._conn:
            self._conn.execute(_CREATE_TABLE)
            self._conn.execute(_CREATE_IDX_ACTOR)
            self._conn.execute(_CREATE_IDX_ACTION)

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        # Deserialise metadata from JSON string back to dict
        if isinstance(d.get("metadata"), str):
            d["metadata"] = json.loads(d["metadata"])
        # Rename 'idx' → 'index' for consistency with schema models
        d["index"] = d.pop("idx")
        return d

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def append(
        self,
        index: int,
        timestamp: str,
        actor: str,
        action: str,
        resource: str,
        metadata: dict[str, Any],
        prev_hash: str,
        entry_hash: str,
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT INTO audit_log
                    (idx, timestamp, actor, action, resource, metadata, prev_hash, entry_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    index,
                    timestamp,
                    actor,
                    action,
                    resource,
                    json.dumps(metadata, sort_keys=True),
                    prev_hash,
                    entry_hash,
                ),
            )

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()
        return row[0] if row else 0

    def get_by_index(self, index: int) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM audit_log WHERE idx = ?", (index,)
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def get_last_entry(self) -> Optional[dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM audit_log ORDER BY idx DESC LIMIT 1"
        ).fetchone()
        return self._row_to_dict(row) if row else None

    def list_entries(
        self,
        page: int = 1,
        page_size: int = 50,
        actor: Optional[str] = None,
        action: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        filters: list[str] = []
        params: list[Any] = []

        if actor:
            filters.append("actor = ?")
            params.append(actor)
        if action:
            filters.append("action = ?")
            params.append(action)

        where = ("WHERE " + " AND ".join(filters)) if filters else ""
        offset = (page - 1) * page_size

        rows = self._conn.execute(
            f"SELECT * FROM audit_log {where} ORDER BY idx ASC LIMIT ? OFFSET ?",
            (*params, page_size, offset),
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def count_filtered(
        self,
        actor: Optional[str] = None,
        action: Optional[str] = None,
    ) -> int:
        filters: list[str] = []
        params: list[Any] = []

        if actor:
            filters.append("actor = ?")
            params.append(actor)
        if action:
            filters.append("action = ?")
            params.append(action)

        where = ("WHERE " + " AND ".join(filters)) if filters else ""
        row = self._conn.execute(
            f"SELECT COUNT(*) FROM audit_log {where}", params
        ).fetchone()
        return row[0] if row else 0

    def get_all_entries_ordered(self) -> list[dict[str, Any]]:
        """Return every entry in chain order for integrity checking."""
        rows = self._conn.execute(
            "SELECT * FROM audit_log ORDER BY idx ASC"
        ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Close
    # ------------------------------------------------------------------

    def close(self) -> None:
        self._conn.close()
