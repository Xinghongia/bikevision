import { useEffect, useState } from 'react'
import { Images, Play, Zap } from 'lucide-react'
import { Button } from 'antd'
import { detectBatch, getErrorMessage } from '../../api/client'
import FileDropZone from '../../components/FileDropZone'
import Panel from '../../components/Panel'
import { toast } from '../../components/Toast'
import type { BatchResponse } from '../../types'
import ResultInspector from './ResultInspector'

interface Props {
  conf: number
  classes: string[]
  onBusyChange: (busy: boolean) => void
}

export default function BatchDetect({ conf, classes, onBusyChange }: Props) {
  const [files, setFiles] = useState<File[]>([])
  const [result, setResult] = useState<BatchResponse | null>(null)
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [upload, setUpload] = useState(0)

  useEffect(() => {
    onBusyChange(loading)
  }, [loading, onBusyChange])

  const run = async () => {
    if (files.length === 0) return
    setLoading(true)
    setUpload(0)
    try {
      const data = await detectBatch(files, { conf, classes, onUploadProgress: setUpload })
      setResult(data)
      setSelectedId(null)
      toast.success(
        `批量完成：${data.total} 张图`,
        `共检出 ${data.total_bicycles} 辆，总耗时 ${data.elapsed_ms} ms`,
      )
    } catch (error) {
      toast.error('批量检测失败', getErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }

  const selected = result?.items.find((item) => item.id === selectedId) ?? null

  if (selected) {
    return (
      <ResultInspector
        key={selected.id}
        result={{ ...selected, media_type: 'image' }}
        originalPreview={null}
        onReset={() => setSelectedId(null)}
        resetLabel="返回批量结果"
      />
    )
  }

  return (
    <div className="detect-main">
      <Panel title="批量上传" icon={<Images size={15} />} sub="一次最多 12 张">
        <FileDropZone
          accept="image/jpeg,image/png,image/bmp,image/webp"
          hint="可多选或一次拖入多张图片，单张 ≤10MB"
          files={files}
          onChange={(next) => {
            setFiles(next)
            setResult(null)
            setSelectedId(null)
          }}
          multiple
          maxFiles={12}
          maxSizeMb={10}
        />
        <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 12 }}>
          <Button
            type="primary"
            icon={<Play size={14} />}
            loading={loading}
            disabled={files.length === 0}
            onClick={() => void run()}
          >
            {files.length ? `检测 ${files.length} 张` : '开始检测'}
          </Button>
          {loading && upload > 0 && upload < 100 && (
            <span className="mono" style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
              上传中 {upload}%
            </span>
          )}
          <span className="mono" style={{ fontSize: 11, color: 'var(--text-tertiary)', marginLeft: 'auto' }}>
            conf {conf.toFixed(2)}
          </span>
        </div>
      </Panel>

      <Panel title="批量结果" icon={<Zap size={15} />} sub={result ? '点击任意一张查看详细结果' : undefined}>
        {!result ? (
          <div className="empty-state">
            <div className="empty-state-icon">
              <Images size={22} strokeWidth={1.6} />
            </div>
            <div className="empty-state-title">等待批量检测</div>
            <div className="empty-state-desc">一次选择多张图片，后端会合并成一次推理批次。</div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="result-stats">
              <div className="result-stat">
                <div className="result-stat-label">Images</div>
                <div className="result-stat-value">{result.total}</div>
              </div>
              <div className="result-stat">
                <div className="result-stat-label">Bicycles</div>
                <div className="result-stat-value" style={{ color: 'var(--accent)' }}>
                  {result.total_bicycles}
                </div>
              </div>
              <div className="result-stat">
                <div className="result-stat-label">Total</div>
                <div className="result-stat-value">{result.elapsed_ms}ms</div>
              </div>
            </div>

            <div className="batch-grid">
              {result.items.map((item) => (
                <button
                  type="button"
                  className="batch-card"
                  key={item.id}
                  onClick={() => setSelectedId(item.id)}
                  aria-label={`查看 ${item.original_name} 的详细结果`}
                >
                  {item.image_url && (
                    <img src={`${item.image_url}?t=${item.created_at}`} alt={item.original_name} />
                  )}
                  <div className="batch-card-info">
                    <span className="batch-card-name" title={item.original_name}>
                      {item.original_name}
                    </span>
                    <span className="batch-card-count">{item.detection_count}</span>
                  </div>
                  <div className="batch-card-meta mono">
                    <span>平均 {(item.avg_conf * 100).toFixed(1)}%</span>
                    <span>{item.elapsed_ms} ms</span>
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}
      </Panel>
    </div>
  )
}
