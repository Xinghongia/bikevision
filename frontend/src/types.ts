export interface DetectionBox {
  class_id: number
  class_name: string
  confidence: number
  bbox: number[]
}

export interface DetectionResponse {
  id: string
  media_type: 'image' | 'video'
  original_name: string
  model_name: string
  detection_count: number
  avg_conf: number
  max_conf: number
  elapsed_ms: number
  image_url: string | null
  source_url: string | null
  detections: DetectionBox[]
  created_at: string
}

export interface BatchItem {
  id: string
  original_name: string
  model_name: string
  detection_count: number
  avg_conf: number
  max_conf: number
  elapsed_ms: number
  image_url: string | null
  source_url: string | null
  detections: DetectionBox[]
  created_at: string
}

export interface BatchResponse {
  total: number
  total_bicycles: number
  elapsed_ms: number
  items: BatchItem[]
}

export type JobStatus = 'queued' | 'running' | 'done' | 'failed' | 'cancelled'

export interface JobResponse {
  id: string
  status: JobStatus
  progress: number | null
  total_frames: number | null
  processed_frames: number
  error: string | null
  result_url: string | null
  detection_id: string | null
  created_at: string
}

export interface RecordItem {
  id: string
  media_type: 'image' | 'video'
  original_name: string
  model_name: string
  detection_count: number
  avg_conf: number
  max_conf: number
  elapsed_ms: number
  frame_count: number | null
  source_url: string
  result_url: string
  created_at: string
}

export interface PageResponse {
  items: RecordItem[]
  total: number
  page: number
  page_size: number
}

export interface StatsSummary {
  total_detections: number
  total_bicycles: number
  image_count: number
  video_count: number
  avg_confidence: number
  best_confidence: number
  avg_elapsed_ms: number
  today_count: number
}

export interface DailyPoint {
  date: string
  count: number
  bicycles: number
}

export interface RangeStats {
  start: string
  end: string
  detections: number
  bicycles: number
  images: number
  videos: number
  avg_confidence: number
  avg_elapsed_ms: number
}

export interface ConfidenceBin {
  range: string
  count: number
}

export interface BucketPoint {
  bucket: string
  count: number
}

export interface ModelStat {
  model: string
  count: number
  avg_bicycles: number
  avg_conf: number
  avg_ms: number
}

export interface ModelInfo {
  name: string
  path: string
  active: boolean
  size_mb: number
  kind: string
  note: string
  accuracy: number | null
  scenarios: string[]
}

export interface ModelListResponse {
  active: {
    name: string
    path: string
    device: string
    class_names: Record<string, string>
    conf: number
    iou: number
    imgsz: number
  }
  available: ModelInfo[]
}

export interface SystemInfo {
  app_version: string
  python_version: string
  torch_version: string
  cuda_available: boolean
  device_name: string
  gpu_memory_mb: number | null
  model_name: string
  model_device: string
  dataset_images: number
  dataset_boxes: number
  cyclist_images: number
  coco_images: number
  train_images: number
  train_boxes: number
  test_metrics: Record<string, number> | null
  compare_metrics: {
    baseline?: Record<string, number | string>
    finetuned?: Record<string, number | string>
  } | null
  storage_uploads_mb: number
  storage_results_mb: number
  record_count: number
  job_counts: Record<string, number>
}
