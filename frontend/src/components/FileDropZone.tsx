import { useCallback, useEffect, useRef, useState } from 'react'
import { UploadCloud, X } from 'lucide-react'

interface FileDropZoneProps {
  accept: string
  multiple?: boolean
  hint: string
  title?: string
  files: File[]
  onChange: (files: File[]) => void
  maxFiles?: number
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export default function FileDropZone({
  accept,
  multiple = false,
  hint,
  title = '点击或拖拽文件到这里',
  files,
  onChange,
  maxFiles = 1,
}: FileDropZoneProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [previews, setPreviews] = useState<string[]>([])

  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file))
    setPreviews(urls)
    return () => urls.forEach((url) => URL.revokeObjectURL(url))
  }, [files])

  const addFiles = useCallback(
    (incoming: FileList | null) => {
      if (!incoming || incoming.length === 0) return
      const next = multiple
        ? [...files, ...Array.from(incoming)].slice(0, maxFiles)
        : [incoming[0]]
      onChange(next)
    },
    [files, maxFiles, multiple, onChange],
  )

  return (
    <div>
      <div
        className={`dropzone${dragging ? ' dragging' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          addFiles(event.dataTransfer.files)
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') inputRef.current?.click()
        }}
      >
        <div className="dropzone-icon">
          <UploadCloud size={22} strokeWidth={1.8} />
        </div>
        <div className="dropzone-title">{title}</div>
        <div className="dropzone-hint">{hint}</div>
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          multiple={multiple}
          hidden
          onChange={(event) => {
            addFiles(event.target.files)
            event.target.value = ''
          }}
        />
      </div>

      {files.length > 0 && (
        <div className="upload-list">
          {files.map((file, position) => (
            <div key={`${file.name}-${position}`} className="upload-item">
              {previews[position] && file.type.startsWith('image/') ? (
                <img src={previews[position]} alt={file.name} />
              ) : (
                <div
                  style={{
                    width: 38,
                    height: 38,
                    borderRadius: 7,
                    background: 'var(--bg-surface)',
                    display: 'grid',
                    placeItems: 'center',
                    fontSize: 10,
                    color: 'var(--text-tertiary)',
                    flex: 'none',
                    fontFamily: 'var(--font-mono)',
                  }}
                >
                  VID
                </div>
              )}
              <span className="upload-item-name">{file.name}</span>
              <span className="upload-item-size">{formatSize(file.size)}</span>
              <button
                type="button"
                className="upload-item-remove"
                aria-label={`移除 ${file.name}`}
                onClick={() =>
                  onChange(files.filter((_item, index) => index !== position))
                }
              >
                <X size={13} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
