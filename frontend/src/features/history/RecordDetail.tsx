import dayjs from 'dayjs'
import type { CorrectionBox, DetectionBox, RecordItem } from '../../types'

export type RecordDetailData = RecordItem & {
  detections: DetectionBox[]
  corrected_boxes?: CorrectionBox[] | null
  corrected_at?: string | null
}

const MAX_PREVIEW_BOXES = 12

export default function RecordDetail({
  detail,
  showOpenLink = false,
}: {
  detail: RecordDetailData
  showOpenLink?: boolean
}) {
  const hiddenCount = Math.max(0, detail.detections.length - MAX_PREVIEW_BOXES)
  return (
    <div className="detail-grid">
      <div className="detail-media">
        {detail.media_type === 'image' ? (
          <img src={detail.result_url} alt="结果" />
        ) : (
          <video src={detail.result_url} controls />
        )}
      </div>
      <div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}>
          <span className="tag-chip accent">{detail.model_name}</span>
          <span className="tag-chip">自行车 {detail.detection_count}</span>
          <span className="tag-chip">平均 {(detail.avg_conf * 100).toFixed(1)}%</span>
          <span className="tag-chip">最高 {(detail.max_conf * 100).toFixed(1)}%</span>
          <span className="tag-chip">{detail.elapsed_ms} ms</span>
          {detail.frame_count ? <span className="tag-chip">{detail.frame_count} 帧</span> : null}
        </div>
        <div className="info-list">
          <div className="info-row">
            <span className="info-key">检测时间</span>
            <span className="info-value">{dayjs(detail.created_at).format('YYYY-MM-DD HH:mm:ss')}</span>
          </div>
          <div className="info-row">
            <span className="info-key">记录 ID</span>
            <span className="info-value" style={{ fontSize: 10.5 }}>
              {detail.id}
            </span>
          </div>
          <div className="info-row">
            <span className="info-key">结果文件</span>
            <a className="info-value" href={detail.result_url} download>
              下载
            </a>
          </div>
          {showOpenLink && (
            <div className="info-row">
              <span className="info-key">独立页面</span>
              <a
                className="info-value"
                href={`/history/${detail.id}`}
                target="_blank"
                rel="noreferrer"
              >
                在新页面打开 ↗
              </a>
            </div>
          )}
        </div>
        {detail.detections.length > 0 && (
          <div
            className="box-table"
            style={{
              marginTop: 12,
              ...(detail.media_type === 'video'
                ? { maxHeight: 300, overflowY: 'auto' as const }
                : {}),
            }}
          >
            <div className="box-row head" style={{ gridTemplateColumns: '30px 70px 1fr 70px' }}>
              <span>#</span>
              <span>置信度</span>
              <span>坐标 x1, y1</span>
              <span>尺寸</span>
            </div>
            {detail.detections.slice(0, MAX_PREVIEW_BOXES).map((box, index) => (
              <div
                className="box-row"
                key={`${box.bbox.join('-')}-${index}`}
                style={{ gridTemplateColumns: '30px 70px 1fr 70px' }}
              >
                <span className="mono">{String(index + 1).padStart(2, '0')}</span>
                <span className="mono" style={{ color: 'var(--accent)' }}>
                  {(box.confidence * 100).toFixed(1)}%
                </span>
                <span className="box-coords">
                  {box.bbox[0].toFixed(0)}, {box.bbox[1].toFixed(0)}
                </span>
                <span className="mono">
                  {Math.round(box.bbox[2] - box.bbox[0])}×{Math.round(box.bbox[3] - box.bbox[1])}
                </span>
              </div>
            ))}
            {hiddenCount > 0 && (
              <div className="box-more-hint">共 {detail.detections.length} 个框，这里仅展示前 {MAX_PREVIEW_BOXES} 个</div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
