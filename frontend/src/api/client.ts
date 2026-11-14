import axios from 'axios'
import type {
  BatchResponse,
  BucketPoint,
  ConfidenceBin,
  DailyPoint,
  DetectionBox,
  DetectionResponse,
  JobResponse,
  ModelListResponse,
  ModelStat,
  PageResponse,
  RangeStats,
  RecordItem,
  StatsSummary,
  SystemInfo,
} from '../types'

const api = axios.create({
  baseURL: '/api',
  timeout: 180_000,
})

function uploadProgress(onPercent?: (percent: number) => void) {
  return (event: { loaded: number; total?: number }) => {
    if (onPercent && event.total) {
      onPercent(Math.round((event.loaded / event.total) * 100))
    }
  }
}

export async function detectImage(
  file: File,
  options: { conf?: number; onUploadProgress?: (percent: number) => void } = {},
): Promise<DetectionResponse> {
  const form = new FormData()
  form.append('file', file)
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  const { data } = await api.post<DetectionResponse>('/detect/image', form, {
    onUploadProgress: uploadProgress(options.onUploadProgress),
  })
  return data
}

export async function detectBatch(
  files: File[],
  options: { conf?: number; onUploadProgress?: (percent: number) => void } = {},
): Promise<BatchResponse> {
  const form = new FormData()
  files.forEach((file) => form.append('files', file))
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  const { data } = await api.post<BatchResponse>('/detect/batch', form, {
    onUploadProgress: uploadProgress(options.onUploadProgress),
  })
  return data
}

export async function detectVideo(
  file: File,
  options: { conf?: number; onUploadProgress?: (percent: number) => void } = {},
): Promise<JobResponse> {
  const form = new FormData()
  form.append('file', file)
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  const { data } = await api.post<JobResponse>('/detect/video', form, {
    onUploadProgress: uploadProgress(options.onUploadProgress),
  })
  return data
}

export async function getJob(jobId: string): Promise<JobResponse> {
  const { data } = await api.get<JobResponse>(`/detect/jobs/${jobId}`)
  return data
}

export async function cancelJob(jobId: string): Promise<JobResponse> {
  const { data } = await api.post<JobResponse>(`/detect/jobs/${jobId}/cancel`)
  return data
}

export async function listRecords(params: {
  page: number
  pageSize: number
  mediaType?: 'image' | 'video'
  keyword?: string
  modelName?: string
  sortBy?: string
  order?: 'asc' | 'desc'
}): Promise<PageResponse> {
  const { data } = await api.get<PageResponse>('/records', {
    params: {
      page: params.page,
      page_size: params.pageSize,
      media_type: params.mediaType,
      keyword: params.keyword || undefined,
      model_name: params.modelName || undefined,
      sort_by: params.sortBy,
      order: params.order,
    },
  })
  return data
}

export async function getRecordFilters(): Promise<{ models: string[] }> {
  const { data } = await api.get<{ models: string[] }>('/records/filters')
  return data
}

export async function getRecord(
  id: string,
): Promise<RecordItem & { detections: DetectionBox[] }> {
  const { data } = await api.get<RecordItem & { detections: DetectionBox[] }>(`/records/${id}`)
  return data
}

export async function deleteRecord(id: string): Promise<void> {
  await api.delete(`/records/${id}`)
}

export async function bulkDeleteRecords(
  ids: string[],
): Promise<{ deleted: number; ids: string[] }> {
  const { data } = await api.post<{ deleted: number; ids: string[] }>(
    '/records/bulk-delete',
    { ids },
  )
  return data
}

export function exportRecordsUrl(): string {
  return '/api/records/export'
}

export async function getSummary(): Promise<StatsSummary> {
  const { data } = await api.get<StatsSummary>('/stats/summary')
  return data
}

export interface StatsRangeParams {
  days?: number
  start?: string
  end?: string
}

export async function getDaily(options: StatsRangeParams = {}): Promise<DailyPoint[]> {
  const { data } = await api.get<DailyPoint[]>('/stats/daily', { params: options })
  return data
}

export async function getStatsRange(options: StatsRangeParams): Promise<RangeStats> {
  const { data } = await api.get<RangeStats>('/stats/range', { params: options })
  return data
}

export async function getConfidence(options: StatsRangeParams = {}): Promise<ConfidenceBin[]> {
  const { data } = await api.get<ConfidenceBin[]>('/stats/confidence', { params: options })
  return data
}

export async function getPerImage(options: StatsRangeParams = {}): Promise<BucketPoint[]> {
  const { data } = await api.get<BucketPoint[]>('/stats/per-image', { params: options })
  return data
}

export async function getModelStats(options: StatsRangeParams = {}): Promise<ModelStat[]> {
  const { data } = await api.get<ModelStat[]>('/stats/models', { params: options })
  return data
}

export async function getModels(): Promise<ModelListResponse> {
  const { data } = await api.get<ModelListResponse>('/models')
  return data
}

export async function activateModel(name: string): Promise<void> {
  await api.post(`/models/${name}/activate`)
}

export async function updateConf(conf: number | null): Promise<number> {
  const { data } = await api.post<{ conf: number }>('/models/conf', { conf })
  return data.conf
}

export async function getSystemInfo(): Promise<SystemInfo> {
  const { data } = await api.get<SystemInfo>('/system')
  return data
}

export async function getHealth(): Promise<{ status: string; version: string }> {
  const { data } = await api.get<{ status: string; version: string }>('/health')
  return data
}
