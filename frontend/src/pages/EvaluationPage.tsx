import { ChartColumn, FlaskConical, Images, Layers, Target, TrendingUp } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Spin, Table } from 'antd'
import type { TableColumnsType } from 'antd'
import type { EChartsOption } from 'echarts'
import Lightbox from 'yet-another-react-lightbox'
import type { Slide } from 'yet-another-react-lightbox'
import Captions from 'yet-another-react-lightbox/plugins/captions'
import Zoom from 'yet-another-react-lightbox/plugins/zoom'
import 'yet-another-react-lightbox/styles.css'
import 'yet-another-react-lightbox/plugins/captions.css'
import { getEvaluation } from '../api/client'
import Chart, { useBaseOption, useChartPalette } from '../components/Chart'
import MetricCard from '../components/MetricCard'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import type { EvaluationData, EvaluationRow } from '../types'

const GROUP_TONE: Record<string, string> = {
  推荐模型: 'accent',
  街景专精: 'cyan',
  测试权重: 'amber',
}

function pct(value: number) {
  return `${(value * 100).toFixed(1)}%`
}

export default function EvaluationPage() {
  const [data, setData] = useState<EvaluationData | null>(null)
  const [loading, setLoading] = useState(true)
  const [galleryIndex, setGalleryIndex] = useState<number | null>(null)
  const palette = useChartPalette()
  const base = useBaseOption()

  useEffect(() => {
    void getEvaluation()
      .then((result) => setData(result))
      .catch(() => toast.error('评估数据加载失败', '请确认后端在线'))
      .finally(() => setLoading(false))
  }, [])

  const rows = data?.rows ?? []
  const bestSameDomain = rows
    .filter((row) => !row.dataset.includes('COCO'))
    .reduce((best, row) => (row.mAP50 > (best?.mAP50 ?? 0) ? row : best), rows[0] as EvaluationRow | undefined)
  const compare = data?.compare
  const baseline = compare?.baseline
  const finetuned = compare?.finetuned
  const f1Delta =
    baseline && finetuned
      ? Number(finetuned['f1@0.25'] ?? 0) - Number(baseline['f1@0.25'] ?? 0)
      : null

  const compareOption = useMemo<EChartsOption>(() => {
    const keys = ['precision@0.25', 'recall@0.25', 'f1@0.25', 'ap50']
    const labels = ['精确率', '召回率', 'F1', 'AP50']
    return {
      ...base,
      legend: { show: true, top: 0, right: 0, textStyle: { color: palette.text, fontSize: 11 } },
      radar: {
        indicator: labels.map((name) => ({ name, max: 1 })),
        center: ['50%', '56%'],
        radius: '62%',
        splitNumber: 4,
        splitLine: { lineStyle: { color: palette.grid } },
        splitArea: { show: false },
        axisLine: { lineStyle: { color: palette.grid } },
        axisName: { color: palette.text, fontSize: 11 },
      },
      series: [
        {
          type: 'radar',
          data: [
            {
              name: '官方基线',
              value: keys.map((key) => Number(baseline?.[key] ?? 0)),
              itemStyle: { color: palette.cyan },
              lineStyle: { color: palette.cyan, width: 2 },
              areaStyle: { color: palette.cyan, opacity: 0.14 },
            },
            {
              name: '本项目模型',
              value: keys.map((key) => Number(finetuned?.[key] ?? 0)),
              itemStyle: { color: palette.accent },
              lineStyle: { color: palette.accent, width: 2 },
              areaStyle: { color: palette.accent, opacity: 0.18 },
            },
          ],
        },
      ],
    }
  }, [base, baseline, finetuned, palette])

  const columns: TableColumnsType<EvaluationRow> = [
    {
      title: '模型',
      dataIndex: 'model',
      render: (value: string) => <span className="mono" style={{ fontSize: 11.5 }}>{value}</span>,
    },
    {
      title: '分组',
      dataIndex: 'group',
      width: 104,
      render: (value: string) => <span className={`tag-chip ${GROUP_TONE[value] ?? 'cyan'}`}>{value}</span>,
    },
    { title: '测试集', dataIndex: 'dataset', width: 220 },
    {
      title: 'Precision',
      dataIndex: 'precision',
      width: 100,
      align: 'right',
      sorter: (a, b) => a.precision - b.precision,
      render: (value: number) => <span className="col-num">{pct(value)}</span>,
    },
    {
      title: 'Recall',
      dataIndex: 'recall',
      width: 96,
      align: 'right',
      sorter: (a, b) => a.recall - b.recall,
      render: (value: number) => <span className="col-num">{pct(value)}</span>,
    },
    {
      title: 'mAP50',
      dataIndex: 'mAP50',
      width: 100,
      align: 'right',
      sorter: (a, b) => a.mAP50 - b.mAP50,
      render: (value: number) => (
        <span className="col-num" style={{ color: 'var(--accent)', fontWeight: 600 }}>
          {pct(value)}
        </span>
      ),
    },
    {
      title: 'mAP50-95',
      dataIndex: 'mAP50_95',
      width: 108,
      align: 'right',
      sorter: (a, b) => a.mAP50_95 - b.mAP50_95,
      render: (value: number) => <span className="col-num">{pct(value)}</span>,
    },
  ]

  const artifacts = data?.artifacts ?? []
  const slides: Slide[] = artifacts.map((item) => ({ src: item.url, title: item.title }))

  if (loading) {
    return (
      <div style={{ display: 'grid', placeItems: 'center', padding: 120 }}>
        <Spin />
      </div>
    )
  }

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Model Evaluation"
        title={
          <>
            用测试数据<em>说话</em>
          </>
        }
        desc="训练和评估产物都在 ml/runs 里：不同模型在各测试集上的指标、与官方基线的对比，以及混淆矩阵、PR 曲线等图集。"
      />

      <div className="metric-grid">
        <MetricCard
          label="最佳同域 mAP50"
          value={bestSameDomain ? (bestSameDomain.mAP50 * 100).toFixed(1) : '—'}
          unit="%"
          icon={<Target size={15} />}
          foot={bestSameDomain ? `${bestSameDomain.model} · ${bestSameDomain.dataset}` : ''}
          color="accent"
        />
        <MetricCard
          label="混合模型跨域 AP50"
          value={finetuned ? (Number(finetuned.ap50) * 100).toFixed(1) : '—'}
          unit="%"
          icon={<ChartColumn size={15} />}
          foot={baseline ? `官方基线 ${(Number(baseline.ap50) * 100).toFixed(1)}%` : ''}
          color="cyan"
        />
        <MetricCard
          label="跨域 F1 提升"
          value={f1Delta != null ? `${f1Delta >= 0 ? '+' : ''}${(f1Delta * 100).toFixed(1)}` : '—'}
          unit="pp"
          icon={<TrendingUp size={15} />}
          foot={baseline && finetuned ? `${Number(baseline['f1@0.25'] ?? 0).toFixed(3)} → ${Number(finetuned['f1@0.25'] ?? 0).toFixed(3)}` : ''}
          color="amber"
        />
        <MetricCard
          label="评估组合"
          value={rows.length}
          unit="组"
          icon={<Layers size={15} />}
          foot={`${artifacts.length} 张训练/评估图`}
          color="violet"
        />
      </div>

      <div className="chart-grid" style={{ marginBottom: 16 }}>
        <div className="chart-cell span-7">
          <Panel title="各模型指标对照" icon={<FlaskConical size={15} />} sub="括号内为测试集">
            <Table
              className="data-table eval-table"
              rowKey={(row) => `${row.model}-${row.dataset}`}
              size="small"
              columns={columns}
              dataSource={rows}
              pagination={false}
            />
          </Panel>
        </div>
        <div className="chart-cell span-5">
          <Panel
            title="官方基线 vs 本项目模型"
            icon={<TrendingUp size={15} />}
            sub="COCO 普通照片 149 张"
          >
            {baseline && finetuned ? (
              <Chart option={compareOption} height={260} />
            ) : (
              <div className="nodata-hint">缺少 compare.json 对比数据</div>
            )}
            {baseline && finetuned ? (
              <div className="eval-compare-notes">
                <span className="tag-chip">基线 {String(baseline.model)}</span>
                <span className="tag-chip accent">本项目 {String(finetuned.model)}</span>
                <span className="hint-text">
                  平均推理 {String(baseline.avg_infer_ms)} ms → {String(finetuned.avg_infer_ms)} ms
                </span>
              </div>
            ) : null}
          </Panel>
        </div>
      </div>

      <Panel
        title="训练与评估图集"
        icon={<Images size={15} />}
        sub={`混淆矩阵 · PR 曲线 · 训练曲线 · 点击放大 ${artifacts.length} 张`}
      >
        {artifacts.length === 0 ? (
          <div className="nodata-hint">ml/runs 里没有找到评估图片</div>
        ) : (
          <div className="eval-gallery">
            {artifacts.map((item, index) => (
              <button
                key={item.url}
                type="button"
                className="eval-thumb"
                onClick={() => setGalleryIndex(index)}
                aria-label={`放大查看 ${item.title}`}
              >
                <img src={item.url} alt={item.title} loading="lazy" />
                <span>{item.title}</span>
              </button>
            ))}
          </div>
        )}
      </Panel>

      <Lightbox
        open={galleryIndex !== null}
        close={() => setGalleryIndex(null)}
        index={galleryIndex ?? 0}
        slides={slides}
        plugins={[Zoom, Captions]}
        zoom={{ maxZoomPixelRatio: 3 }}
        captions={{ showToggle: true, descriptionTextAlign: 'center' }}
      />
    </div>
  )
}
