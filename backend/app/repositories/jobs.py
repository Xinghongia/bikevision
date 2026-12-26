"""视频任务仓储层。"""

from __future__ import annotations

from typing import Any

from ..core.database import get_db
from .detections import now_iso


def create(job_id: str) -> dict:
    now = now_iso()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO video_jobs
                (id, status, progress, processed_frames, created_at, updated_at)
            VALUES (?, 'queued', 0, 0, ?, ?)
            """,
            (job_id, now, now),
        )
    return {"id": job_id, "status": "queued", "created_at": now}


def update(job_id: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = now_iso()
    columns = ", ".join(f"{key} = ?" for key in fields)
    with get_db() as conn:
        conn.execute(
            f"UPDATE video_jobs SET {columns} WHERE id = ?",
            (*fields.values(), job_id),
        )


def get(job_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT j.*, d.result_path, d.original_name
            FROM video_jobs j
            LEFT JOIN detections d ON d.id = j.detection_id
            WHERE j.id = ?
            """,
            (job_id,),
        ).fetchone()
        if row is None:
            return None
        data = dict(row)
        if data.get("result_path"):
            data["result_url"] = f"/media/{data['result_path']}"
    return data


def cancel(job_id: str) -> bool:
    with get_db() as conn:
        cursor = conn.execute(
            "UPDATE video_jobs SET status='cancelled', error=?, updated_at=? "
            "WHERE id = ? AND status IN ('queued','running')",
            ("用户取消", now_iso(), job_id),
        )
    return cursor.rowcount > 0


def is_cancelled(job_id: str) -> bool:
    with get_db() as conn:
        row = conn.execute("SELECT status FROM video_jobs WHERE id = ?", (job_id,)).fetchone()
    return bool(row and row["status"] == "cancelled")


def recent(limit: int = 10) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM video_jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]


def recent_detailed(limit: int = 10) -> list[dict]:
    """最近视频任务，附带成品的 result_url / original_name（用于任务列表与刷新后恢复）。"""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT j.*, d.result_path, d.original_name
            FROM video_jobs j
            LEFT JOIN detections d ON d.id = j.detection_id
            ORDER BY j.created_at DESC, j.rowid DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    items: list[dict] = []
    for row in rows:
        data = dict(row)
        if data.get("result_path"):
            data["result_url"] = f"/media/{data['result_path']}"
        items.append(data)
    return items


def counts() -> dict:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS n FROM video_jobs GROUP BY status"
        ).fetchall()
    return {row["status"]: row["n"] for row in rows}
