"""SQLite 连接管理：WAL、每线程独立连接、建表。"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import sqlite3

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS detections (
    id TEXT PRIMARY KEY,
    media_type TEXT NOT NULL,
    original_name TEXT NOT NULL,
    source_path TEXT NOT NULL,
    result_path TEXT NOT NULL,
    model_name TEXT NOT NULL,
    detection_count INTEGER NOT NULL DEFAULT 0,
    avg_conf REAL NOT NULL DEFAULT 0,
    max_conf REAL NOT NULL DEFAULT 0,
    elapsed_ms INTEGER NOT NULL DEFAULT 0,
    frame_count INTEGER,
    boxes_json TEXT NOT NULL DEFAULT '[]',
    corrected_boxes_json TEXT,
    corrected_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_detections_created ON detections(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_detections_model ON detections(model_name);

CREATE TABLE IF NOT EXISTS video_jobs (
    id TEXT PRIMARY KEY,
    detection_id TEXT,
    status TEXT NOT NULL,
    progress REAL,
    total_frames INTEGER,
    processed_frames INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    crossings INTEGER,
    unique_tracks INTEGER,
    tracking INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON video_jobs(status);
"""


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    """旧库平滑升级：缺列就 ALTER TABLE 补上。"""
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(SCHEMA)
        _ensure_column(conn, "detections", "corrected_boxes_json", "corrected_boxes_json TEXT")
        _ensure_column(conn, "detections", "corrected_at", "corrected_at TEXT")
        _ensure_column(conn, "video_jobs", "crossings", "crossings INTEGER")
        _ensure_column(conn, "video_jobs", "unique_tracks", "unique_tracks INTEGER")
        _ensure_column(conn, "video_jobs", "tracking", "tracking INTEGER NOT NULL DEFAULT 0")


def mark_stale_jobs_failed() -> None:
    """服务重启后，把上次遗留的 queued/running 任务标记为失败。"""
    with get_db() as conn:
        conn.execute(
            "UPDATE video_jobs SET status='failed', error=?, updated_at=datetime('now','localtime') "
            "WHERE status IN ('queued','running')",
            ("服务重启，任务中断",),
        )
