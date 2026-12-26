import { theme } from 'antd'
import type { ThemeConfig } from 'antd'
import type { ThemeMode } from './ThemeProvider'

const shared: ThemeConfig['token'] = {
  fontFamily:
    "'Bricolage Grotesque Variable', 'Microsoft YaHei', -apple-system, sans-serif",
  borderRadius: 10,
  borderRadiusLG: 14,
  motionDurationMid: '0.22s',
  motionEaseOut: 'cubic-bezier(0.16, 1, 0.3, 1)',
  fontSize: 13.5,
  controlHeight: 36,
}

export function antdTheme(mode: ThemeMode): ThemeConfig {
  if (mode === 'dark') {
    return {
      algorithm: theme.darkAlgorithm,
      token: {
        ...shared,
        colorPrimary: '#c3f53c',
        colorInfo: '#4fd8e8',
        colorSuccess: '#c3f53c',
        colorWarning: '#ffb545',
        colorError: '#ff6b7a',
        colorBgBase: '#080b10',
        colorBgContainer: '#111823',
        colorBgElevated: '#16202d',
        colorBorder: 'rgba(148,175,210,0.22)',
        colorBorderSecondary: 'rgba(148,175,210,0.1)',
        colorText: '#e8eef7',
        colorTextSecondary: '#93a3b8',
        colorTextTertiary: '#6e8097',
        colorTextQuaternary: '#5f7086',
        colorTextPlaceholder: '#8b9bb0',
        colorFillAlter: '#0d141d',
        colorFillSecondary: 'rgba(148,175,210,0.08)',
        boxShadowSecondary: '0 24px 60px -28px rgba(0,0,0,0.95)',
      },
      components: {
        Button: {
          primaryColor: '#0b1200',
          primaryShadow: 'none',
          fontWeight: 600,
        },
        Checkbox: {
          colorWhite: '#0b1200',
        },
        Table: {
          headerBg: '#0d141d',
          rowHoverBg: 'rgba(195,245,60,0.06)',
          rowSelectedBg: 'rgba(195,245,60,0.1)',
          rowSelectedHoverBg: 'rgba(195,245,60,0.16)',
          borderColor: 'rgba(148,175,210,0.1)',
        },
        Tabs: {
          itemSelectedColor: '#c3f53c',
          inkBarColor: '#c3f53c',
          itemHoverColor: '#e8eef7',
        },
        Segmented: {
          itemSelectedBg: 'rgba(195,245,60,0.16)',
          itemSelectedColor: '#e8eef7',
          trackBg: '#0d141d',
        },
        Modal: {
          contentBg: '#111823',
          headerBg: '#111823',
        },
        Tooltip: {
          colorBgSpotlight: '#16202d',
        },
      },
    }
  }

  return {
    token: {
      ...shared,
      colorPrimary: '#3f5c00',
      colorInfo: '#0b7f92',
      colorSuccess: '#3f5c00',
      colorWarning: '#b46a00',
      colorError: '#c02a3c',
      colorBgBase: '#f6f7f2',
      colorBgContainer: '#ffffff',
      colorBgElevated: '#ffffff',
      colorBorder: 'rgba(23,39,15,0.2)',
      colorBorderSecondary: 'rgba(23,39,15,0.09)',
      colorText: '#141c0d',
      colorTextSecondary: '#55624a',
      colorTextTertiary: '#76836b',
      colorTextQuaternary: '#8b9681',
      colorTextPlaceholder: '#7a8670',
      colorFillAlter: '#f1f3ec',
      colorFillSecondary: 'rgba(23,39,15,0.06)',
      boxShadowSecondary: '0 24px 50px -24px rgba(23,39,15,0.28)',
    },
    components: {
      Button: {
        primaryColor: '#f6ffe6',
        primaryShadow: 'none',
        fontWeight: 600,
      },
      Checkbox: {
        colorWhite: '#f6ffe6',
      },
      Table: {
        headerBg: '#f1f3ec',
        rowHoverBg: 'rgba(63,92,0,0.05)',
        rowSelectedBg: 'rgba(63,92,0,0.07)',
        rowSelectedHoverBg: 'rgba(63,92,0,0.11)',
        borderColor: 'rgba(23,39,15,0.09)',
      },
      Tabs: {
        itemSelectedColor: '#3f5c00',
        inkBarColor: '#3f5c00',
        itemHoverColor: '#141c0d',
      },
      Segmented: {
        itemSelectedBg: 'rgba(63,92,0,0.12)',
        itemSelectedColor: '#141c0d',
        trackBg: '#f1f3ec',
      },
      Modal: {
        contentBg: '#ffffff',
        headerBg: '#ffffff',
      },
      Tooltip: {
        colorBgSpotlight: '#141c0d',
      },
    },
  }
}
