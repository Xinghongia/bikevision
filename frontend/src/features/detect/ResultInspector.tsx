import { useEffect, useRef, useState } from 'react'
import {
  Columns2,
  Copy,
  Crosshair,
  Download,
  Eye,
  EyeOff,
  ImageIcon,
  Layers,
  ListOrdered,
  RotateCcw,
  SlidersHorizontal,
  Tag,
} from 'lucide-react'
import { Button, Empty } from 'antd'
import type { EChartsOption } from 'echarts'
import Chart, { useBaseOption, useChartPalette } from '../../components/Chart'
import Panel from '../../components/Panel'
import { toast } from '../../components/Toast'
import type { DetectionResponse } from '../../types'

interface Props {
  result: DetectionResponse
  originalPreview: string | null
  onReset: () => void
  /** 左上重置按钮的文案；批量检测里用来表示「返回批量结果」 */
  resetLabel?: string
}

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

function tierOf(confidence: number): Tier {
  if (confidence >= 0.7) return 'high'
  if (confidence >= 0.45) return 'mid'
  return 'low'
}

export default function ResultInspector({
  result,
  originalPreview,
  onReset,
  resetLabel = '换一张',
}: Props) {
  const [showBoxes, setShowBoxes] = useState(true)
  const [compareMode, setCompareMode] = useState(false)
  const [splitPos, setSplitPos] = useState(50)
  const [filter, setFilter] = useState<TierKey>('all')
  const [activeBox, setActiveBox] = useState<number | null>(null)
  const [naturalSize, setNaturalSize] = useState<{ w: number; h: number } | null>(null)
  const [rect, setRect] = useState<{ left: number; top: number; width: number; height: number } | null>(null)
  const stageRef = useRef<HTMLDivElement>(null)
  const imgRef = useRef<HTMLImageElement>(null)
  const palette = useChartPalette()
  const base = useBaseOption()

  const boxes = result.detections
  const ranked = boxes
    .map((box, index) => ({ box, index }))
    .sort((a, b) => b.box.confidence - a.box.confidence)
  const visible =
    filter === 'all' ? ranked : ranked.filter((item) => tierOf(item.box.confidence) === filter)

  const measure = () => {
    const img = imgRef.current
    const stage = stageRef.current
    if (!img || !stage) return
    const imageRect = img.getBoundingClientRect()
    const stageRect = stage.getBoundingClientRect()
    setNaturalSize({ w: img.naturalWidth, h: img.naturalHeight })
    setRect({
      left: imageRect.left - stageRect.left,
      top: imageRect.top - stageRect.top,
      width: imageRect.width,
      height: imageRect.height,
    })
  }

  useEffect(() => {
    measure()
    const observer = new ResizeObserver(measure)
    if (stageRef.current) observer.observe(stageRef.current)
    window.addEventListener('resize', measure)
    return () => {
      observer.disconnect()
      window.removeEventListener('resize', measure)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [result.id])

  const sourceUrl = result.source_url
    ? `${result.source_url}?t=${result.created_at}`
    : originalPreview
  const resultUrl = result.image_url ? `${result.image_url}?t=${result.created_at}` : null

  const tierCounts: Record<TierKey, number> = { all: boxes.length, high: 0, mid: 0, low: 0 }
  boxes.forEach((box) => {
    tierCounts[tierOf(box.confidence)] += 1
  })

  const confidenceOption: EChartsOption = (() => {
    const bins = Array.from({ length: 10 }, (_, index) => ({
      range: (index / 10).toFixed(1),
      count: 0,
    }))
    boxes.forEach((box) => {
      bins[Math.min(9, Math.floor(box.confidence * 10))].count += 1
    })
    return {
      ...base,
      legend: { show: false },
      grid: { left: 2, right: 10, top: 10, bottom: 2, containLabel: true },
      xAxis: {
        type: 'category',
        data: bins.map((bin) => bin.range),
        axisLine: { lineStyle: { color: palette.grid } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 9, interval: 1 },
      },
      yAxis: {
        type: 'value',
        minInterval: 1,
        splitLine: { lineStyle: { color: palette.grid, type: 'dashed' } },
        axisLabel: { color: palette.text, fontSize: 9 },
      },
      series: [
        {
          type: 'bar',
          data: bins.map((bin) => bin.count),
          barMaxWidth: 16,
          itemStyle: {
            borderRadius: [3, 3, 0, 0],
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: palette.accent },
                { offset: 1, color: `${palette.accent}33` },
              ],
            },
          },
        },
      ],
    }
  })()

  const copyJson = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(boxes, null, 2))
      toast.success('已复制检测结果 JSON', `${boxes.length} 个检测框`)
    } catch {
      toast.error('复制失败', '浏览器拒绝了剪贴板访问')
    }
  }

  const downloadResult = () => {
    if (!resultUrl) return
    const link = document.createElement('a')
    link.href = resultUrl
    link.download = `detected-${result.original_name}`
    link.click()
  }

  return (
    <div className="detect-layout">
      <div className="detect-main">
        <Panel
          title="检测视图"
          icon={<ImageIcon size={15} />}
          sub={`${result.original_name} · ${boxes.length} 个框`}
            extra={
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                <Button
                  size="small"
                  type={compareMode ? 'primary' : 'default'}
                  icon={<Columns2 size={13} />}
                  disabled={!resultUrl}
                  onClick={() => setCompareMode((prev) => !prev)}
                >
                  对比
                </Button>
                <Button
                  size="small"
                  type={showBoxes ? 'primary' : 'default'}
                  icon={showBoxes ? <Eye size={13} /> : <EyeOff size={13} />}
                  disabled={compareMode}
                  onClick={() => setShowBoxes((prev) => !prev)}
                >
                  框
                </Button>
                <Button size="small" type="text" icon={<Download size={13} />} onClick={downloadResult}>
                  下载
                </Button>
                <Button size="small" type="text" icon={<RotateCcw size={13} />} onClick={onReset}>
                  {resetLabel}
                </Button>
              </div>
            }
          >
            <div className="stage" ref={stageRef}>
              {compareMode && resultUrl ? (
                <div
                  className="compare-stage"
                  onMouseMove={(event) => {
                    if (event.buttons !== 1) return
                    const bounds = event.currentTarget.getBoundingClientRect()
                    setSplitPos(
                      Math.min(100, Math.max(0, ((event.clientX - bounds.left) / bounds.width) * 100)),
                    )
                  }}
                >
                  <img
                    ref={imgRef}
                    src={sourceUrl ?? ''}
                    alt="原图"
                    draggable={false}
                    onLoad={measure}
                  />
                  <img
                    className="compare-overlay"
                    src={resultUrl}
                    alt="检测结果"
                    draggable={false}
                    style={{ clipPath: `inset(0 0 0 ${splitPos}%)` }}
                  />
                  <div className="compare-handle" style={{ left: `${splitPos}%` }}>
                    <span />
                  </div>
                  <input
                    className="compare-range"
                    type="range"
                    min={0}
                    max={100}
                    value={splitPos}
                    aria-label="原图与检测结果对比滑块"
                    onChange={(event) => setSplitPos(Number(event.target.value))}
                  />
                </div>
              ) : (
                sourceUrl && (
                  <img
                    ref={imgRef}
                    src={sourceUrl}
                    alt={result.original_name}
                    draggable={false}
                    onLoad={measure}
                  />
                )
              )}
              {showBoxes && !compareMode &&
              rect &&
              naturalSize &&
              boxes.map((box, index) => {
                const tier = tierOf(box.confidence)
                if (filter !== 'all' && tier !== filter) return null
                const scaleX = rect.width / naturalSize.w
                const scaleY = rect.height / naturalSize.h
                const [x1, y1, x2, y2] = box.bbox
                return (
                  <div
                    key={`${box.bbox.join('-')}-${index}`}
                    className={`detect-box tier-${tier}${activeBox === index ? ' active' : ''}`}
                    style={{
                      left: rect.left + x1 * scaleX,
                      top: rect.top + y1 * scaleY,
                      width: (x2 - x1) * scaleX,
                      height: (y2 - y1) * scaleY,
                    }}
                  >
                    <span className="detect-box-label">
                      #{index + 1} {(box.confidence * 100).toFixed(1)}%
                    </span>
                  </div>
                )
              })}
          </div>
        </Panel>

        <Panel
          title="逐框明细"
          icon={<ListOrdered size={15} />}
          sub={`${visible.length} / ${boxes.length}`}
          extra={
            <Button size="small" type="text" icon={<Copy size={13} />} onClick={() => void copyJson()}>
              复制 JSON
            </Button>
          }
        >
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

          {visible.length === 0 ? (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description={
                <span style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>
                  这个筛选下没有检测框
                </span>
              }
              style={{ margin: '20px 0' }}
            />
          ) : (
            <div className="box-table">
              <div className="box-row head">
                <span>#</span>
                <span>等级</span>
                <span>置信度</span>
                <span>坐标 x1, y1, x2, y2</span>
                <span>尺寸</span>
              </div>
              {visible.map(({ box, index }) => {
                const tier = tierOf(box.confidence)
                const [x1, y1, x2, y2] = box.bbox
                return (
                  <div
                    key={`${box.bbox.join('-')}-${index}`}
                    className={`box-row${activeBox === index ? ' active' : ''}`}
                    onMouseEnter={() => setActiveBox(index)}
                    onMouseLeave={() => setActiveBox(null)}
                  >
                    <span className="mono">{String(index + 1).padStart(2, '0')}</span>
                    <span>
                      <span className={`tag-chip ${TIER_TONE[tier]}`}>{TIER_LABEL[tier]}</span>
                    </span>
                    <span className="mono" style={{ color: 'var(--accent)' }}>
                      {(box.confidence * 100).toFixed(1)}%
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
          )}
        </Panel>
      </div>

      <aside className="detect-side">
        <Panel title="关键指标" icon={<Crosshair size={15} />}>
          <div className="kpi-list">
            <div className="kpi-row">
              <span className="kpi-label">检出数量</span>
              <span className="kpi-value" style={{ color: 'var(--accent)' }}>
                {result.detection_count}
              </span>
            </div>
            <div className="kpi-row">
              <span className="kpi-label">平均置信度</span>
              <span className="kpi-value">{(result.avg_conf * 100).toFixed(1)}%</span>
            </div>
            <div className="kpi-row">
              <span className="kpi-label">最高置信度</span>
              <span className="kpi-value">{(result.max_conf * 100).toFixed(1)}%</span>
            </div>
            <div className="kpi-row">
              <span className="kpi-label">推理耗时</span>
              <span className="kpi-value">{result.elapsed_ms} ms</span>
            </div>
            <div className="kpi-row">
              <span className="kpi-label">图像尺寸</span>
              <span className="kpi-value" style={{ fontSize: 12 }}>
                {naturalSize ? `${naturalSize.w} × ${naturalSize.h}` : '—'}
              </span>
            </div>
          </div>
        </Panel>

        <Panel title="置信度分布" icon={<SlidersHorizontal size={15} />} sub="本图">
          <Chart option={confidenceOption} height={160} />
        </Panel>

        <Panel title="记录" icon={<Tag size={15} />}>
          <div className="info-list">
            <div className="info-row">
              <span className="info-key">
                <Layers size={12} />
                模型
              </span>
              <span className="tag-chip accent">{result.model_name}</span>
            </div>
            <div className="info-row">
              <span className="info-key">记录 ID</span>
              <span className="info-value" style={{ fontSize: 10.5 }}>
                {result.id.slice(0, 12)}…
              </span>
            </div>
            <div className="info-row">
              <span className="info-key">时间</span>
              <span className="info-value">{result.created_at.replace('T', ' ')}</span>
            </div>
            <div className="info-row">
              <span className="info-key">已入库</span>
              <span className="tag-chip accent">是</span>
            </div>
          </div>
        </Panel>
      </aside>
    </div>
  )
}
