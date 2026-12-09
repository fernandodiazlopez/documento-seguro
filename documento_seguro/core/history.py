"""Historial local y opcional de entregas (SQLite).

Solo guarda datos de la entrega: nunca el contenido de los documentos.
"""
from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


def default_db_path() -> Path:
    base = os.environ.get("APPDATA") or os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "DocumentoSeguro" / "historial.db"


@dataclass
class HistoryEntry:
    id: int | None
    created_at: str
    delivery_id: str
    document: str
    recipient: str
    purpose: str
    output: str
    pages: int
    encrypted: bool


class History:
    def __init__(self, db_path: Path | None = None):
        self.db_path = Path(db_path) if db_path else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute(
                """CREATE TABLE IF NOT EXISTS entregas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    delivery_id TEXT NOT NULL UNIQUE,
                    document TEXT NOT NULL,
                    recipient TEXT,
                    purpose TEXT,
                    output TEXT,
                    pages INTEGER,
                    encrypted INTEGER
                )"""
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def add(self, *, delivery_id: str, document: str, recipient: str, purpose: str,
            output: str, pages: int, encrypted: bool) -> None:
        with self._connect() as con:
            con.execute(
                "INSERT INTO entregas (created_at, delivery_id, document, recipient, purpose, output, pages, encrypted)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (datetime.now().strftime("%Y-%m-%d %H:%M"), delivery_id, document, recipient,
                 purpose, output, pages, int(encrypted)),
            )

    def list(self, search: str = "") -> list[HistoryEntry]:
        sql = "SELECT id, created_at, delivery_id, document, recipient, purpose, output, pages, encrypted FROM entregas"
        params: tuple = ()
        if search.strip():
            like = f"%{search.strip()}%"
            sql += " WHERE delivery_id LIKE ? OR document LIKE ? OR recipient LIKE ? OR purpose LIKE ?"
            params = (like, like, like, like)
        sql += " ORDER BY id DESC"
        with self._connect() as con:
            rows = con.execute(sql, params).fetchall()
        return [HistoryEntry(r[0], r[1], r[2], r[3], r[4] or "", r[5] or "", r[6] or "", r[7] or 0, bool(r[8]))
                for r in rows]

    def delete(self, ids: list[int]) -> None:
        if not ids:
            return
        with self._connect() as con:
            con.executemany("DELETE FROM entregas WHERE id = ?", [(i,) for i in ids])

    def clear(self) -> None:
        with self._connect() as con:
            con.execute("DELETE FROM entregas")
