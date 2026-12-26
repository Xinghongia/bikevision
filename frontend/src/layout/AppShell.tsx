import {
  Activity,
  ChartColumn,
  Cpu,
  Database,
  FlaskConical,
  History,
  Info,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  ScanLine,
  Sun,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { getHealth } from '../api/client'
import CommandPalette from '../components/CommandPalette'
import { useTheme } from '../theme/ThemeProvider'

interface NavEntry {
  to: string
  label: string
  icon: ReactNode
}

const NAV_GROUPS: { group: string; items: NavEntry[] }[] = [
  {
    group: '检测',
    items: [
      { to: '/', label: '检测工作台', icon: <ScanLine size={16} /> },
      { to: '/history', label: '历史记录', icon: <History size={16} /> },
    ],
  },
  {
    group: '分析',
    items: [
      { to: '/stats', label: '统计看板', icon: <ChartColumn size={16} /> },
      { to: '/evaluation', label: '模型评估', icon: <FlaskConical size={16} /> },
      { to: '/dataset', label: '数据集', icon: <Database size={16} /> },
      { to: '/models', label: '模型中心', icon: <Cpu size={16} /> },
      { to: '/about', label: '系统信息', icon: <Info size={16} /> },
    ],
  },
]

const TITLES: Record<string, string> = {
  '/': '检测工作台',
  '/history': '历史记录',
  '/stats': '统计看板',
  '/evaluation': '模型评估',
  '/dataset': '数据集',
  '/models': '模型中心',
  '/about': '系统信息',
}

function Clock() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000)
    return () => window.clearInterval(timer)
  }, [])
  return <div className="mono" style={{ marginTop: 5 }}>{now.toLocaleTimeString('zh-CN', { hour12: false })}</div>
}

export default function AppShell() {
  const { mode, toggle } = useTheme()
  const location = useLocation()
  const [online, setOnline] = useState<boolean | null>(null)
  const [collapsed, setCollapsed] = useState(
    () => localStorage.getItem('yolo-rail') === '1',
  )

  useEffect(() => {
    localStorage.setItem('yolo-rail', collapsed ? '1' : '0')
  }, [collapsed])

  useEffect(() => {
    let cancelled = false
    const check = async () => {
      try {
        await getHealth()
        if (!cancelled) setOnline(true)
      } catch {
        if (!cancelled) setOnline(false)
      }
    }
    void check()
    const timer = window.setInterval(check, 20_000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [])

  const currentTitle = location.pathname.startsWith('/history/')
    ? '记录详情'
    : TITLES[location.pathname] ?? '检测工作台'

  return (
    <div className="app-shell">
      <aside className={`app-rail${collapsed ? ' collapsed' : ''}`}>
        <div className="rail-head">
          <div className="brand-mark">
            <Activity size={19} strokeWidth={2.4} />
          </div>
          {!collapsed && (
            <div className="brand-text">
              <div className="brand-title">BikeVision</div>
              <div className="brand-sub">YOLO26 Detection</div>
            </div>
          )}
          <button
            type="button"
            className="rail-collapse-btn"
            onClick={() => setCollapsed((prev) => !prev)}
            title={collapsed ? '展开侧边栏' : '收起侧边栏'}
            aria-label={collapsed ? '展开侧边栏' : '收起侧边栏'}
          >
            {collapsed ? <PanelLeftOpen size={15} /> : <PanelLeftClose size={15} />}
          </button>
        </div>

        <div className="rail-groups">
          {NAV_GROUPS.map((group) => (
            <div key={group.group}>
              {!collapsed && <div className="nav-group-label">{group.group}</div>}
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/'}
                  title={collapsed ? item.label : undefined}
                  className={({ isActive }) => `nav-item${isActive ? ' active' : ''}`}
                >
                  {item.icon}
                  {!collapsed && <span>{item.label}</span>}
                </NavLink>
              ))}
            </div>
          ))}
        </div>

        {!collapsed && (
          <div className="rail-status-card">
            <div className="rail-status-line">
              <span className={`status-dot${online === false ? ' offline' : ''}`} />
              {online === null ? '连接中…' : online ? '服务在线' : '服务离线'}
            </div>
            <Clock />
          </div>
        )}
      </aside>

      <div className="app-main">
        <header className="app-topbar">
          <div className="topbar-crumb">
            <span className="topbar-root">BIKEVISION /</span>
            <span className="topbar-title">{currentTitle}</span>
          </div>

          <div className="topbar-actions">
            <span className={`tag-chip ${online === null ? '' : online ? 'accent' : 'rose'}`}>
              <span
                style={{
                  width: 5,
                  height: 5,
                  borderRadius: '50%',
                  background: 'currentColor',
                }}
              />
              {online === null ? '连接中' : online ? '服务运行中' : '服务离线'}
            </span>
            <button
              type="button"
              onClick={toggle}
              aria-label="切换深浅色"
              className="theme-toggle"
              title={mode === 'dark' ? '切换到浅色' : '切换到深色'}
            >
              <span className={`theme-toggle-knob${mode === 'light' ? ' light' : ''}`}>
                {mode === 'dark' ? <Moon size={12} /> : <Sun size={12} />}
              </span>
            </button>
          </div>
        </header>

        <main className="app-canvas">
          <Outlet />
        </main>
      </div>

      <CommandPalette />
    </div>
  )
}
