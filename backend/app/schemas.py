"""API 响应模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class DetectionBox(BaseModel):
    class_id: int
    class_name: str
    confidence: float
    bbox: list[float] = Field(description="[x1, y1, x2, y2]")


class DetectionResponse(BaseModel):
    id: str
    media_type: str
    original_name: str
    model_name: str
    detection_count: int
    avg_conf: float
    max_conf: float
    elapsed_ms: int
    image_url: str | None = None
    source_url: str | None = None
    detections: list[DetectionBox]
    created_at: str


class BatchItem(BaseModel):
    id: str
    original_name: str
    model_name: str
    detection_count: int
    avg_conf: float
    max_conf: float
    elapsed_ms: int
    image_url: str | None = None
    source_url: str | None = None
    detections: list[DetectionBox]
    created_at: str


class BatchResponse(BaseModel):
    total: int
    total_bicycles: int
    elapsed_ms: int
    items: list[BatchItem]


class JobResponse(BaseModel):
    id: str
    status: str
    progress: float | None = None
    total_frames: int | None = None
    processed_frames: int = 0
    error: str | None = None
    result_url: str | None = None
    detection_id: str | None = None
    original_name: str | None = None
    tracking: bool = False
    crossings: int | None = None
    unique_tracks: int | None = None
    created_at: str


class FrameResponse(BaseModel):
    detections: list[DetectionBox]
    elapsed_ms: int
    width: int
    height: int
    detection_count: int


class CorrectionBox(BaseModel):
    class_id: int = 0
    class_name: str = "bicycle"
    confidence: float = 1.0
    bbox: list[float] = Field(description="[x1, y1, x2, y2]")
    source: str | None = None


class CorrectionPayload(BaseModel):
    boxes: list[CorrectionBox] | None = None


class CompareResponse(BaseModel):
    record_id: str
    model_name: str
    base_model: str
    detection_count: int
    avg_conf: float
    max_conf: float
    elapsed_ms: int
    image_url: str
    detections: list[DetectionBox]


class HeatmapCell(BaseModel):
    x: int
    y: int
    value: int


class HeatmapResponse(BaseModel):
    cols: int
    rows: int
    cells: list[HeatmapCell]
    total_boxes: int
    image_count: int


class RecordItem(BaseModel):
    id: str
    media_type: str
    original_name: str
    model_name: str
    detection_count: int
    avg_conf: float
    max_conf: float
    elapsed_ms: int
    frame_count: int | None = None
    source_url: str
    result_url: str
    created_at: str


class PageResponse(BaseModel):
    items: list[RecordItem]
    total: int
    page: int
    page_size: int


class ModelInfo(BaseModel):
    name: str
    path: str
    active: bool
    size_mb: float
    kind: str
    note: str
    accuracy: float | None = None
    scenarios: list[str] = []


class ActiveModelInfo(BaseModel):
    name: str
    path: str
    device: str
    class_names: dict[int, str]
    conf: float
    iou: float
    imgsz: int


class ModelListResponse(BaseModel):
    active: ActiveModelInfo
    available: list[ModelInfo]


class StatsSummary(BaseModel):
    total_detections: int
    total_bicycles: int
    image_count: int
    video_count: int
    avg_confidence: float
    best_confidence: float
    avg_elapsed_ms: float
    today_count: int


class DailyPoint(BaseModel):
    date: str
    count: int
    bicycles: int


class RangeStats(BaseModel):
    start: str
    end: str
    detections: int
    bicycles: int
    images: int
    videos: int
    avg_confidence: float
    avg_elapsed_ms: float


class ConfidenceBin(BaseModel):
    range: str
    count: int


class BucketPoint(BaseModel):
    bucket: str
    count: int


class ModelStat(BaseModel):
    model: str
    count: int
    avg_bicycles: float
    avg_conf: float
    avg_ms: float


class SystemInfo(BaseModel):
    app_version: str
    python_version: str
    torch_version: str
    cuda_available: bool
    device_name: str
    gpu_memory_mb: int | None = None
    model_name: str
    model_device: str
    dataset_images: int
    dataset_boxes: int
    cyclist_images: int = 0
    coco_images: int = 0
    train_images: int = 0
    train_boxes: int = 0
    test_metrics: dict | None = None
    compare_metrics: dict | None = None
    storage_uploads_mb: float
    storage_results_mb: float
    record_count: int
    job_counts: dict[str, int]
