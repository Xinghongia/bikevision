import { useCallback, useEffect, useRef, useState } from 'react'
import { CircleStop, Film, Play, Route, Timer } from 'lucide-react'
import { Button, Checkbox } from 'antd'
import dayjs from 'dayjs'
import { cancelJob, detectVideo, getErrorMessage, getJob, listJobs } from '../../api/client'
import FileDropZone from '../../components/FileDropZone'
import Panel from '../../components/Panel'
import { toast } from '../../components/Toast'
import type { JobResponse } from '../../types'

interface Props {
  conf: number
  classes: string[]
  onBusyChange: (busy: boolean) => void
}

const STATUS_TEXT: Record<string, string> = {
  queued: '排队中',
  running: '处理中',
  done: '已完成',
  failed: '失败',
  cancelled: '已取消',
}

function statusTone(status: string): string {
  if (status === 'done') return 'accent'
  if (status === 'failed') return 'rose'
  if (status === 'cancelled') return 'amber'
  return 'cyan'
}

export default function VideoDetect({ conf, classes, onBusyChange }: Props) {
  const [files, setFiles] = useState<File[]>([])
  const [job, setJob] = useState<JobResponse | null>(null)
  const [recent, setRecent] = useState<JobResponse[]>([])
  const [loading, setLoading] = useState(false)
  const [upload, setUpload] = useState(0)
  const [track, setTrack] = useState(false)
  const [lineY, setLineY] = useState(0.5)
  const timer = useRef<number | null>(null)

  useEffect(() => {
    onBusyChange(loading)
  }, [loading, onBusyChange])

  const refreshRecent = useCallback(async (): Promise<JobResponse[]> => {
    try {
      const rows = await listJobs(10)
      setRecent(rows)
      return rows
    } catch {
      return []
    }
  }, [])

  const poll = useCallback(async (jobId: string) => {
    try {
      const data = await getJob(jobId)
      setJob(data)
      if (data.status === 'queued' || data.status === 'running') {
        timer.current = window.setTimeout(() => void poll(jobId), 1000)
      } else if (data.status === 'done') {
        setLoading(false)
        toast.success('视频检测完成', '已转成 H.264，可直接播放')
        void refreshRecent()
      } else if (data.status === 'failed') {
        setLoading(false)
        toast.error('视频检测失败', data.error || '未知错误')
        void refreshRecent()
      } else if (data.status === 'cancelled') {
        setLoading(false)
        toast.info('任务已取消', '结果不会写入历史')
        void refreshRecent()
      }
    } catch {
      timer.current = window.setTimeout(() => void poll(jobId), 2000)
    }
  }, [refreshRecent])

  // 刷新 / 切页回来后恢复：还在跑的任务继续轮询，已完成的任务留在列表里
  useEffect(() => {
    void (async () => {
      const rows = await refreshRecent()
      const activeJob = rows.find((row) => row.status === 'queued' || row.status === 'running')
      if (activeJob) {
        setJob(activeJob)
        setLoading(true)
        timer.current = window.setTimeout(() => void poll(activeJob.id), 600)
      }
    })()
    return () => {
      if (timer.current) window.clearTimeout(timer.current)
    }
  }, [poll, refreshRecent])

  const run = async () => {
    if (!files[0]) return
    setLoading(true)
    setJob(null)
    setUpload(0)
    try {
      const created = await detectVideo(files[0], {
        conf,
        classes,
        track,
        lineY,
        onUploadProgress: setUpload,
      })
      setJob(created)
      void refreshRecent()
      timer.current = window.setTimeout(() => void poll(created.id), 600)
    } catch (error) {
      setLoading(false)
      toast.error('视频上传失败', getErrorMessage(error))
    }
  }

  const cancel = async () => {
    if (!job) return
    try {
      await cancelJob(job.id)
      void refreshRecent()
    } catch (error) {
      toast.error('取消失败', getErrorMessage(error))
    }
  }

  const selectJob = (row: JobResponse) => {
    if (timer.current) window.clearTimeout(timer.current)
    setJob(row)
    if (row.status === 'queued' || row.status === 'running') {
      setLoading(true)
      timer.current = window.setTimeout(() => void poll(row.id), 400)
    } else {
      setLoading(false)
    }
  }

  const running = job?.status === 'queued' || job?.status === 'running'
  const progress = job?.progress

  return (
    <div className="detect-main">
      <Panel title="上传视频" icon={<Film size={15} />} sub="mp4 / avi / mov / mkv / webm · ≤200MB">
        <FileDropZone
          accept="video/mp4,video/avi,video/quicktime,video/x-matroska,video/webm"
          maxSizeMb={200}
          hint="支持 mp4 / avi / mov / mkv / webm，最大 200MB"
          files={files}
          onChange={(next) => {
            setFiles(next)
            setJob(null)
          }}
        />
        <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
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
        <div className="track-options">
          <Checkbox
            checked={track}
            disabled={running}
            onChange={(event) => setTrack(event.target.checked)}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <Route size={13} />
              多目标跟踪 + 越线计数（给每辆自行车编号、画轨迹）
            </span>
          </Checkbox>
          {track && (
            <div className="track-line-control">
              <span className="hint-text">计数线位置</span>
              <input
                type="range"
                min={0.1}
                max={0.9}
                step={0.05}
                value={lineY}
                disabled={running}
                aria-label="计数线纵向位置"
                onChange={(event) => setLineY(Number(event.target.value))}
              />
              <span className="mono" style={{ fontSize: 11, color: 'var(--accent)' }}>
                距顶 {(lineY * 100).toFixed(0)}%
              </span>
            </div>
          )}
        </div>
      </Panel>

      <Panel
        title="处理进度与结果"
        icon={<Timer size={15} />}
        extra={
          job ? (
            <Button
              size="small"
              type="text"
              onClick={() => {
                setJob(null)
                void refreshRecent()
              }}
            >
              最近任务
            </Button>
          ) : undefined
        }
      >
        {!job ? (
          recent.length > 0 ? (
            <div className="job-list">
              <div className="job-list-head">最近视频任务</div>
              {recent.map((row) => (
                <div className="job-row" key={row.id}>
                  <span className={`tag-chip ${statusTone(row.status)}`}>
                    {STATUS_TEXT[row.status] ?? row.status}
                  </span>
                  <div className="job-row-main">
                    <div className="job-row-name" title={row.original_name ?? row.id}>
                      {row.original_name ?? `任务 ${row.id.slice(0, 8)}`}
                    </div>
                    <div className="job-row-meta">
                      {dayjs(row.created_at).format('MM-DD HH:mm:ss')}
                      {' · '}
                      {row.processed_frames}
                      {row.total_frames ? ` / ${row.total_frames}` : ''} 帧
                      {row.progress != null && row.status === 'running' ? ` · ${row.progress.toFixed(0)}%` : ''}
                      {row.tracking ? ` · 跟踪计数 ${row.crossings ?? 0}` : ''}
                    </div>
                  </div>
                  <Button size="small" onClick={() => selectJob(row)}>
                    {row.status === 'queued' || row.status === 'running' ? '查看进度' : row.status === 'done' ? '查看结果' : '查看详情'}
                  </Button>
                </div>
              ))}
            </div>
          ) : (
            <div className="empty-state">
              <div className="empty-state-icon">
                <Film size={22} strokeWidth={1.6} />
              </div>
              <div className="empty-state-title">等待视频检测</div>
              <div className="empty-state-desc">
                视频会进入后台任务队列，逐帧推理后转码成浏览器可播放的格式。
              </div>
            </div>
          )
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <span className={`tag-chip ${statusTone(job.status)}`}>
                {STATUS_TEXT[job.status] ?? job.status}
              </span>
              {job.original_name && (
                <span className="mono" style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
                  {job.original_name}
                </span>
              )}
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

            {job.tracking && job.status === 'done' && (
              <div className="track-result">
                <div className="result-stat">
                  <div className="result-stat-label">越线计数</div>
                  <div className="result-stat-value" style={{ color: 'var(--accent)' }}>
                    {job.crossings ?? 0}
                  </div>
                </div>
                <div className="result-stat">
                  <div className="result-stat-label">轨迹数</div>
                  <div className="result-stat-value">{job.unique_tracks ?? 0}</div>
                </div>
                <div className="track-result-note hint-text">
                  视频里带 #ID 的框和轨迹线是跟踪结果，蓝线是计数线
                </div>
              </div>
            )}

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

            {job.status === 'cancelled' && (
              <div className="hint-text">任务已取消，不会写入历史记录。</div>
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
