import {
  Activity,
  Bike,
  ChartColumn,
  Database,
  Film,
  ImageIcon,
  Layers,
  ScanLine,
  Target,
  TrendingUp,
} from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Spin } from 'antd'
import type { EChartsOption } from 'echarts'
import { getSystemInfo } from '../api/client'
import Chart, { useBaseOption, useChartPalette } from '../components/Chart'
import MetricCard from '../components/MetricCard'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import type { SystemInfo } from '../types'

export default function AboutPage() {
  const [info, setInfo] = useState<SystemInfo | null>(null)
  const [loading, setLoading] = useState(true)
  const palette = useChartPalette()
  const base = useBaseOption()

  useEffect(() => {
    void (async () => {
      try {
        setInfo(await getSystemInfo())
      } catch {
        toast.error('信息加载失败', '请确认后端在线')
      } finally {
        setLoading(false)
      }
    })()
  }, [])

  const metrics = info?.test_metrics ?? {}

  const compareOption = useMemo<EChartsOption>(() => {
    const baseline = info?.compare_metrics?.baseline
    const finetuned = info?.compare_metrics?.finetuned
    const keys = ['precision@0.25', 'recall@0.25', 'f1@0.25', 'ap50']
    const labels = ['精确率', '召回率', 'F1', 'AP50']
    return {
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
        data: labels,
        axisLine: { lineStyle: { color: palette.grid } },
        axisTick: { show: false },
        axisLabel: { color: palette.text, fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: palette.grid, type: 'dashed' } },
        axisLabel: { color: palette.text, fontSize: 10 },
      },
      series: [
        {
          name: '官方基线',
          type: 'bar',
          data: keys.map((key) => Number(baseline?.[key] ?? 0)),
          label: {
            show: true,
            position: 'top',
            color: palette.text,
            fontSize: 10,
          },
          barMaxWidth: 30,
          itemStyle: { borderRadius: [4, 4, 0, 0], color: `${palette.cyan}88` },
        },
        {
          name: '本项目模型',
          type: 'bar',
          data: keys.map((key) => Number(finetuned?.[key] ?? 0)),
          label: {
            show: true,
            position: 'top',
            color: palette.text,
            fontSize: 10,
          },
          barMaxWidth: 30,
          itemStyle: { borderRadius: [4, 4, 0, 0], color: palette.accent },
        },
      ],
    }
  }, [base, info, palette])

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
        eyebrow="Project Overview"
        title={
          <>
            关于这个<em>系统</em>
          </>
        }
        desc="基于 YOLO 的自行车检测课程设计。图片、批量图片与视频检测，结果自动入库并支持统计导出。"
      />

      <div className="metric-grid">
        <MetricCard
          label="数据集图片"
          value={info?.dataset_images ?? 0}
          unit="张"
          icon={<Database size={15} />}
          foot={`${(info?.dataset_boxes ?? 0).toLocaleString()} 个标注框`}
          color="accent"
        />
        <MetricCard
          label="测试集准确率"
          value={
            metrics['metrics/mAP50(B)'] ? (metrics['metrics/mAP50(B)'] * 100).toFixed(1) : '—'
          }
          unit="%"
          icon={<Target size={15} />}
          foot={`严格模式 ${metrics['metrics/mAP50-95(B)'] ? (metrics['metrics/mAP50-95(B)'] * 100).toFixed(1) : 0}%`}
          color="cyan"
        />
        <MetricCard
          label="累计检测"
          value={info?.record_count ?? 0}
          unit="次"
          icon={<Activity size={15} />}
          foot={`${(((info?.storage_uploads_mb ?? 0) + (info?.storage_results_mb ?? 0)) / 1024).toFixed(2)} GB 存储`}
          color="amber"
        />
        <MetricCard
          label="当前模型"
          value={info?.model_name ?? '—'}
          icon={<Bike size={15} />}
          foot="可在模型中心切换"
          color="violet"
          long
        />
      </div>

      <div className="chart-grid equal-row" style={{ marginBottom: 16 }}>
        <div className="chart-cell span-7">
          <Panel title="与官方模型对比" icon={<TrendingUp size={15} />} sub="COCO 普通照片 149 张">
            <Chart option={compareOption} height={250} />
          </Panel>
        </div>
        <div className="chart-cell span-5">
          <Panel title="训练数据构成" icon={<Database size={15} />} sub="两类来源混合">
            <div className="dataset-bars">
              <div className="dataset-bar-item">
                <div className="dataset-bar-top">
                  <span className="info-key">
                    <Film size={13} />
                    街景骑行者
                  </span>
                  <span className="mono">{info?.cyclist_images.toLocaleString()} 张</span>
                </div>
                <div className="dataset-bar">
                  <span
                    style={{
                      width: `${((info?.cyclist_images ?? 0) / Math.max(1, info?.dataset_images ?? 1)) * 100}%`,
                      background: 'var(--accent)',
                    }}
                  />
                </div>
              </div>
              <div className="dataset-bar-item">
                <div className="dataset-bar-top">
                  <span className="info-key">
                    <ImageIcon size={13} />
                    普通自行车照片
                  </span>
                  <span className="mono">{info?.coco_images.toLocaleString()} 张</span>
                </div>
                <div className="dataset-bar">
                  <span
                    style={{
                      width: `${((info?.coco_images ?? 0) / Math.max(1, info?.dataset_images ?? 1)) * 100}%`,
                      background: 'var(--signal-cyan)',
                    }}
                  />
                </div>
              </div>
            </div>
            <div className="info-list" style={{ marginTop: 14 }}>
              <div className="info-row">
                <span className="info-key">
                  <Database size={13} />
                  图片总数
                </span>
                <span className="info-value">{info?.dataset_images.toLocaleString()}</span>
              </div>
              <div className="info-row">
                <span className="info-key">
                  <Target size={13} />
                  标注框总数
                </span>
                <span className="info-value">{info?.dataset_boxes.toLocaleString()}</span>
              </div>
              <div className="info-row">
                <span className="info-key">
                  <Layers size={13} />
                  训练图片
                </span>
                <span className="info-value">{info?.train_images.toLocaleString()} 张</span>
              </div>
              <div className="info-row">
                <span className="info-key">
                  <ChartColumn size={13} />
                  训练轮数
                </span>
                <span className="info-value">30 epoch · batch 8 · 640px</span>
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <div className="chart-grid">
        <div className="chart-cell span-6">
          <Panel title="能做什么" icon={<ScanLine size={15} />}>
            <div className="info-list">
              <div className="info-row">
                <span className="info-key">
                  <ScanLine size={13} />
                  单张图片检测
                </span>
                <span className="info-value">原图/结果滑块对比</span>
              </div>
              <div className="info-row">
                <span className="info-key">
                  <ImageIcon size={13} />
                  批量图片检测
                </span>
                <span className="info-value">一次最多 12 张</span>
              </div>
              <div className="info-row">
                <span className="info-key">
                  <Film size={13} />
                  视频检测
                </span>
                <span className="info-value">后台任务 + 进度条</span>
              </div>
              <div className="info-row">
                <span className="info-key">
                  <ChartColumn size={13} />
                  统计与导出
                </span>
                <span className="info-value">自定义时间范围 · CSV</span>
              </div>
            </div>
          </Panel>
        </div>

        <div className="chart-cell span-6">
          <Panel title="技术方案" icon={<Layers size={15} />}>
            <div className="info-list">
              <div className="info-row">
                <span className="info-key">检测模型</span>
                <span className="info-value">YOLO26n 微调</span>
              </div>
              <div className="info-row">
                <span className="info-key">后端服务</span>
                <span className="info-value">FastAPI + SQLite</span>
              </div>
              <div className="info-row">
                <span className="info-key">前端界面</span>
                <span className="info-value">React 19 + TypeScript</span>
              </div>
              <div className="info-row">
                <span className="info-key">版本</span>
                <span className="info-value">v{info?.app_version}</span>
              </div>
            </div>
          </Panel>
        </div>
      </div>
    </div>
  )
}
