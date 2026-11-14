import { Download, History, Images, ScanLine, SlidersHorizontal } from 'lucide-react'
import { useState } from 'react'
import { Button, Segmented, Select } from 'antd'
import { useNavigate } from 'react-router-dom'
import { exportRecordsUrl } from '../api/client'
import PageHead from '../components/PageHead'
import { toast } from '../components/Toast'
import BatchDetect from '../features/detect/BatchDetect'
import ImageDetect from '../features/detect/ImageDetect'
import VideoDetect from '../features/detect/VideoDetect'
import type { ModelListResponse } from '../types'

type Mode = 'image' | 'batch' | 'video'

interface Props {
  models: ModelListResponse | null
  activeModel: string
  onModelChange: (name: string) => Promise<void>
}

export default function DetectPage({ models, activeModel, onModelChange }: Props) {
  const [mode, setMode] = useState<Mode>('image')
  const [conf, setConf] = useState(0.25)
  const [busy, setBusy] = useState(false)
  const [switching, setSwitching] = useState(false)
  const navigate = useNavigate()

  const handleModel = async (name: string) => {
    if (name === activeModel) return
    setSwitching(true)
    try {
      await onModelChange(name)
      toast.success('模型已切换', `后续检测使用 ${name}`)
    } catch {
      toast.error('切换失败', '权重文件可能不存在')
    } finally {
      setSwitching(false)
    }
  }

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Detect Workbench"
        title={
          <>
            看见每一辆<em>自行车</em>
          </>
        }
        desc="本地 GPU 推理，结果为原图叠加检测框。图片、批量、视频三种模式共用同一套模型与阈值。"
        actions={
          <>
            <Button
              icon={<History size={14} />}
              disabled={busy}
              onClick={() => navigate('/history')}
            >
              历史记录
            </Button>
            <Button
              icon={<Download size={14} />}
              href={busy ? undefined : exportRecordsUrl()}
              target="_blank"
              disabled={busy}
            >
              导出 CSV
            </Button>
          </>
        }
      />

      <div className="detect-bar">
        <div className="detect-bar-group">
          <span className="detect-bar-label">模式</span>
          <Segmented
            value={mode}
            onChange={(value) => {
              if (busy) {
                toast.info('正在处理中', '等当前任务结束再切换')
                return
              }
              setMode(value as Mode)
            }}
            options={[
              { label: '图片', value: 'image', icon: <ScanLine size={13} /> },
              { label: '批量', value: 'batch', icon: <Images size={13} /> },
              { label: '视频', value: 'video', icon: <History size={13} /> },
            ]}
          />
        </div>

        <div className="detect-bar-divider" />

        <div className="detect-bar-group">
          <span className="detect-bar-label">
            <SlidersHorizontal size={12} />
          </span>
          <div className="threshold-control">
            <input
              type="range"
              min={0.05}
              max={0.95}
              step={0.05}
              value={conf}
              onChange={(event) => setConf(Number(event.target.value))}
              aria-label="置信度阈值"
            />
            <span className="threshold-value">{conf.toFixed(2)}</span>
          </div>
        </div>

        <div className="detect-bar-divider" />

        <div className="detect-bar-group" style={{ minWidth: 200 }}>
          <span className="detect-bar-label">模型</span>
          <Select
            size="small"
            variant="borderless"
            value={activeModel}
            loading={switching}
            disabled={!models}
            onChange={(value) => void handleModel(value)}
            style={{ minWidth: 178 }}
            options={(models?.available ?? []).map((item) => ({
              value: item.name,
              label: item.name,
            }))}
          />
        </div>
      </div>

      <div style={{ marginTop: 16 }}>
        {mode === 'image' && <ImageDetect conf={conf} onBusyChange={setBusy} models={models} />}
        {mode === 'batch' && <BatchDetect conf={conf} onBusyChange={setBusy} />}
        {mode === 'video' && <VideoDetect conf={conf} onBusyChange={setBusy} />}
      </div>
    </div>
  )
}
