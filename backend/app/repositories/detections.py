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


def _where(
    *,
    media_type: str | None = None,
    keyword: str | None = None,
    model_name: str | None = None,
    ids: list[str] | None = None,
) -> tuple[str, list[Any]]:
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
    if ids:
        placeholders = ",".join("?" for _ in ids)
        clauses.append(f"id IN ({placeholders})")
        params.extend(ids)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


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
    where, params = _where(media_type=media_type, keyword=keyword, model_name=model_name)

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
    data["corrected_boxes"] = (
        json.loads(row["corrected_boxes_json"]) if row["corrected_boxes_json"] else None
    )
    data["corrected_at"] = row["corrected_at"]
    return data


def set_corrections(record_id: str, boxes: list[dict] | None) -> dict | None:
    """保存人工修正后的框；传 None 清除修正，恢复原始检测结果。"""
    with get_db() as conn:
        row = conn.execute("SELECT id FROM detections WHERE id = ?", (record_id,)).fetchone()
        if row is None:
            return None
        if boxes is None:
            conn.execute(
                "UPDATE detections SET corrected_boxes_json = NULL, corrected_at = NULL WHERE id = ?",
                (record_id,),
            )
        else:
            conn.execute(
                "UPDATE detections SET corrected_boxes_json = ?, corrected_at = ? WHERE id = ?",
                (json.dumps(boxes[:500], ensure_ascii=False), now_iso(), record_id),
            )
    return get(record_id)


def corrected_summary() -> list[dict]:
    """已人工修正过的记录列表（用于数据集页）。"""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, original_name, media_type, model_name, corrected_at, corrected_boxes_json
            FROM detections
            WHERE corrected_boxes_json IS NOT NULL
            ORDER BY corrected_at DESC
            """
        ).fetchall()
    return [
        {
            "id": row["id"],
            "original_name": row["original_name"],
            "media_type": row["media_type"],
            "model_name": row["model_name"],
            "corrected_at": row["corrected_at"],
            "box_count": len(json.loads(row["corrected_boxes_json"] or "[]")),
        }
        for row in rows
    ]


def records_for_stats(
    *,
    start_iso: str | None = None,
    end_iso: str | None = None,
    media_type: str | None = None,
) -> list[dict]:
    """区间内记录的「生效框」（有修正用修正，否则用原始检测）与源文件路径。"""
    where, params = _range_clause(start_iso, end_iso)
    clauses: list[str] = []
    if where:
        clauses.append(where[len("WHERE "):])
    if media_type:
        clauses.append("media_type = ?")
        params.append(media_type)
    sql_where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, media_type, original_name, source_path, boxes_json, corrected_boxes_json "
            f"FROM detections {sql_where}",
            params,
        ).fetchall()
    result: list[dict] = []
    for row in rows:
        raw = row["corrected_boxes_json"] or row["boxes_json"]
        result.append(
            {
                "id": row["id"],
                "media_type": row["media_type"],
                "original_name": row["original_name"],
                "source_path": row["source_path"],
                "boxes": json.loads(raw),
            }
        )
    return result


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


def export_rows(
    *,
    media_type: str | None = None,
    keyword: str | None = None,
    model_name: str | None = None,
    ids: list[str] | None = None,
    sort_by: str = "created_at",
    order: str = "desc",
) -> list[dict]:
    where, params = _where(
        media_type=media_type, keyword=keyword, model_name=model_name, ids=ids
    )
    column = SORTABLE.get(sort_by, "created_at")
    direction = "ASC" if order.lower() == "asc" else "DESC"
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT * FROM detections {where} ORDER BY {column} {direction}", params
        ).fetchall()
    return [_to_record(row) for row in rows]


def date_bounds() -> tuple[str | None, str | None]:
    """最早 / 最晚一条记录的日期（YYYY-MM-DD）；空库返回 (None, None)。"""
    with get_db() as conn:
        row = conn.execute(
            "SELECT MIN(date(created_at)) AS first, MAX(date(created_at)) AS last FROM detections"
        ).fetchone()
    return row["first"], row["last"]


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
