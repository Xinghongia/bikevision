import {
  ChartColumn,
  Cpu,
  Gauge,
  Images,
  ScanLine,
  Target,
  TrendingUp,
  Zap,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { DatePicker, Spin } from 'antd'
import dayjs from 'dayjs'
import type { Dayjs } from 'dayjs'
import type { EChartsOption } from 'echarts'
import {
  getConfidence,
  getDaily,
  getModelStats,
  getPerImage,
  getStatsRange,
} from '../api/client'
import Chart, { useBaseOption, useChartPalette } from '../components/Chart'
import MetricCard from '../components/MetricCard'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import type {
  BucketPoint,
  ConfidenceBin,
  DailyPoint,
  ModelStat,
  RangeStats,
} from '../types'

const PRESETS = [
  { key: 'today', label: '今天' },
  { key: '7', label: '近 7 天' },
  { key: '14', label: '近 14 天' },
  { key: '30', label: '近 30 天' },
  { key: 'custom', label: '自定义' },
] as const

type PresetKey = (typeof PRESETS)[number]['key']

function resolveRange(preset: PresetKey | 'custom', custom: [Dayjs, Dayjs] | null) {
  const today = dayjs()
  if (preset === 'today') {
    return { start: today.format('YYYY-MM-DD'), end: today.format('YYYY-MM-DD') }
  }
  if (preset === 'custom' && custom) {
    return { start: custom[0].format('YYYY-MM-DD'), end: custom[1].format('YYYY-MM-DD') }
  }
  const days = preset === 'custom' ? 7 : Number(preset)
  return {
    start: today.subtract(days - 1, 'day').format('YYYY-MM-DD'),
    end: today.format('YYYY-MM-DD'),
  }
}

export default function StatsPage() {
  const [preset, setPreset] = useState<PresetKey | 'custom'>('7')
  const [custom, setCustom] = useState<[Dayjs, Dayjs] | null>(null)
  const [range, setRange] = useState<RangeStats | null>(null)
  const [daily, setDaily] = useState<DailyPoint[]>([])
  const [confidence, setConfidence] = useState<ConfidenceBin[]>([])
  const [perImage, setPerImage] = useState<BucketPoint[]>([])
  const [models, setModels] = useState<ModelStat[]>([])
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    const bounds = resolveRange(preset, custom)
    try {
      const params = { start: bounds.start, end: bounds.end }
      const [rangeData, dailyData, confidenceData, perImageData, modelData] =
        await Promise.all([
          getStatsRange(params),
          getDaily(params),
          getConfidence(params),
          getPerImage(params),
          getModelStats(params),
        ])
      setRange(rangeData)
      setDaily(dailyData)
      setConfidence(confidenceData)
      setPerImage(perImageData)
      setModels(modelData)
    } catch {
      toast.error('统计加载失败', '请确认后端在线')
    } finally {
      setLoading(false)
    }
  }, [preset, custom])

  useEffect(() => {
    void load()
  }, [load])

  const palette = useChartPalette()
  const base = useBaseOption()

  const hasData = (range?.detections ?? 0) > 0

  const trendLabel = useMemo(() => {
    if (!daily.length) return ''
    const first = daily[0].date.slice(5)
    const last = daily[daily.length - 1].date.slice(5)
    return `${first} → ${last} · 共 ${daily.length} 天`
  }, [daily])

  const trendOption = useMemo<EChartsOption>(
    () => ({
      ...base,
      grid: { left: 8, right: 16, top: 34, bottom: 6, containLabel: true },
      xAxis: {
        type: 'category',
        data: daily.map((point) => point.date.slice(5)),
        boundaryGap: true,
        axisLine: { lineStyle: { color: palette.grid } },
        axisTick: { show: false },
        axisLabel: {
          color: palette.text,
          fontSize: 10,
          interval: daily.length > 20 ? 2 : 0,
        },
      },
      yAxis: [
        {
          type: 'value',
          name: '次数',
          nameTextStyle: { color: palette.text, fontSize: 10 },
          splitLine: { lineStyle: { color: palette.grid, type: 'dashed' } },
          axisLabel: { color: palette.text, fontSize: 10 },
          minInterval: 1,
        },
        {
          type: 'value',
          name: '辆',
          nameTextStyle: { color: palette.text, fontSize: 10 },
          splitLine: { show: false },
          axisLabel: { color: palette.text, fontSize: 10 },
          minInterval: 1,
          max: (value: { max: number }) => Math.ceil(value.max * 1.15),
        },
      ],
      series: [
        {
          name: '检测次数',
          type: 'bar',
          yAxisIndex: 0,
          data: daily.map((point) => point.count),
          barMaxWidth: 26,
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: palette.accent },
                { offset: 1, color: `${palette.accent}22` },
              ],
            },
          },
        },
        {
          name: '自行车数',
          type: 'line',
          yAxisIndex: 1,
          smooth: 0.25,
          symbol: 'circle',
          symbolSize: 6,
          data: daily.map((point) => point.bicycles),
          lineStyle: { width: 2, color: palette.cyan },
          itemStyle: { color: palette.cyan },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: `${palette.cyan}44` },
                { offset: 1, color: `${palette.cyan}00` },
              ],
            },
          },
        },
      ],
    }),
    [base, daily, palette],
  )

  const confidenceOption = useMemo<EChartsOption>(
    () => ({
      ...base,
      grid: { left: 8, right: 16, top: 24, bottom: 6, containLabel: true },
      tooltip: { ...(base.tooltip as object), trigger: 'axis' },
      legend: { show: false },
      xAxis: {
        type: 'category',
        data: confidence.map((bin) => bin.range),
        axisLine: { lineStyle: { color: palette.grid } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 9, rotate: 32 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: palette.grid, type: 'dashed' } },
        axisLabel: { color: palette.text, fontSize: 10 },
      },
      series: [
        {
          type: 'bar',
          data: confidence.map((bin) => bin.count),
          barMaxWidth: 26,
          itemStyle: {
            borderRadius: [4, 4, 0, 0],
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: palette.violet },
                { offset: 1, color: `${palette.violet}33` },
              ],
            },
          },
        },
      ],
    }),
    [base, confidence, palette],
  )

  const perImageOption = useMemo<EChartsOption>(
    () => ({
      ...base,
      tooltip: { ...(base.tooltip as object), trigger: 'axis' },
      legend: { show: false },
      grid: { left: 8, right: 46, top: 12, bottom: 6, containLabel: true },
      xAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: palette.grid, type: 'dashed' } },
        axisLabel: { color: palette.text, fontSize: 10 },
        minInterval: 1,
      },
      yAxis: {
        type: 'category',
        data: perImage.map((bucket) => `${bucket.bucket} 辆`),
        axisLine: { lineStyle: { color: palette.grid } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 11 },
      },
      series: [
        {
          name: '图片数量',
          type: 'bar',
          data: perImage.map((bucket, index) => ({
            value: bucket.count,
            itemStyle: {
              borderRadius: [0, 5, 5, 0],
              color: [palette.accent, palette.cyan, palette.amber, palette.violet, palette.rose][
                index % 5
              ],
            },
          })),
          barMaxWidth: 22,
          label: {
            show: true,
            position: 'right',
            color: palette.text,
            fontSize: 10,
            formatter: '{c} 张',
          },
          labelLayout: { hideOverlap: false },
        },
      ],
    }),
    [base, perImage, palette],
  )

  const modelOption = useMemo<EChartsOption>(
    () => ({
      ...base,
      legend: {
        show: true,
        top: 0,
        right: 0,
        textStyle: { color: palette.text, fontSize: 10 },
      },
      grid: { left: 8, right: 16, top: 32, bottom: 6, containLabel: true },
      xAxis: {
        type: 'category',
        data: models.map((row) => row.model),
        axisLine: { lineStyle: { color: palette.grid } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 9, interval: 0, rotate: 18 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: palette.grid, type: 'dashed' } },
        axisLabel: { color: palette.text, fontSize: 10 },
      },
      series: [
        {
          name: '检测次数',
          type: 'bar',
          data: models.map((row) => row.count),
          barMaxWidth: 26,
          itemStyle: { borderRadius: [4, 4, 0, 0], color: palette.cyan },
        },
        {
          name: '平均置信度 %',
          type: 'line',
          smooth: true,
          symbol: 'diamond',
          symbolSize: 8,
          data: models.map((row) => Math.round(row.avg_conf * 1000) / 10),
          lineStyle: { color: palette.amber, width: 2 },
          itemStyle: { color: palette.amber },
        },
      ],
    }),
    [base, models, palette],
  )

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Analytics"
        title={
          <>
            用数据看清<em>检测表现</em>
          </>
        }
        desc="统计跟随所选时间范围更新。视频的检测框按帧累计，和图片的「自行车数量」口径不同。"
      />

      <div className="range-bar" style={{ marginBottom: 18 }}>
        {PRESETS.filter((item) => item.key !== 'custom').map((item) => (
          <button
            key={item.key}
            type="button"
            className={`range-chip${preset === item.key ? ' active' : ''}`}
            onClick={() => {
              setPreset(item.key)
              setCustom(null)
            }}
          >
            {item.label}
          </button>
        ))}
        <button
          type="button"
          className={`range-chip${preset === 'custom' ? ' active' : ''}`}
          onClick={() => setPreset('custom')}
        >
          自定义
        </button>
        {preset === 'custom' && (
          <DatePicker.RangePicker
            size="small"
            allowClear
            value={custom}
            disabledDate={(current) => current && current > dayjs().endOf('day')}
            onChange={(values) => {
              if (values && values[0] && values[1]) {
                setCustom([values[0], values[1]])
              }
            }}
          />
        )}
        {range && (
          <span className="range-meta">
            {range.start} → {range.end}
          </span>
        )}
      </div>

      <div className="metric-grid">
        <MetricCard
          label="检测总次数"
          value={range?.detections ?? '—'}
          icon={<ScanLine size={15} />}
          foot={`今天 ${daily.length && daily[daily.length - 1].date === dayjs().format('YYYY-MM-DD') ? daily[daily.length - 1].count : 0} 次`}
          color="accent"
        />
        <MetricCard
          label="检出自行车"
          value={range?.bicycles ?? '—'}
          unit="辆"
          icon={<Target size={15} />}
          foot={`图片 ${range?.images ?? 0} · 视频 ${range?.videos ?? 0}`}
          color="cyan"
        />
        <MetricCard
          label="平均置信度"
          value={range ? (range.avg_confidence * 100).toFixed(1) : '—'}
          unit="%"
          icon={<Gauge size={15} />}
          foot="所选时间范围内"
          color="amber"
        />
        <MetricCard
          label="平均耗时"
          value={range?.avg_elapsed_ms ?? '—'}
          unit="ms"
          icon={<Zap size={15} />}
          foot="图片与视频综合"
          color="violet"
        />
      </div>

      {loading ? (
        <div style={{ display: 'grid', placeItems: 'center', padding: 80 }}>
          <Spin />
        </div>
      ) : (
        <div className="chart-grid">
          <div className="chart-cell span-7">
            <Panel
              title="检测趋势"
              icon={<TrendingUp size={15} />}
              sub={trendLabel}
            >
              {hasData ? (
                <Chart option={trendOption} height={260} />
              ) : (
                <div className="nodata-hint">所选时间内还没有检测记录</div>
              )}
            </Panel>
          </div>
          <div className="chart-cell span-5">
            <Panel title="每图自行车数分布" icon={<Images size={15} />} sub="跟随时间范围">
              <Chart option={perImageOption} height={260} />
            </Panel>
          </div>
          <div className="chart-cell span-6">
            <Panel title="置信度分布" icon={<ChartColumn size={15} />} sub="跟随时间范围">
              <Chart option={confidenceOption} height={230} />
            </Panel>
          </div>
          <div className="chart-cell span-6">
            <Panel title="模型使用情况" icon={<Cpu size={15} />} sub="跟随时间范围">
              <Chart option={modelOption} height={230} />
            </Panel>
          </div>
        </div>
      )}
    </div>
  )
}
