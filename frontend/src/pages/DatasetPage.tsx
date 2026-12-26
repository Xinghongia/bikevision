import { Database, Download, FileArchive, History, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button, Spin } from 'antd'
import { Link } from 'react-router-dom'
import dayjs from 'dayjs'
import { datasetExportUrl, getDatasetSummary, getErrorMessage } from '../api/client'
import MetricCard from '../components/MetricCard'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import type { DatasetSummary } from '../types'

export default function DatasetPage() {
  const [summary, setSummary] = useState<DatasetSummary | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    void getDatasetSummary()
      .then((result) => setSummary(result))
      .catch((error) => toast.error('数据集信息加载失败', getErrorMessage(error)))
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return (
      <div style={{ display: 'grid', placeItems: 'center', padding: 120 }}>
        <Spin />
      </div>
    )
  }

  const correctedList = summary?.corrected_list ?? []

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Dataset Studio"
        title={
          <>
            把检测结果变成<em>训练数据</em>
          </>
        }
        desc="在记录详情页可以删掉误检、拖动画框补漏检；修正后的框会随这份数据集一起导出成 YOLO 格式（images + labels + data.yaml），可以直接拿去再训练。"
        actions={
          <>
            <Button icon={<Download size={14} />} href={datasetExportUrl(false)}>
              导出全部图片
            </Button>
            <Button
              type="primary"
              icon={<FileArchive size={14} />}
              href={datasetExportUrl(true)}
              title={summary?.corrected_records ? '只导出人工修正过的记录' : '还没有修正记录'}
            >
              导出已修正 {summary?.corrected_records ?? 0} 条
            </Button>
          </>
        }
      />

      <div className="metric-grid">
        <MetricCard
          label="图片记录"
          value={summary?.image_records ?? 0}
          unit="条"
          icon={<Database size={15} />}
          foot={`另有 ${summary?.video_records ?? 0} 条视频记录（不参与导出）`}
          color="accent"
        />
        <MetricCard
          label="可导出标注框"
          value={summary?.total_boxes ?? 0}
          unit="个"
          icon={<Sparkles size={15} />}
          foot="有修正用修正框，否则用原始检测框"
          color="cyan"
        />
        <MetricCard
          label="已人工修正"
          value={summary?.corrected_records ?? 0}
          unit="条"
          icon={<History size={15} />}
          foot="保存在数据库 corrected_boxes_json 字段"
          color="amber"
        />
        <MetricCard
          label="导出格式"
          value="YOLO"
          icon={<FileArchive size={15} />}
          foot="zip：images/ + labels/ + data.yaml"
          color="violet"
        />
      </div>

      <div className="chart-grid">
        <div className="chart-cell span-6">
          <Panel title="导出说明" icon={<Download size={15} />}>
            <div className="info-list">
              <div className="info-row">
                <span className="info-key">图片</span>
                <span className="info-value">images/记录ID.扩展名（原图）</span>
              </div>
              <div className="info-row">
                <span className="info-key">标签</span>
                <span className="info-value">labels/记录ID.txt · class cx cy w h</span>
              </div>
              <div className="info-row">
                <span className="info-key">类别配置</span>
                <span className="info-value">data.yaml（bicycle 排第 0 类）</span>
              </div>
              <div className="info-row">
                <span className="info-key">坐标</span>
                <span className="info-value">按原图宽高归一化到 0–1</span>
              </div>
              <div className="info-row">
                <span className="info-key">范围</span>
                <span className="info-value">仅图片记录；视频不参与导出</span>
              </div>
            </div>
            <p className="page-desc" style={{ marginTop: 14 }}>
              导出后会得到一个 zip 包：解压后用 Ultralytics 就能直接训练（例如
              <span className="mono"> yolo detect train data=data.yaml</span>）。
              建议先在记录详情页把误检删掉、漏检补上，再导出「已修正」版本，质量会高很多。
            </p>
          </Panel>
        </div>

        <div className="chart-cell span-6">
          <Panel
            title="已修正的记录"
            icon={<History size={15} />}
            sub={`${summary?.corrected_records ?? 0} 条`}
          >
            {correctedList.length === 0 ? (
              <div className="empty-state" style={{ padding: '28px 20px' }}>
                <div className="empty-state-title">还没有人工修正过的记录</div>
                <div className="empty-state-desc">
                  去「历史记录」点某一条的「查看」，在结果面板点「纠错」：点框删除误检、在空白处拖动画框补漏检，保存后这里就会多一条。
                </div>
                <Link to="/history" className="range-chip active" style={{ display: 'inline-block', marginTop: 14, textDecoration: 'none' }}>
                  前往历史记录
                </Link>
              </div>
            ) : (
              <div className="job-list">
                {correctedList.map((item) => (
                  <div className="job-row" key={item.id}>
                    <span className="tag-chip accent">{item.box_count} 框</span>
                    <div className="job-row-main">
                      <div className="job-row-name" title={item.original_name}>
                        {item.original_name}
                      </div>
                      <div className="job-row-meta">
                        {dayjs(item.corrected_at).format('YYYY-MM-DD HH:mm:ss')} · {item.model_name}
                      </div>
                    </div>
                    <Link to={`/history/${item.id}`}>
                      <span className="range-chip">查看</span>
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  )
}
