"""数据集管理：统计已修正样本，导出 YOLO 格式数据集（图片 + labels + data.yaml）。"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from ..core.config import DATA_DIR
from ..repositories import detections as detection_repo
from ..services.visualize import image_dimensions

router = APIRouter(prefix="/api/dataset", tags=["dataset"])


@router.get("/summary")
def dataset_summary() -> dict:
    rows = detection_repo.records_for_stats()
    corrected = detection_repo.corrected_summary()
    image_records = [row for row in rows if row["media_type"] == "image"]
    return {
        "records": len(rows),
        "image_records": len(image_records),
        "video_records": len(rows) - len(image_records),
        "total_boxes": sum(len(row["boxes"]) for row in image_records),
        "corrected_records": len(corrected),
        "corrected_list": corrected[:20],
    }


@router.get("/export")
def export_dataset(
    only_corrected: bool = Query(False, description="只导出人工修正过的记录"),
) -> StreamingResponse:
    rows = [
        row
        for row in detection_repo.records_for_stats()
        if row["media_type"] == "image"
    ]
    if only_corrected:
        corrected_ids = {item["id"] for item in detection_repo.corrected_summary()}
        rows = [row for row in rows if row["id"] in corrected_ids]
    if not rows:
        raise HTTPException(status_code=404, detail="没有可导出的图片记录")

    # 类别映射：bicycle 排第一，其余按出现顺序
    class_names: list[str] = []
    for row in rows:
        for box in row["boxes"]:
            name = str(box.get("class_name", "bicycle")).lower()
            if name not in class_names:
                class_names.append(name)
    if not class_names:
        class_names = ["bicycle"]
    if "bicycle" in class_names:
        class_names.remove("bicycle")
        class_names.insert(0, "bicycle")
    class_index = {name: index for index, name in enumerate(class_names)}

    buffer = io.BytesIO()
    exported = 0
    exported_boxes = 0
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for row in rows:
            source = (DATA_DIR / row["source_path"]).resolve()
            if not source.is_file() or not source.is_relative_to(DATA_DIR.resolve()):
                continue
            dims = image_dimensions(source)
            if not dims:
                continue
            width, height = dims
            if width <= 0 or height <= 0:
                continue
            suffix = source.suffix.lower() or ".jpg"
            image_name = f"{row['id']}{suffix}"
            archive.write(source, f"images/{image_name}")

            lines: list[str] = []
            for box in row["boxes"]:
                x1, y1, x2, y2 = box["bbox"][:4]
                x1, x2 = max(0.0, min(float(width), x1)), max(0.0, min(float(width), x2))
                y1, y2 = max(0.0, min(float(height), y1)), max(0.0, min(float(height), y2))
                box_w, box_h = x2 - x1, y2 - y1
                if box_w < 2 or box_h < 2:
                    continue
                cx = (x1 + x2) / 2.0 / width
                cy = (y1 + y2) / 2.0 / height
                cls = class_index[str(box.get("class_name", "bicycle")).lower()]
                lines.append(f"{cls} {cx:.6f} {cy:.6f} {box_w / width:.6f} {box_h / height:.6f}")
            if not lines:
                continue
            archive.writestr(f"labels/{row['id']}.txt", "\n".join(lines) + "\n")
            exported += 1
            exported_boxes += len(lines)

        yaml_lines = [
            "# BikeVision 导出数据集（YOLO 格式）",
            "path: .",
            "train: images",
            "val: images",
            "names:",
        ]
        yaml_lines += [f"  {index}: {name}" for index, name in enumerate(class_names)]
        archive.writestr("data.yaml", "\n".join(yaml_lines) + "\n")
        archive.writestr(
            "README.txt",
            "目录说明：\n"
            "  images/  原图（文件名 = 记录 ID）\n"
            "  labels/  对应 YOLO 标签（class cx cy w h，已归一化）\n"
            "  data.yaml 类别配置\n"
            f"导出记录数：{exported}，标注框数：{exported_boxes}\n"
            + ("来源：人工修正后的框" if only_corrected else "来源：有修正用修正框，否则用原始检测框")
            + "\n",
        )

    size = buffer.tell()
    buffer.seek(0)
    filename = "bikevision_corrected_dataset.zip" if only_corrected else "bikevision_dataset.zip"
    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(size),
        },
    )
