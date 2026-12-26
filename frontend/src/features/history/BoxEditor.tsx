import { useRef, useState } from 'react'
import type { CorrectionBox } from '../../types'

interface Props {
  imageUrl: string
  boxes: CorrectionBox[]
  onChange: (boxes: CorrectionBox[]) => void
}

interface NaturalSize {
  w: number
  h: number
}

interface Draft {
  x1: number
  y1: number
  x2: number
  y2: number
}

/** 纠错画布：点框删除，空白处按住拖动补画新框（坐标为原图像素）。 */
export default function BoxEditor({ imageUrl, boxes, onChange }: Props) {
  const imgRef = useRef<HTMLImageElement>(null)
  const dragRef = useRef<{ x: number; y: number; id: number } | null>(null)
  const [natural, setNatural] = useState<NaturalSize | null>(null)
  const [draft, setDraft] = useState<Draft | null>(null)

  const toNatural = (event: React.PointerEvent): { x: number; y: number } | null => {
    const img = imgRef.current
    if (!img || !natural) return null
    const rect = img.getBoundingClientRect()
    if (rect.width <= 0 || rect.height <= 0) return null
    const x = ((event.clientX - rect.left) / rect.width) * natural.w
    const y = ((event.clientY - rect.top) / rect.height) * natural.h
    return {
      x: Math.min(natural.w, Math.max(0, x)),
      y: Math.min(natural.h, Math.max(0, y)),
    }
  }

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0) return
    const point = toNatural(event)
    if (!point) return
    event.currentTarget.setPointerCapture(event.pointerId)
    dragRef.current = { x: point.x, y: point.y, id: event.pointerId }
    setDraft({ x1: point.x, y1: point.y, x2: point.x, y2: point.y })
  }

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current || dragRef.current.id !== event.pointerId) return
    const point = toNatural(event)
    if (!point) return
    setDraft({ x1: dragRef.current.x, y1: dragRef.current.y, x2: point.x, y2: point.y })
  }

  const finishDrag = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!dragRef.current || dragRef.current.id !== event.pointerId) return
    const drag = dragRef.current
    const point = toNatural(event) ?? { x: drag.x, y: drag.y }
    dragRef.current = null
    setDraft(null)
    const x1 = Math.min(drag.x, point.x)
    const x2 = Math.max(drag.x, point.x)
    const y1 = Math.min(drag.y, point.y)
    const y2 = Math.max(drag.y, point.y)
    if (x2 - x1 < 8 || y2 - y1 < 8) return
    onChange([
      ...boxes,
      {
        class_id: 0,
        class_name: 'bicycle',
        confidence: 1,
        source: 'manual',
        bbox: [x1, y1, x2, y2],
      },
    ])
  }

  const pctStyle = (bbox: number[]): React.CSSProperties => {
    if (!natural) return {}
    const [x1, y1, x2, y2] = bbox
    return {
      left: `${(x1 / natural.w) * 100}%`,
      top: `${(y1 / natural.h) * 100}%`,
      width: `${((x2 - x1) / natural.w) * 100}%`,
      height: `${((y2 - y1) / natural.h) * 100}%`,
    }
  }

  const draftStyle = draft
    ? pctStyle([
        Math.min(draft.x1, draft.x2),
        Math.min(draft.y1, draft.y2),
        Math.max(draft.x1, draft.x2),
        Math.max(draft.y1, draft.y2),
      ])
    : null

  return (
    <div className="box-editor">
      <img
        ref={imgRef}
        src={imageUrl}
        alt="原图"
        draggable={false}
        onLoad={(event) =>
          setNatural({ w: event.currentTarget.naturalWidth, h: event.currentTarget.naturalHeight })
        }
      />
      <div
        className="box-editor-layer"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={finishDrag}
        onPointerCancel={finishDrag}
      >
        {boxes.map((box, index) => (
          <div
            key={`${box.bbox.join('-')}-${index}`}
            className={`box-editor-box${box.source === 'manual' ? ' manual' : ''}`}
            style={pctStyle(box.bbox)}
            title="点击删除这个框"
            onPointerDown={(event) => event.stopPropagation()}
            onClick={(event) => {
              event.stopPropagation()
              onChange(boxes.filter((_item, position) => position !== index))
            }}
          >
            <span className="box-editor-label">
              {box.source === 'manual'
                ? '手动'
                : `${box.class_name ?? 'bicycle'} ${(Number(box.confidence ?? 1) * 100).toFixed(0)}%`}
              <em>×</em>
            </span>
          </div>
        ))}
        {draftStyle && <div className="box-editor-box drafting" style={draftStyle} />}
      </div>
    </div>
  )
}
