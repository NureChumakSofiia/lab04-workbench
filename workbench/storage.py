import csv
import io
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('ask', 'team')),
    created TEXT NOT NULL,
    input TEXT NOT NULL,
    output TEXT NOT NULL,
    llm_calls INTEGER NOT NULL,
    tokens INTEGER NOT NULL,
    seconds REAL NOT NULL,
    stop_reason TEXT,
    rating INTEGER CHECK (rating IN (0, 1)),
    saved_path TEXT,
    details TEXT
)
"""


class HistoryStore:
    def __init__(self, path: Path | str):
        self.path = str(path)
        with self._connect() as db:
            db.execute(SCHEMA)

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def add(self, kind, input_text, output, llm_calls, tokens, seconds,
            stop_reason="", details=None):
        run_id = uuid.uuid4().hex[:12]
        with self._connect() as db:
            db.execute(
                """INSERT INTO runs (id, kind, created, input, output, llm_calls, tokens,
                seconds, stop_reason, details) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (run_id, kind, datetime.now().isoformat(timespec="seconds"), input_text,
                 output, llm_calls, tokens, seconds, stop_reason,
                 json.dumps(details or {}, ensure_ascii=False, default=str)),
            )
        return run_id

    def rate(self, run_id, rating):
        with self._connect() as db:
            db.execute("UPDATE runs SET rating = ? WHERE id = ?", (rating, run_id))

    def mark_saved(self, run_id, path):
        with self._connect() as db:
            db.execute("UPDATE runs SET saved_path = ? WHERE id = ?", (str(path), run_id))

    def get(self, run_id):
        with self._connect() as db:
            row = db.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return dict(row) if row else None

    def list(self):
        with self._connect() as db:
            rows = db.execute(
                """SELECT id, kind, created, input, llm_calls, tokens, seconds,
                stop_reason, rating, saved_path FROM runs ORDER BY created DESC, rowid DESC"""
            ).fetchall()
        return [dict(row) for row in rows]

    def summary(self):
        with self._connect() as db:
            row = db.execute(
                """SELECT COUNT(*) AS runs, AVG(llm_calls) AS avg_calls,
                AVG(seconds) AS avg_seconds, SUM(tokens) AS tokens,
                AVG(rating) AS positive_share, SUM(saved_path IS NOT NULL) AS saved
                FROM runs"""
            ).fetchone()
        return dict(row)

    def csv(self):
        rows = self.list()
        out = io.StringIO()
        fields = ["id", "kind", "created", "input", "llm_calls", "tokens",
                  "seconds", "stop_reason", "rating", "saved_path"]
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
        return out.getvalue()
