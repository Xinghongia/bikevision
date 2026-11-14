import { useEffect, useRef, useState } from 'react'
import { CircleStop, Film, Play, Timer } from 'lucide-react'
import { Button } from 'antd'
import { cancelJob, detectVideo, getJob } from '../../api/client'
import FileDropZone from '../../components/FileDropZone'
import Panel from '../../components/Panel'
import { toast } from '../../components/Toast'
import type { JobResponse } from '../../types'

interface Props {
  conf: number
  onBusyChange: (busy: boolean) => void
}

const STATUS_TEXT: Record<string, string> = {
  queued: '排队中',
  running: '处理中',
  done: '已完成',
  failed: '失败',
  cancelled: '已取消',
}

export default function VideoDetect({ conf, onBusyChange }: Props) {
  const [files, setFiles] = useState<File[]>([])
  const [job, setJob] = useState<JobResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [upload, setUpload] = useState(0)
  const timer = useRef<number | null>(null)

  useEffect(() => {
    onBusyChange(loading)
  }, [loading, onBusyChange])

  useEffect(() => {
    return () => {
      if (timer.current) window.clearTimeout(timer.current)
    }
  }, [])

  const poll = async (jobId: string) => {
    try {
      const data = await getJob(jobId)
      setJob(data)
      if (data.status === 'queued' || data.status === 'running') {
        timer.current = window.setTimeout(() => void poll(jobId), 1000)
      } else if (data.status === 'done') {
        setLoading(false)
        toast.success('视频检测完成', '已转成 H.264，可直接播放')
      } else if (data.status === 'failed') {
        setLoading(false)
        toast.error('视频检测失败', data.error || '未知错误')
      } else if (data.status === 'cancelled') {
        setLoading(false)
        toast.info('任务已取消', '结果不会写入历史')
      }
    } catch {
      timer.current = window.setTimeout(() => void poll(jobId), 2000)
    }
  }

  const run = async () => {
    if (!files[0]) return
    setLoading(true)
    setJob(null)
    setUpload(0)
    try {
      const created = await detectVideo(files[0], { conf, onUploadProgress: setUpload })
      setJob(created)
      timer.current = window.setTimeout(() => void poll(created.id), 600)
    } catch (error) {
      setLoading(false)
      toast.error('视频上传失败', error instanceof Error ? error.message : '未知错误')
    }
  }

  const cancel = async () => {
    if (!job) return
    try {
      await cancelJob(job.id)
    } catch {
      toast.error('取消失败', '任务可能已经结束')
    }
  }

  const running = job?.status === 'queued' || job?.status === 'running'
  const progress = job?.progress

  return (
    <div className="detect-main">
      <Panel title="上传视频" icon={<Film size={15} />} sub="mp4 / avi / mov / mkv / webm · ≤200MB">
        <FileDropZone
          accept="video/mp4,video/avi,video/quicktime,video/x-matroska,video/webm"
          hint="支持 mp4 / avi / mov / mkv / webm，最大 200MB"
          files={files}
          onChange={(next) => {
            setFiles(next)
            setJob(null)
          }}
        />
        <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 12 }}>
          <Button
            type="primary"
            icon={<Play size={14} />}
            loading={loading && !running}
            disabled={!files[0] || running}
            onClick={() => void run()}
          >
            开始检测
          </Button>
          {running && (
            <Button danger icon={<CircleStop size={14} />} onClick={() => void cancel()}>
              取消任务
            </Button>
          )}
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

      <Panel title="处理进度与结果" icon={<Timer size={15} />}>
        {!job ? (
          <div className="empty-state">
            <div className="empty-state-icon">
              <Film size={22} strokeWidth={1.6} />
            </div>
            <div className="empty-state-title">等待视频检测</div>
            <div className="empty-state-desc">
              视频会进入后台任务队列，逐帧推理后转码成浏览器可播放的格式。
            </div>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <span
                className={`tag-chip ${
                  job.status === 'done'
                    ? 'accent'
                    : job.status === 'failed'
                      ? 'rose'
                      : job.status === 'cancelled'
                        ? 'amber'
                        : 'cyan'
                }`}
              >
                {STATUS_TEXT[job.status] ?? job.status}
              </span>
              <span className="mono" style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
                已处理 {job.processed_frames}
                {job.total_frames ? ` / ${job.total_frames}` : ''} 帧
              </span>
              {progress != null && (
                <span className="mono" style={{ fontSize: 11, color: 'var(--accent)' }}>
                  {progress.toFixed(0)}%
                </span>
              )}
            </div>

            {running && (
              <div className={`job-track${progress == null ? ' indeterminate' : ''}`}>
                <span style={{ width: `${progress ?? 0}%` }} />
              </div>
            )}

            {job.status === 'failed' && (
              <div className="tag-chip rose" style={{ alignSelf: 'flex-start' }}>
                {job.error || '处理失败'}
              </div>
            )}

            {job.status === 'done' && job.result_url && (
              <div className="media-frame">
                <video src={`${job.result_url}?t=${Date.now()}`} controls />
                <span className="corner tl" />
                <span className="corner tr" />
                <span className="corner bl" />
                <span className="corner br" />
              </div>
            )}
          </div>
        )}
      </Panel>
    </div>
  )
}
