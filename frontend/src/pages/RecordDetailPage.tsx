import {
  ArrowLeft,
  Columns2,
  Copy,
  Crosshair,
  Download,
  Film,
  ImageIcon,
  Layers,
  ListOrdered,
  Pencil,
  RotateCcw,
  Save,
  Tag,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Button, Select, Spin } from 'antd'
import dayjs from 'dayjs'
import { Link, useParams } from 'react-router-dom'
import Lightbox from 'yet-another-react-lightbox'
import Zoom from 'yet-another-react-lightbox/plugins/zoom'
import 'yet-another-react-lightbox/styles.css'
import {
  compareRecord,
  getErrorMessage,
  getModels,
  getRecord,
  saveCorrections,
} from '../api/client'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import BoxEditor from '../features/history/BoxEditor'
import type { RecordDetailData } from '../features/history/RecordDetail'
import type { CompareResult, CorrectionBox, ModelInfo } from '../types'

type TierKey = 'all' | 'high' | 'mid' | 'low'
type Tier = 'high' | 'mid' | 'low'

const TIER_FILTERS: { key: TierKey; label: string }[] = [
  { key: 'all', label: '全部' },
  { key: 'high', label: '高 ≥70%' },
  { key: 'mid', label: '中 45–70%' },
  { key: 'low', label: '低 <45%' },
]

const TIER_LABEL: Record<Tier, string> = { high: '高', mid: '中', low: '低' }
const TIER_TONE: Record<Tier, string> = { high: 'accent', mid: 'amber', low: 'rose' }

const MAX_ROWS = 200

function tierOf(confidence: number): Tier {
  if (confidence >= 0.7) return 'high'
  if (confidence >= 0.45) return 'mid'
  return 'low'
}

export default function RecordDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [detail, setDetail] = useState<RecordDetailData | null>(null)
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<TierKey>('all')
  const [zoomOpen, setZoomOpen] = useState(false)
  const [editMode, setEditMode] = useState(false)
  const [editBoxes, setEditBoxes] = useState<CorrectionBox[]>([])
  const [saving, setSaving] = useState(false)
  const [models, setModels] = useState<ModelInfo[]>([])
  const [compareModel, setCompareModel] = useState<string | undefined>(undefined)
  const [comparing, setComparing] = useState(false)
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null)
  const [natural, setNatural] = useState<{ w: number; h: number } | null>(null)

  useEffect(() => {
    if (!id) return
    setLoading(true)
    setDetail(null)
    setFilter('all')
    setEditMode(false)
    setEditBoxes([])
    setCompareResult(null)
    void getRecord(id)
      .then((data) => setDetail(data))
      .catch((error) => toast.error('加载详情失败', getErrorMessage(error)))
      .finally(() => setLoading(false))
  }, [id])

  useEffect(() => {
    void getModels()
      .then((result) => setModels(result.available))
      .catch(() => setModels([]))
  }, [])

  useEffect(() => {
    if (!detail || models.length === 0) return
    setCompareModel((current) => {
      if (current && models.some((model) => model.name === current)) return current
      return (
        models.find((model) => model.name !== detail.model_name)?.name ?? models[0]?.name
      )
    })
  }, [detail, models])

  const isVideo = detail?.media_type === 'video'
  const effectiveBoxes: CorrectionBox[] = useMemo(() => {
    if (!detail) return []
    const boxes = detail.corrected_boxes ?? detail.detections
    return boxes.map((box) => ({
      ...box,
      bbox: box.bbox as number[],
    }))
  }, [detail])

  const ranked = useMemo(
    () =>
      effectiveBoxes
        .map((box, index) => ({ box, index }))
        .sort((a, b) => Number(b.box.confidence ?? 0) - Number(a.box.confidence ?? 0)),
    [effectiveBoxes],
  )

  const visible =
    filter === 'all'
      ? ranked
      : ranked.filter((item) => tierOf(Number(item.box.confidence ?? 0)) === filter)
  const tierCounts: Record<TierKey, number> = { all: ranked.length, high: 0, mid: 0, low: 0 }
  ranked.forEach(({ box }) => {
    tierCounts[tierOf(Number(box.confidence ?? 0))] += 1
  })
  const shown = visible.slice(0, MAX_ROWS)

  const startEdit = () => {
    setEditBoxes(effectiveBoxes.map((box) => ({ ...box, bbox: [...box.bbox] })))
    setEditMode(true)
  }

  const cancelEdit = () => {
    setEditMode(false)
    setEditBoxes([])
  }

  const saveEdits = async () => {
    if (!detail) return
    setSaving(true)
    try {
      const updated = await saveCorrections(
        detail.id,
        editBoxes.map((box) => ({
          class_id: box.class_id ?? 0,
          class_name: box.class_name ?? 'bicycle',
          confidence: box.confidence ?? 1,
          bbox: box.bbox,
          source: box.source ?? 'model',
        })),
      )
      setDetail(updated as RecordDetailData)
      setEditMode(false)
      setEditBoxes([])
      toast.success('修正已保存', `当前生效 ${editBoxes.length} 个框，可在「数据集」页导出`)
    } catch (error) {
      toast.error('保存失败', getErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  const resetCorrections = async () => {
    if (!detail) return
    setSaving(true)
    try {
      const updated = await saveCorrections(detail.id, null)
      setDetail(updated as RecordDetailData)
      toast.info('已恢复原始检测结果')
    } catch (error) {
      toast.error('恢复失败', getErrorMessage(error))
    } finally {
      setSaving(false)
    }
  }

  const exportJson = () => {
    if (!detail) return
    const blob = new Blob([JSON.stringify(effectiveBoxes, null, 2)], {
      type: 'application/json',
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `record-${detail.id.slice(0, 8)}-boxes.json`
    link.click()
    URL.revokeObjectURL(url)
    toast.success('已导出 JSON', `${effectiveBoxes.length} 个框`)
  }

  const runCompare = async () => {
    if (!detail || !compareModel) return
    setComparing(true)
    try {
      const result = await compareRecord(detail.id, compareModel)
      setCompareResult(result)
      toast.success('对比完成', `${result.model_name} 检出 ${result.detection_count} 个目标`)
    } catch (error) {
      toast.error('对比失败', getErrorMessage(error))
    } finally {
      setComparing(false)
    }
  }

  const displayCount = detail
    ? isVideo
      ? detail.detection_count
      : effectiveBoxes.length
    : 0

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Record Detail"
        title={
          <>
            单条检测<em>记录</em>
          </>
        }
        desc={
          detail
            ? `${detail.original_name} · ${dayjs(detail.created_at).format('YYYY-MM-DD HH:mm:ss')}`
            : '查看单条检测记录的结果、指标与逐框明细。'
        }
        actions={
          <>
            <Link to="/history">
              <Button icon={<ArrowLeft size={14} />}>返回历史记录</Button>
            </Link>
            {detail && (
              <Button icon={<Download size={14} />} href={detail.result_url} download>
                下载结果
              </Button>
            )}
          </>
        }
      />

      {loading ? (
        <div style={{ display: 'grid', placeItems: 'center', padding: 120 }}>
          <Spin />
        </div>
      ) : !detail ? (
        <Panel>
          <div className="empty-state">
            <div className="empty-state-title">没有找到这条记录</div>
            <div className="empty-state-desc">记录可能已被删除，或者链接里的 ID 不正确。</div>
          </div>
        </Panel>
      ) : (
        <div className="detect-layout">
          <div className="detect-main">
            <Panel
              title="检测结果"
              icon={isVideo ? <Film size={15} /> : <ImageIcon size={15} />}
              sub={`${detail.original_name} · ${isVideo ? '视频' : '图片'}${
                detail.corrected_boxes ? ' · 已人工修正' : ''
              }`}
              extra={
                !isVideo && !editMode ? (
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    <Button size="small" icon={<Pencil size={13} />} onClick={startEdit}>
                      纠错
                    </Button>
                    {detail.corrected_boxes && (
                      <Button
                        size="small"
                        icon={<RotateCcw size={13} />}
                        loading={saving}
                        onClick={() => void resetCorrections()}
                      >
                        恢复原始
                      </Button>
                    )}
                    <Button size="small" icon={<Copy size={13} />} onClick={exportJson}>
                      导出 JSON
                    </Button>
                  </div>
                ) : undefined
              }
            >
              {editMode && !isVideo ? (
                <>
                  <div className="detail-toolbar">
                    <span className="hint-text">
                      点击框删除误检 · 在空白处按住拖动补画漏检（手动框为青色，共 {editBoxes.length} 个框）
                    </span>
                    <div className="detail-toolbar-actions">
                      <Button size="small" onClick={cancelEdit} disabled={saving}>
                        取消
                      </Button>
                      <Button
                        size="small"
                        type="primary"
                        icon={<Save size={13} />}
                        loading={saving}
                        onClick={() => void saveEdits()}
                      >
                        保存修正
                      </Button>
                    </div>
                  </div>
                  <BoxEditor
                    imageUrl={detail.source_url}
                    boxes={editBoxes}
                    onChange={setEditBoxes}
                  />
                </>
              ) : isVideo ? (
                <div className="media-frame">
                  <video src={detail.result_url} controls />
                  <span className="corner tl" />
                  <span className="corner tr" />
                  <span className="corner bl" />
                  <span className="corner br" />
                </div>
              ) : (
                <div className="stage">
                  <button
                    type="button"
                    className="stage-zoom"
                    title="点击放大查看"
                    aria-label="放大查看结果图"
                    onClick={() => setZoomOpen(true)}
                  >
                    <img
                      src={detail.result_url}
                      alt={detail.original_name}
                      onLoad={(event) =>
                        setNatural({
                          w: event.currentTarget.naturalWidth,
                          h: event.currentTarget.naturalHeight,
                        })
                      }
                    />
                    {detail.corrected_boxes && natural && (
                      <span className="stage-box-layer" aria-hidden>
                        {effectiveBoxes.map((box, index) => {
                          const [x1, y1, x2, y2] = box.bbox
                          return (
                            <span
                              key={`${box.bbox.join('-')}-${index}`}
                              className={`stage-box${box.source === 'manual' ? ' manual' : ''}`}
                              style={{
                                left: `${(x1 / natural.w) * 100}%`,
                                top: `${(y1 / natural.h) * 100}%`,
                                width: `${((x2 - x1) / natural.w) * 100}%`,
                                height: `${((y2 - y1) / natural.h) * 100}%`,
                              }}
                            >
                              <span className="stage-box-label">
                                {box.source === 'manual'
                                  ? '手动'
                                  : `${box.class_name ?? 'bicycle'} ${(Number(box.confidence ?? 1) * 100).toFixed(0)}%`}
                              </span>
                            </span>
                          )
                        })}
                      </span>
                    )}
                  </button>
                </div>
              )}
            </Panel>

            <Panel
              title="逐框明细"
              icon={<ListOrdered size={15} />}
              sub={`${visible.length} / ${ranked.length}${detail.corrected_boxes ? ' · 修正后' : ''}`}
            >
              {ranked.length === 0 ? (
                <div className="empty-state" style={{ padding: '28px 20px' }}>
                  <div className="empty-state-title">没有检测到目标</div>
                  <div className="empty-state-desc">
                    这条记录生效的框为 0 个，可以点「纠错」手动补框，或在检测工作台降低阈值后重新检测。
                  </div>
                </div>
              ) : (
                <>
                  <div className="box-filters">
                    {TIER_FILTERS.map((item) => (
                      <button
                        key={item.key}
                        type="button"
                        className={`filter-chip${filter === item.key ? ' active' : ''}`}
                        onClick={() => setFilter(item.key)}
                      >
                        {item.label}
                        <span className="filter-count">{tierCounts[item.key]}</span>
                      </button>
                    ))}
                  </div>
                  <div className="box-table">
                    <div className="box-row head">
                      <span>#</span>
                      <span>等级</span>
                      <span>置信度</span>
                      <span>坐标 x1, y1, x2, y2</span>
                      <span>尺寸</span>
                    </div>
                    {shown.map(({ box, index }, rank) => {
                      const confidence = Number(box.confidence ?? 0)
                      const tier = tierOf(confidence)
                      const [x1, y1, x2, y2] = box.bbox as number[]
                      return (
                        <div className="box-row" key={`${box.bbox.join('-')}-${index}`}>
                          <span className="mono">{String(rank + 1).padStart(2, '0')}</span>
                          <span>
                            <span className={`tag-chip ${TIER_TONE[tier]}`}>
                              {box.source === 'manual' ? '手动' : TIER_LABEL[tier]}
                            </span>
                          </span>
                          <span className="mono" style={{ color: 'var(--accent)' }}>
                            {box.source === 'manual' ? '—' : `${(confidence * 100).toFixed(1)}%`}
                          </span>
                          <span className="box-coords">
                            {x1.toFixed(0)}, {y1.toFixed(0)}, {x2.toFixed(0)}, {y2.toFixed(0)}
                          </span>
                          <span className="mono">
                            {Math.round(x2 - x1)}×{Math.round(y2 - y1)}
                          </span>
                        </div>
                      )
                    })}
                  </div>
                  {visible.length > MAX_ROWS && (
                    <div className="box-more-hint">
                      共 {visible.length} 个框，这里仅展示置信度最高的前 {MAX_ROWS} 个
                    </div>
                  )}
                  {isVideo && (
                    <div className="box-more-hint">视频的检测框是跨帧抽样结果，不代表逐帧完整列表</div>
                  )}
                </>
              )}
            </Panel>

            <Panel
              title="同图多模型对比"
              icon={<Columns2 size={15} />}
              sub="用其他模型复跑同一张原图 · 不写入历史"
              extra={
                <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                  <Select
                    size="small"
                    style={{ width: 200 }}
                    placeholder="选择对照模型"
                    value={compareModel}
                    disabled={isVideo || models.length === 0}
                    onChange={(value) => setCompareModel(value)}
                    options={models.map((model) => ({ value: model.name, label: model.name }))}
                  />
                  <Button
                    size="small"
                    type="primary"
                    loading={comparing}
                    disabled={isVideo || !compareModel}
                    onClick={() => void runCompare()}
                  >
                    复跑对比
                  </Button>
                </div>
              }
            >
              {isVideo ? (
                <div className="nodata-hint" style={{ height: 120 }}>
                  视频记录暂不支持同图多模型对比
                </div>
              ) : compareResult ? (
                <div className="compare-models">
                  <div className="compare-col">
                    <div className="compare-col-head">
                      <span className="tag-chip accent">{detail.model_name}</span>
                      <span className="hint-text">原记录</span>
                    </div>
                    <div className="compare-media">
                      <img src={detail.result_url} alt="原模型结果" />
                    </div>
                    <div className="compare-metrics">
                      <span>
                        检出 <b>{detail.detection_count}</b>
                      </span>
                      <span>
                        平均置信度 <b>{(detail.avg_conf * 100).toFixed(1)}%</b>
                      </span>
                      <span>
                        耗时 <b>{detail.elapsed_ms} ms</b>
                      </span>
                    </div>
                  </div>
                  <div className="compare-col">
                    <div className="compare-col-head">
                      <span className="tag-chip cyan">{compareResult.model_name}</span>
                      <span className="hint-text">对照模型</span>
                    </div>
                    <div className="compare-media">
                      <img
                        src={`${compareResult.image_url}?t=${compareResult.elapsed_ms}`}
                        alt="对照模型结果"
                      />
                    </div>
                    <div className="compare-metrics">
                      <span>
                        检出 <b>{compareResult.detection_count}</b>
                      </span>
                      <span>
                        平均置信度 <b>{(compareResult.avg_conf * 100).toFixed(1)}%</b>
                      </span>
                      <span>
                        耗时 <b>{compareResult.elapsed_ms} ms</b>
                      </span>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="nodata-hint" style={{ height: 140 }}>
                  {models.length > 0
                    ? '选一个对照模型，点「复跑对比」查看同一张原图在两个模型下的结果'
                    : '没有可用的模型权重'}
                </div>
              )}
            </Panel>
          </div>

          <aside className="detect-side">
            <Panel title="关键指标" icon={<Crosshair size={15} />}>
              <div className="kpi-list">
                <div className="kpi-row">
                  <span className="kpi-label">检出数量</span>
                  <span className="kpi-value" style={{ color: 'var(--accent)' }}>
                    {displayCount}
                  </span>
                </div>
                <div className="kpi-row">
                  <span className="kpi-label">平均置信度</span>
                  <span className="kpi-value">{(detail.avg_conf * 100).toFixed(1)}%</span>
                </div>
                <div className="kpi-row">
                  <span className="kpi-label">最高置信度</span>
                  <span className="kpi-value">{(detail.max_conf * 100).toFixed(1)}%</span>
                </div>
                <div className="kpi-row">
                  <span className="kpi-label">推理耗时</span>
                  <span className="kpi-value">{detail.elapsed_ms} ms</span>
                </div>
                {detail.frame_count ? (
                  <div className="kpi-row">
                    <span className="kpi-label">视频帧数</span>
                    <span className="kpi-value">{detail.frame_count} 帧</span>
                  </div>
                ) : null}
              </div>
            </Panel>

            <Panel title="记录信息" icon={<Tag size={15} />}>
              <div className="info-list">
                <div className="info-row">
                  <span className="info-key">
                    <Layers size={12} />
                    检测模型
                  </span>
                  <span className="tag-chip accent">{detail.model_name}</span>
                </div>
                <div className="info-row">
                  <span className="info-key">媒体类型</span>
                  <span className="tag-chip">{isVideo ? '视频' : '图片'}</span>
                </div>
                <div className="info-row">
                  <span className="info-key">检测时间</span>
                  <span className="info-value">
                    {dayjs(detail.created_at).format('YYYY-MM-DD HH:mm:ss')}
                  </span>
                </div>
                {detail.corrected_at ? (
                  <div className="info-row">
                    <span className="info-key">人工修正</span>
                    <span className="info-value">
                      {dayjs(detail.corrected_at).format('YYYY-MM-DD HH:mm:ss')}
                    </span>
                  </div>
                ) : null}
                <div className="info-row">
                  <span className="info-key">记录 ID</span>
                  <span className="info-value" style={{ fontSize: 10.5 }}>
                    {detail.id}
                  </span>
                </div>
                <div className="info-row">
                  <span className="info-key">原始文件</span>
                  <a className="info-value" href={detail.source_url} target="_blank" rel="noreferrer">
                    查看 / 下载
                  </a>
                </div>
                <div className="info-row">
                  <span className="info-key">结果文件</span>
                  <a className="info-value" href={detail.result_url} download>
                    下载
                  </a>
                </div>
              </div>
            </Panel>
          </aside>
        </div>
      )}

      <Lightbox
        open={zoomOpen}
        close={() => setZoomOpen(false)}
        slides={detail ? [{ src: detail.result_url, title: detail.original_name }] : []}
        plugins={[Zoom]}
        zoom={{ maxZoomPixelRatio: 3 }}
      />
    </div>
  )
}
