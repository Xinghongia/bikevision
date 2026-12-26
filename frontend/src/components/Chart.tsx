import type { EChartsOption } from 'echarts'
import { getInstanceByDom } from 'echarts'
import { useEffect, useMemo, useRef } from 'react'
import ReactECharts from 'echarts-for-react'
import { useTheme } from '../theme/ThemeProvider'

const PALETTE = {
  dark: {
    text: '#93a3b8',
    textStrong: '#e8eef7',
    grid: 'rgba(148,175,210,0.09)',
    surface: 'rgba(148,175,210,0.04)',
    surfaceSolid: '#111823',
    accent: '#c3f53c',
    cyan: '#4fd8e8',
    amber: '#ffb545',
    rose: '#ff6b7a',
    violet: '#a78bfa',
    tooltipBg: 'rgba(17,24,35,0.94)',
    tooltipBorder: 'rgba(148,175,210,0.2)',
    tooltipText: '#e8eef7',
  },
  light: {
    text: '#55624a',
    textStrong: '#141c0d',
    grid: 'rgba(23,39,15,0.07)',
    surface: 'rgba(23,39,15,0.03)',
    surfaceSolid: '#ffffff',
    accent: '#3f5c00',
    cyan: '#0b7f92',
    amber: '#b46a00',
    rose: '#c02a3c',
    violet: '#6d3fd6',
    tooltipBg: 'rgba(255,255,255,0.97)',
    tooltipBorder: 'rgba(23,39,15,0.16)',
    tooltipText: '#141c0d',
  },
}

export function useChartPalette() {
  const { mode } = useTheme()
  return PALETTE[mode]
}

export function useBaseOption(): EChartsOption {
  const palette = useChartPalette()
  return useMemo(
    () => ({
      backgroundColor: 'transparent',
      textStyle: { color: palette.text, fontFamily: 'JetBrains Mono Variable, monospace' },
      animationDuration: 700,
      animationEasing: 'cubicOut',
      grid: { left: 12, right: 18, top: 30, bottom: 8, containLabel: true },
      tooltip: {
        trigger: 'axis',
        backgroundColor: palette.tooltipBg,
        borderColor: palette.tooltipBorder,
        borderWidth: 1,
        textStyle: { color: palette.tooltipText, fontSize: 12 },
        axisPointer: { type: 'line', lineStyle: { color: palette.accent, opacity: 0.4 } },
      },
      legend: {
        textStyle: { color: palette.text, fontSize: 11 },
        icon: 'roundRect',
        itemWidth: 10,
        itemHeight: 10,
        top: 0,
        right: 0,
      },
    }),
    [palette],
  )
}

/** 把某个 Chart 的当前画面导出为 PNG 文件。 */
export function exportChartPng(domId: string, filename: string, background: string) {
  const dom = document.getElementById(domId)
  const instance = dom ? getInstanceByDom(dom) : undefined
  if (!instance) return false
  const url = instance.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: background })
  const link = document.createElement('a')
  link.href = url
  link.download = `${filename}.png`
  link.click()
  return true
}

interface ChartProps {
  option: EChartsOption
  height?: number
  className?: string
  domId?: string
}

/** 统一图表容器：只监听父容器尺寸，实例销毁后不再 resize，避免 disposed 警告。 */
export default function Chart({ option, height = 240, className, domId }: ChartProps) {
  const { mode } = useTheme()
  const ref = useRef<ReactECharts>(null)
  const wrapperRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const wrapper = wrapperRef.current
    if (!wrapper) return
    const observer = new ResizeObserver(() => {
      const instance = ref.current?.getEchartsInstance()
      if (instance && !instance.isDisposed()) instance.resize()
    })
    observer.observe(wrapper)
    return () => observer.disconnect()
  }, [])

  return (
    <div ref={wrapperRef} style={{ width: '100%' }}>
      <ReactECharts
        key={mode}
        ref={ref}
        id={domId}
        option={option}
        style={{ height, width: '100%' }}
        opts={{ renderer: 'canvas' }}
        className={className}
        notMerge
      />
    </div>
  )
}
