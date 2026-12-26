import { Cpu, Database, FlaskConical, History, ScanLine, ChartColumn, LayoutDashboard, Moon } from 'lucide-react'
import type { ReactNode } from 'react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTheme } from '../theme/ThemeProvider'

interface Command {
  id: string
  label: string
  icon: ReactNode
  hint?: string
  run: () => void
}

export default function CommandPalette() {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [index, setIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const { toggle } = useTheme()

  const commands = useMemo<Command[]>(
    () => [
      { id: 'detect', label: '前往 检测工作台', icon: <ScanLine size={14} />, hint: '1', run: () => navigate('/') },
      { id: 'history', label: '前往 历史记录', icon: <History size={14} />, hint: '2', run: () => navigate('/history') },
      { id: 'stats', label: '前往 统计看板', icon: <ChartColumn size={14} />, hint: '3', run: () => navigate('/stats') },
      { id: 'evaluation', label: '前往 模型评估', icon: <FlaskConical size={14} />, run: () => navigate('/evaluation') },
      { id: 'dataset', label: '前往 数据集', icon: <Database size={14} />, run: () => navigate('/dataset') },
      { id: 'models', label: '前往 模型中心', icon: <Cpu size={14} />, hint: '4', run: () => navigate('/models') },
      { id: 'about', label: '前往 系统信息', icon: <LayoutDashboard size={14} />, hint: '5', run: () => navigate('/about') },
      { id: 'theme', label: '切换深浅色主题', icon: <Moon size={14} />, hint: 'T', run: toggle },
    ],
    [navigate, toggle],
  )

  const filtered = useMemo(() => {
    const keyword = query.trim().toLowerCase()
    if (!keyword) return commands
    return commands.filter((item) => item.label.toLowerCase().includes(keyword))
  }, [commands, query])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      const typing = target?.tagName === 'INPUT' || target?.tagName === 'TEXTAREA'
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpen((prev) => !prev)
        return
      }
      if (event.key === 'Escape') {
        setOpen(false)
        return
      }
      if (typing) return
      if (!event.ctrlKey && !event.metaKey && !event.altKey) {
        const map: Record<string, string> = { '1': '/', '2': '/history', '3': '/stats', '4': '/models', '5': '/about' }
        if (map[event.key]) {
          navigate(map[event.key])
        } else if (event.key.toLowerCase() === 't') {
          toggle()
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [navigate, toggle])

  useEffect(() => {
    if (open) {
      setQuery('')
      setIndex(0)
      window.setTimeout(() => inputRef.current?.focus(), 30)
    }
  }, [open])

  useEffect(() => {
    setIndex(0)
  }, [query])

  if (!open) return null

  const runCommand = (command: Command) => {
    command.run()
    setOpen(false)
  }

  return (
    <div className="palette-backdrop" onClick={() => setOpen(false)}>
      <div className="palette" onClick={(event) => event.stopPropagation()}>
        <input
          ref={inputRef}
          className="palette-input"
          placeholder="搜索页面或命令…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'ArrowDown') {
              event.preventDefault()
              setIndex((prev) => Math.min(prev + 1, filtered.length - 1))
            } else if (event.key === 'ArrowUp') {
              event.preventDefault()
              setIndex((prev) => Math.max(prev - 1, 0))
            } else if (event.key === 'Enter' && filtered[index]) {
              runCommand(filtered[index])
            }
          }}
        />
        <div className="palette-list">
          {filtered.map((command, position) => (
            <div
              key={command.id}
              className={`palette-item${position === index ? ' highlight' : ''}`}
              onMouseEnter={() => setIndex(position)}
              onClick={() => runCommand(command)}
            >
              {command.icon}
              <span>{command.label}</span>
              {command.hint && <kbd>{command.hint}</kbd>}
            </div>
          ))}
          {filtered.length === 0 && (
            <div style={{ padding: '18px 12px', color: 'var(--text-tertiary)', fontSize: 12 }}>
              没有匹配的命令
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
