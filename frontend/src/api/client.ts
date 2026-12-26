import axios from 'axios'

/** 统一从后端 detail 或异常里提取可读错误消息。 */
export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string' && detail) return detail
    if (error.code === 'ECONNABORTED') return '请求超时，请稍后再试'
    if (!error.response) return '无法连接后端服务'
    return `请求失败（HTTP ${error.response.status}）`
  }
  if (error instanceof Error && error.message) return error.message
  return '未知错误'
}

import type {
  BatchResponse,
  BucketPoint,
  CompareResult,
  ConfidenceBin,
  CorrectionBox,
  DailyPoint,
  DatasetSummary,
  DetectionBox,
  DetectionResponse,
  EvaluationData,
  FrameResponse,
  HeatmapResponse,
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

// 可选 API Key：公网部署时后端开启 YOLO_APP_API_KEY 后，前端需要带上它。
// 访问一次 `/?api_key=xxx` 即可存进浏览器，之后的请求和导出链接都会自动携带。
const API_KEY_STORAGE = 'bikevision_api_key'

export function getApiKey(): string {
  try {
    return localStorage.getItem(API_KEY_STORAGE) ?? ''
  } catch {
    return ''
  }
}

export function rememberApiKeyFromUrl(): void {
  try {
    const url = new URL(window.location.href)
    const key = url.searchParams.get('api_key')
    if (!key) return
    localStorage.setItem(API_KEY_STORAGE, key)
    url.searchParams.delete('api_key')
    window.history.replaceState(null, '', url.toString())
  } catch {
    /* 无 localStorage 权限时忽略 */
  }
}

function withApiKey(url: string): string {
  const key = getApiKey()
  if (!key) return url
  return `${url}${url.includes('?') ? '&' : '?'}api_key=${encodeURIComponent(key)}`
}

api.interceptors.request.use((config) => {
  const key = getApiKey()
  if (key) config.headers.set('X-API-Key', key)
  return config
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
  options: { conf?: number; classes?: string[]; onUploadProgress?: (percent: number) => void } = {},
): Promise<DetectionResponse> {
  const form = new FormData()
  form.append('file', file)
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  if (options.classes && options.classes.length > 0) {
    form.append('classes', options.classes.join(','))
  }
  const { data } = await api.post<DetectionResponse>('/detect/image', form, {
    onUploadProgress: uploadProgress(options.onUploadProgress),
  })
  return data
}

export async function detectBatch(
  files: File[],
  options: { conf?: number; classes?: string[]; onUploadProgress?: (percent: number) => void } = {},
): Promise<BatchResponse> {
  const form = new FormData()
  files.forEach((file) => form.append('files', file))
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  if (options.classes && options.classes.length > 0) {
    form.append('classes', options.classes.join(','))
  }
  const { data } = await api.post<BatchResponse>('/detect/batch', form, {
    onUploadProgress: uploadProgress(options.onUploadProgress),
  })
  return data
}

export async function detectVideo(
  file: File,
  options: {
    conf?: number
    classes?: string[]
    track?: boolean
    lineY?: number
    onUploadProgress?: (percent: number) => void
  } = {},
): Promise<JobResponse> {
  const form = new FormData()
  form.append('file', file)
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  if (options.classes && options.classes.length > 0) {
    form.append('classes', options.classes.join(','))
  }
  if (options.track) {
    form.append('track', 'true')
    if (options.lineY !== undefined) form.append('line_y', String(options.lineY))
  }
  const { data } = await api.post<JobResponse>('/detect/video', form, {
    onUploadProgress: uploadProgress(options.onUploadProgress),
  })
  return data
}

export async function detectFrame(
  blob: Blob,
  options: { conf?: number; classes?: string[] } = {},
): Promise<FrameResponse> {
  const form = new FormData()
  form.append('file', blob, 'frame.jpg')
  if (options.conf !== undefined) form.append('conf', String(options.conf))
  if (options.classes && options.classes.length > 0) {
    form.append('classes', options.classes.join(','))
  }
  const { data } = await api.post<FrameResponse>('/detect/frame', form)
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

export async function saveCorrections(
  id: string,
  boxes: CorrectionBox[] | null,
): Promise<RecordItem & { detections: DetectionBox[]; corrected_boxes: CorrectionBox[] | null; corrected_at: string | null }> {
  const { data } = await api.put(`/records/${id}/corrections`, { boxes })
  return data
}

export async function compareRecord(id: string, model: string): Promise<CompareResult> {
  const { data } = await api.post<CompareResult>(`/records/${id}/compare`, { model })
  return data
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

export async function listJobs(limit = 10): Promise<JobResponse[]> {
  const { data } = await api.get<JobResponse[]>('/detect/jobs', { params: { limit } })
  return data
}

export interface RecordExportParams {
  mediaType?: 'image' | 'video'
  keyword?: string
  modelName?: string
  sortBy?: string
  order?: 'asc' | 'desc'
  ids?: string[]
}

export function exportRecordsUrl(params: RecordExportParams = {}): string {
  const search = new URLSearchParams()
  if (params.mediaType) search.set('media_type', params.mediaType)
  if (params.keyword) search.set('keyword', params.keyword)
  if (params.modelName) search.set('model_name', params.modelName)
  if (params.sortBy) search.set('sort_by', params.sortBy)
  if (params.order) search.set('order', params.order)
  if (params.ids && params.ids.length > 0) search.set('ids', params.ids.join(','))
  const query = search.toString()
  return withApiKey(query ? `/api/records/export?${query}` : '/api/records/export')
}

export async function getSummary(): Promise<StatsSummary> {
  const { data } = await api.get<StatsSummary>('/stats/summary')
  return data
}

export interface StatsRangeParams {
  days?: number
  start?: string
  end?: string
  all?: boolean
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

export async function getHeatmap(options: StatsRangeParams = {}): Promise<HeatmapResponse> {
  const { data } = await api.get<HeatmapResponse>('/stats/heatmap', { params: options })
  return data
}

export async function getEvaluation(): Promise<EvaluationData> {
  const { data } = await api.get<EvaluationData>('/models/evaluation')
  return data
}

export async function getDatasetSummary(): Promise<DatasetSummary> {
  const { data } = await api.get<DatasetSummary>('/dataset/summary')
  return data
}

export function datasetExportUrl(onlyCorrected = false): string {
  return withApiKey(
    onlyCorrected ? '/api/dataset/export?only_corrected=true' : '/api/dataset/export',
  )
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
