"""检测记录仓储层：所有 SQL 都在这里，路由与服务不直接写 SQL。"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from ..core.database import get_db

SORTABLE = {
    "created_at": "created_at",
    "detection_count": "detection_count",
    "avg_conf": "avg_conf",
    "elapsed_ms": "elapsed_ms",
}


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _to_record(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "media_type": row["media_type"],
        "original_name": row["original_name"],
        "model_name": row["model_name"],
        "detection_count": row["detection_count"],
        "avg_conf": row["avg_conf"],
        "max_conf": row["max_conf"],
        "elapsed_ms": row["elapsed_ms"],
        "frame_count": row["frame_count"],
        "source_url": f"/media/{row['source_path']}",
        "result_url": f"/media/{row['result_path']}",
        "created_at": row["created_at"],
    }


def insert(
    *,
    record_id: str,
    media_type: str,
    original_name: str,
    source_path: str,
    result_path: str,
    model_name: str,
    detection_count: int,
    avg_conf: float,
    max_conf: float,
    elapsed_ms: int,
    boxes: list[dict],
    frame_count: int | None = None,
) -> dict:
    created_at = now_iso()
    boxes_json = json.dumps(boxes[:500], ensure_ascii=False)
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO detections (
                id, media_type, original_name, source_path, result_path,
                model_name, detection_count, avg_conf, max_conf, elapsed_ms,
                frame_count, boxes_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                media_type,
                original_name,
                source_path,
                result_path,
                model_name,
                detection_count,
                round(avg_conf, 4),
                round(max_conf, 4),
                elapsed_ms,
                frame_count,
                boxes_json,
                created_at,
            ),
        )
    return {
        "id": record_id,
        "media_type": media_type,
        "original_name": original_name,
        "source_url": f"/media/{source_path}",
        "result_url": f"/media/{result_path}",
        "model_name": model_name,
        "detection_count": detection_count,
        "avg_conf": round(avg_conf, 4),
        "max_conf": round(max_conf, 4),
        "elapsed_ms": elapsed_ms,
        "frame_count": frame_count,
        "detections": boxes,
        "created_at": created_at,
    }


def search(
    *,
    page: int,
    page_size: int,
    media_type: str | None = None,
    keyword: str | None = None,
    model_name: str | None = None,
    sort_by: str = "created_at",
    order: str = "desc",
) -> tuple[list[dict], int]:
    clauses: list[str] = []
    params: list[Any] = []
    if media_type:
        clauses.append("media_type = ?")
        params.append(media_type)
    if keyword:
        clauses.append("(original_name LIKE ? OR model_name LIKE ?)")
        like = f"%{keyword}%"
        params.extend([like, like])
    if model_name:
        clauses.append("model_name = ?")
        params.append(model_name)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    column = SORTABLE.get(sort_by, "created_at")
    direction = "ASC" if order.lower() == "asc" else "DESC"

    with get_db() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) AS n FROM detections {where}", params
        ).fetchone()["n"]
        rows = conn.execute(
            f"SELECT * FROM detections {where} ORDER BY {column} {direction} "
            "LIMIT ? OFFSET ?",
            (*params, page_size, (page - 1) * page_size),
        ).fetchall()
    return [_to_record(row) for row in rows], total


def get(record_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM detections WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        return None
    data = _to_record(row)
    data["detections"] = json.loads(row["boxes_json"])
    return data


def get_paths(record_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT source_path, result_path FROM detections WHERE id = ?", (record_id,)
        ).fetchone()
    return dict(row) if row else None


def delete(record_id: str) -> bool:
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM detections WHERE id = ?", (record_id,))
        conn.execute("DELETE FROM video_jobs WHERE detection_id = ?", (record_id,))
    return cursor.rowcount > 0


def all_for_export() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM detections ORDER BY created_at DESC"
        ).fetchall()
    return [_to_record(row) for row in rows]


def distinct_models() -> list[str]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT model_name FROM detections ORDER BY model_name"
        ).fetchall()
    return [row["model_name"] for row in rows]


def summary() -> dict:
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(detection_count), 0) AS bicycles,
                   COALESCE(AVG(avg_conf), 0) AS avg_conf,
                   COALESCE(MAX(max_conf), 0) AS best_conf,
                   SUM(CASE WHEN media_type = 'image' THEN 1 ELSE 0 END) AS images,
                   SUM(CASE WHEN media_type = 'video' THEN 1 ELSE 0 END) AS videos,
                   SUM(CASE WHEN date(created_at) = date('now','localtime') THEN 1 ELSE 0 END) AS today,
                   COALESCE(AVG(elapsed_ms), 0) AS avg_ms
            FROM detections
            """
        ).fetchone()
    return dict(row)


def range_stats(start_iso: str, end_iso: str) -> dict:
    """按日期区间统计，end 含当天。"""
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(detection_count), 0) AS bicycles,
                   COALESCE(AVG(avg_conf), 0) AS avg_conf,
                   COALESCE(AVG(elapsed_ms), 0) AS avg_ms,
                   SUM(CASE WHEN media_type = 'image' THEN 1 ELSE 0 END) AS images,
                   SUM(CASE WHEN media_type = 'video' THEN 1 ELSE 0 END) AS videos
            FROM detections
            WHERE date(created_at) BETWEEN ? AND ?
            """,
            (start_iso, end_iso),
        ).fetchone()
    return dict(row)


def daily(start_iso: str, end_iso: str | None = None) -> list[dict]:
    clauses = ["date(created_at) >= ?"]
    params: list[Any] = [start_iso]
    if end_iso:
        clauses.append("date(created_at) <= ?")
        params.append(end_iso)
    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT date(created_at) AS day,
                   COUNT(*) AS count,
                   COALESCE(SUM(detection_count), 0) AS bicycles
            FROM detections
            WHERE {' AND '.join(clauses)}
            GROUP BY day
            """,
            params,
        ).fetchall()
    return [dict(row) for row in rows]


def _range_clause(start_iso: str | None, end_iso: str | None) -> tuple[str, list[Any]]:
    if not start_iso and not end_iso:
        return "", []
    if start_iso and end_iso:
        return "WHERE date(created_at) BETWEEN ? AND ?", [start_iso, end_iso]
    if start_iso:
        return "WHERE date(created_at) >= ?", [start_iso]
    return "WHERE date(created_at) <= ?", [end_iso]


def all_boxes(start_iso: str | None = None, end_iso: str | None = None) -> list[dict]:
    where, params = _range_clause(start_iso, end_iso)
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT boxes_json FROM detections {where}", params
        ).fetchall()
    boxes: list[dict] = []
    for row in rows:
        boxes.extend(json.loads(row["boxes_json"]))
    return boxes


def image_counts(start_iso: str | None = None, end_iso: str | None = None) -> list[int]:
    where, params = _range_clause(start_iso, end_iso)
    extra = "AND" if where else "WHERE"
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT detection_count FROM detections {where} {extra} media_type = 'image'",
            params,
        ).fetchall()
    return [row["detection_count"] for row in rows]


def by_model(start_iso: str | None = None, end_iso: str | None = None) -> list[dict]:
    where, params = _range_clause(start_iso, end_iso)
    with get_db() as conn:
        rows = conn.execute(
            f"""
            SELECT model_name, COUNT(*) AS count,
                   COALESCE(AVG(detection_count), 0) AS avg_bicycles,
                   COALESCE(AVG(avg_conf), 0) AS avg_conf,
                   COALESCE(AVG(elapsed_ms), 0) AS avg_ms
            FROM detections
            {where}
            GROUP BY model_name
            ORDER BY count DESC
            """,
            params,
        ).fetchall()
    return [dict(row) for row in rows]


def delete_many(record_ids: list[str]) -> list[str]:
    """返回真正删除成功的 id 列表。"""
    deleted: list[str] = []
    with get_db() as conn:
        for record_id in record_ids:
            cursor = conn.execute("DELETE FROM detections WHERE id = ?", (record_id,))
            if cursor.rowcount:
                conn.execute("DELETE FROM video_jobs WHERE detection_id = ?", (record_id,))
                deleted.append(record_id)
    return deleted


def file_paths(record_ids: list[str]) -> list[dict]:
    if not record_ids:
        return []
    placeholders = ",".join("?" for _ in record_ids)
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT source_path, result_path FROM detections WHERE id IN ({placeholders})",
            record_ids,
        ).fetchall()
    return [dict(row) for row in rows]
