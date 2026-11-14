"""检测历史记录接口：列表、搜索、排序、详情、删除、导出。"""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..core.config import DATA_DIR
from ..repositories import detections as detection_repo
from ..schemas import PageResponse, RecordItem

router = APIRouter(prefix="/api/records", tags=["history"])


@router.get("", response_model=PageResponse)
def list_records(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    media_type: str | None = Query(None, pattern="^(image|video)$"),
    keyword: str | None = Query(None, max_length=80),
    model_name: str | None = Query(None, max_length=80),
    sort_by: str = Query(
        "created_at", pattern="^(created_at|detection_count|avg_conf|elapsed_ms)$"
    ),
    order: str = Query("desc", pattern="^(asc|desc)$"),
) -> PageResponse:
    items, total = detection_repo.search(
        page=page,
        page_size=page_size,
        media_type=media_type,
        keyword=keyword,
        model_name=model_name,
        sort_by=sort_by,
        order=order,
    )
    return PageResponse(
        items=[RecordItem(**item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/filters")
def record_filters() -> dict:
    return {"models": detection_repo.distinct_models()}


@router.get("/export")
def export_records() -> StreamingResponse:
    rows = detection_repo.all_for_export()
    buffer = io.StringIO()
    buffer.write("\ufeff")  # Excel 打开中文不乱码
    writer = csv.writer(buffer)
    writer.writerow(
        ["id", "类型", "文件名", "模型", "自行车数", "平均置信度", "最高置信度", "耗时ms", "帧数", "时间"]
    )
    for row in rows:
        writer.writerow(
            [
                row["id"],
                "图片" if row["media_type"] == "image" else "视频",
                row["original_name"],
                row["model_name"],
                row["detection_count"],
                row["avg_conf"],
                row["max_conf"],
                row["elapsed_ms"],
                row["frame_count"] or "",
                row["created_at"],
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="detections.csv"'},
    )


@router.get("/{record_id}")
def get_record_detail(record_id: str) -> dict:
    record = detection_repo.get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return record


@router.delete("/{record_id}")
def delete_record(record_id: str) -> dict:
    paths = detection_repo.get_paths(record_id)
    if paths is None:
        raise HTTPException(status_code=404, detail="记录不存在")

    for key in ("source_path", "result_path"):
        path = (DATA_DIR / paths[key]).resolve()
        if path.is_relative_to(DATA_DIR.resolve()):
            path.unlink(missing_ok=True)

    detection_repo.delete(record_id)
    return {"ok": True, "id": record_id}


class BulkDeletePayload(BaseModel):
    ids: list[str] = Field(..., min_length=1, max_length=200)


@router.post("/bulk-delete")
def bulk_delete(payload: BulkDeletePayload) -> dict:
    paths = detection_repo.file_paths(payload.ids)
    for item in paths:
        for key in ("source_path", "result_path"):
            path = (DATA_DIR / item[key]).resolve()
            if path.is_relative_to(DATA_DIR.resolve()):
                path.unlink(missing_ok=True)
    deleted = detection_repo.delete_many(payload.ids)
    return {"ok": True, "deleted": len(deleted), "ids": deleted}
