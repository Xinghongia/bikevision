import { useEffect, useState } from 'react'
import { ImageUp, Play } from 'lucide-react'
import { Button } from 'antd'
import { detectImage, getErrorMessage } from '../../api/client'
import FileDropZone from '../../components/FileDropZone'
import Panel from '../../components/Panel'
import { toast } from '../../components/Toast'
import type { DetectionResponse, ModelListResponse } from '../../types'
import ResultInspector from './ResultInspector'

interface Props {
  conf: number
  classes: string[]
  onBusyChange: (busy: boolean) => void
  models: ModelListResponse | null
}

export default function ImageDetect({ conf, classes, onBusyChange, models }: Props) {
  const [files, setFiles] = useState<File[]>([])
  const [preview, setPreview] = useState<string | null>(null)
  const [result, setResult] = useState<DetectionResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [upload, setUpload] = useState(0)

  useEffect(() => {
    onBusyChange(loading)
  }, [loading, onBusyChange])

  useEffect(() => {
    if (!files[0]) {
      setPreview(null)
      return
    }
    const url = URL.createObjectURL(files[0])
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [files])

  const run = async () => {
    if (!files[0]) return
    setLoading(true)
    setUpload(0)
    try {
      const data = await detectImage(files[0], { conf, classes, onUploadProgress: setUpload })
      setResult(data)
      if (data.detection_count > 0) {
        toast.success(`检测到 ${data.detection_count} 辆自行车`, `耗时 ${data.elapsed_ms} ms`)
      } else {
        toast.info('没有发现自行车', '可以降低置信度阈值再试')
      }
    } catch (error) {
      toast.error('检测失败', getErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }

  const reset = () => {
    setFiles([])
    setResult(null)
  }

  if (result) {
    return <ResultInspector result={result} originalPreview={preview} onReset={reset} />
  }

  return (
    <Panel
      title="上传图片"
      icon={<ImageUp size={15} />}
      sub={models ? `当前模型 ${models.active.name}` : 'jpg / png / bmp / webp · ≤10MB'}
    >
      <FileDropZone
        accept="image/jpeg,image/png,image/bmp,image/webp"
        maxSizeMb={10}
        hint="支持 jpg / png / bmp / webp，最大 10MB"
        files={files}
        onChange={(next) => {
          setFiles(next)
          setResult(null)
        }}
      />
      <div className="upload-actions">
        <Button
          type="primary"
          icon={<Play size={14} />}
          loading={loading}
          disabled={!files[0]}
          onClick={() => void run()}
        >
          开始检测
        </Button>
        {loading && upload > 0 && upload < 100 && (
          <span className="hint-text">上传中 {upload}%</span>
        )}
        <div className="upload-actions-spacer" />
        <span className="hint-text">阈值 {conf.toFixed(2)}</span>
      </div>
    </Panel>
  )
}
