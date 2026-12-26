import { Camera, Download, History, Images, ScanLine, SlidersHorizontal } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Button, Segmented, Select } from 'antd'
import { useNavigate } from 'react-router-dom'
import { exportRecordsUrl, updateConf } from '../api/client'
import PageHead from '../components/PageHead'
import { toast } from '../components/Toast'
import BatchDetect from '../features/detect/BatchDetect'
import CameraDetect from '../features/detect/CameraDetect'
import ImageDetect from '../features/detect/ImageDetect'
import VideoDetect from '../features/detect/VideoDetect'
import type { ModelListResponse } from '../types'

type Mode = 'image' | 'batch' | 'video' | 'camera'

interface Props {
  models: ModelListResponse | null
  activeModel: string
  onModelChange: (name: string) => Promise<void>
}

export default function DetectPage({ models, activeModel, onModelChange }: Props) {
  const [mode, setMode] = useState<Mode>('image')
  const [conf, setConf] = useState(0.25)
  const [confReady, setConfReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [switching, setSwitching] = useState(false)
  const [classes, setClasses] = useState<string[]>([])
  const navigate = useNavigate()
  const confTimer = useRef<number | null>(null)

  const classNames = useMemo(() => {
    const names = Object.values(models?.active.class_names ?? {}).map((name) => name.toLowerCase())
    return Array.from(new Set(names)).sort()
  }, [models])
  const multiClass = classNames.length > 1
  const effectiveClasses = useMemo(() => {
    if (classes.length > 0) return classes
    if (classNames.includes('bicycle')) return ['bicycle']
    return classNames.slice(0, 1)
  }, [classes, classNames])

  useEffect(() => {
    setClasses([])
  }, [activeModel])

  useEffect(() => {
    if (models && !confReady) {
      setConf(Math.min(0.95, Math.max(0.05, models.active.conf)))
      setConfReady(true)
    }
  }, [models, confReady])

  useEffect(() => {
    if (!confReady) return
    if (confTimer.current) window.clearTimeout(confTimer.current)
    confTimer.current = window.setTimeout(() => {
      void updateConf(conf).catch(() => {
        toast.error('阈值保存失败', '本次检测仍使用该阈值')
      })
    }, 500)
    return () => {
      if (confTimer.current) window.clearTimeout(confTimer.current)
    }
  }, [conf, confReady])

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
        desc="本地 GPU 推理，结果为原图叠加检测框。图片、批量、视频、摄像头四种模式共用同一套模型与阈值。"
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
              title="导出全部历史记录 CSV"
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
              { label: '摄像头', value: 'camera', icon: <Camera size={13} /> },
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

        {multiClass && (
          <>
            <div className="detect-bar-divider" />
            <div className="detect-bar-group" style={{ minWidth: 200 }}>
              <span className="detect-bar-label">类别</span>
              <Select
                mode="multiple"
                size="small"
                variant="borderless"
                maxTagCount="responsive"
                placeholder="选择检测类别"
                value={effectiveClasses}
                onChange={(value) => setClasses(value)}
                style={{ minWidth: 190, maxWidth: 300 }}
                options={classNames.map((name) => ({ value: name, label: name }))}
              />
            </div>
          </>
        )}
      </div>

      <div style={{ marginTop: 16 }}>
        {mode === 'image' && (
          <ImageDetect conf={conf} classes={effectiveClasses} onBusyChange={setBusy} models={models} />
        )}
        {mode === 'batch' && (
          <BatchDetect conf={conf} classes={effectiveClasses} onBusyChange={setBusy} />
        )}
        {mode === 'video' && (
          <VideoDetect conf={conf} classes={effectiveClasses} onBusyChange={setBusy} />
        )}
        {mode === 'camera' && (
          <CameraDetect conf={conf} classes={effectiveClasses} onBusyChange={setBusy} />
        )}
      </div>
    </div>
  )
}
