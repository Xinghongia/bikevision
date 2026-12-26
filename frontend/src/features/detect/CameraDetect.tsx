import { useCallback, useEffect, useRef, useState } from 'react'
import { Camera, Play, Square } from 'lucide-react'
import { Button } from 'antd'
import { detectFrame, getErrorMessage } from '../../api/client'
import Panel from '../../components/Panel'
import { toast } from '../../components/Toast'
import type { DetectionBox } from '../../types'

interface Props {
  conf: number
  classes: string[]
  onBusyChange: (busy: boolean) => void
}

export default function CameraDetect({ conf, classes, onBusyChange }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const overlayRef = useRef<HTMLCanvasElement>(null)
  const captureRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const runningRef = useRef(false)
  const rafRef = useRef<number | null>(null)
  const fpsRef = useRef({ frames: 0, since: 0 })
  const confRef = useRef(conf)
  const classesRef = useRef(classes)
  const [active, setActive] = useState(false)
  const [starting, setStarting] = useState(false)
  const [stats, setStats] = useState<{ fps: number; count: number; ms: number } | null>(null)

  confRef.current = conf
  classesRef.current = classes

  useEffect(() => {
    onBusyChange(false)
    return () => {
      runningRef.current = false
      if (rafRef.current) window.cancelAnimationFrame(rafRef.current)
      streamRef.current?.getTracks().forEach((track) => track.stop())
    }
  }, [onBusyChange])

  const drawOverlay = useCallback((detections: DetectionBox[], naturalW: number, naturalH: number) => {
    const canvas = overlayRef.current
    const video = videoRef.current
    if (!canvas || !video) return
    const width = video.clientWidth
    const height = video.clientHeight
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width
      canvas.height = height
    }
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.clearRect(0, 0, width, height)
    if (naturalW <= 0 || naturalH <= 0) return
    const sx = width / naturalW
    const sy = height / naturalH
    for (const det of detections) {
      const [x1, y1, x2, y2] = det.bbox
      const rx = x1 * sx
      const ry = y1 * sy
      const rw = (x2 - x1) * sx
      const rh = (y2 - y1) * sy
      ctx.strokeStyle = '#c3f53c'
      ctx.lineWidth = 2
      ctx.strokeRect(rx, ry, rw, rh)
      const label = `${det.class_name} ${(det.confidence * 100).toFixed(0)}%`
      ctx.font = '600 11px "JetBrains Mono Variable", monospace'
      const textWidth = ctx.measureText(label).width
      ctx.fillStyle = '#c3f53c'
      ctx.fillRect(rx, Math.max(0, ry - 16), textWidth + 8, 16)
      ctx.fillStyle = '#0b1200'
      ctx.fillText(label, rx + 4, Math.max(11, ry - 4))
    }
  }, [])

  const stop = useCallback(() => {
    runningRef.current = false
    if (rafRef.current) window.cancelAnimationFrame(rafRef.current)
    rafRef.current = null
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    const canvas = overlayRef.current
    canvas?.getContext('2d')?.clearRect(0, 0, canvas.width, canvas.height)
    setActive(false)
    setStats(null)
  }, [])

  const tick = useCallback(async () => {
    if (!runningRef.current) return
    const video = videoRef.current
    if (video && video.readyState >= 2 && video.videoWidth > 0) {
      const capture = captureRef.current ?? (captureRef.current = document.createElement('canvas'))
      capture.width = video.videoWidth
      capture.height = video.videoHeight
      capture.getContext('2d')?.drawImage(video, 0, 0, capture.width, capture.height)
      const blob = await new Promise<Blob | null>((resolve) =>
        capture.toBlob(resolve, 'image/jpeg', 0.8),
      )
      if (blob && runningRef.current) {
        try {
          const result = await detectFrame(blob, {
            conf: confRef.current,
            classes: classesRef.current,
          })
          if (!runningRef.current) return
          drawOverlay(result.detections, result.width, result.height)
          const now = performance.now()
          const fpsState = fpsRef.current
          fpsState.frames += 1
          const elapsed = now - fpsState.since
          setStats({
            fps: elapsed > 0 ? Math.min(60, Math.round((fpsState.frames * 1000) / elapsed)) : 0,
            count: result.detection_count,
            ms: result.elapsed_ms,
          })
        } catch (error) {
          if (runningRef.current) {
            toast.error('实时检测出错', getErrorMessage(error))
            stop()
            return
          }
        }
      }
    }
    if (runningRef.current) {
      rafRef.current = window.requestAnimationFrame(() => void tick())
    }
  }, [drawOverlay, stop])

  const start = async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      toast.error('浏览器不支持摄像头', '请使用 Chrome / Edge 等现代浏览器，并通过 localhost 或 HTTPS 访问')
      return
    }
    setStarting(true)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      })
      streamRef.current = stream
      const video = videoRef.current
      if (!video) return
      video.srcObject = stream
      await video.play()
      runningRef.current = true
      fpsRef.current = { frames: 0, since: performance.now() }
      setActive(true)
      setStats(null)
      rafRef.current = window.requestAnimationFrame(() => void tick())
    } catch (error) {
      toast.error('无法打开摄像头', '没有检测到摄像头，或浏览器拒绝了权限')
      void error
    } finally {
      setStarting(false)
    }
  }

  return (
    <div className="detect-main">
      <Panel
        title="摄像头实时检测"
        icon={<Camera size={15} />}
        sub={active ? '实时推理中 · 画面不保存' : '本地摄像头 · 不写入历史'}
      >
        {!active ? (
          <div className="empty-state">
            <div className="empty-state-icon">
              <Camera size={22} strokeWidth={1.6} />
            </div>
            <div className="empty-state-title">用摄像头实时检测</div>
            <div className="empty-state-desc">
              打开摄像头后，画面会持续送到后端推理并叠加检测框；每帧只推理不落盘，也不会写入历史记录。
              需要浏览器允许摄像头权限（localhost 或 HTTPS 访问）。
            </div>
            <Button
              type="primary"
              icon={<Play size={14} />}
              loading={starting}
              onClick={() => void start()}
              style={{ marginTop: 16 }}
            >
              开启摄像头
            </Button>
          </div>
        ) : (
          <>
            <div className="camera-wrap">
              <video ref={videoRef} playsInline muted />
              <canvas ref={overlayRef} className="camera-overlay" />
            </div>
            <div className="upload-actions">
              <Button danger icon={<Square size={13} />} onClick={stop}>
                停止
              </Button>
              <span className="hint-text">FPS {stats?.fps ?? '—'}</span>
              <span className="hint-text">检出 {stats?.count ?? 0}</span>
              <span className="hint-text">耗时 {stats?.ms ?? '—'} ms</span>
              <div className="upload-actions-spacer" />
              <span className="hint-text">阈值 {conf.toFixed(2)}</span>
            </div>
          </>
        )}
      </Panel>
    </div>
  )
}
