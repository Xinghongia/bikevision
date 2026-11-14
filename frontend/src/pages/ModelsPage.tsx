import { Bike, CheckCircle2, ImageIcon, Layers, RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { Button, Popconfirm, Spin } from 'antd'
import { activateModel } from '../api/client'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import type { ModelInfo, ModelListResponse } from '../types'

interface Props {
  models: ModelListResponse | null
  reload: () => Promise<void>
}

const KIND_TONE: Record<string, string> = {
  推荐: 'accent',
  街景专精: 'cyan',
  官方基线: 'amber',
  测试权重: 'rose',
}

const GUIDES = [
  {
    icon: <Bike size={18} />,
    title: '街景 / 行车记录仪视频',
    desc: '推荐混合模型或街景专精模型，同一视角训练，精度最高。',
  },
  {
    icon: <ImageIcon size={18} />,
    title: '日常自行车照片',
    desc: '必须用混合模型。只训过街景的模型对普通照片几乎检不出。',
  },
  {
    icon: <Layers size={18} />,
    title: '不确定用哪个',
    desc: '直接用标着「推荐」的混合模型，它是综合表现最好的。',
  },
]

export default function ModelsPage({ models, reload }: Props) {
  const [activating, setActivating] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)

  const activate = async (model: ModelInfo) => {
    setActivating(model.name)
    try {
      await activateModel(model.name)
      await reload()
      toast.success('模型已切换', `后续检测将使用 ${model.name}`)
    } catch {
      toast.error('切换失败', '权重文件可能不存在或已损坏')
    } finally {
      setActivating(null)
    }
  }

  const refresh = async () => {
    setRefreshing(true)
    await reload()
    setRefreshing(false)
  }

  if (!models) {
    return (
      <div style={{ display: 'grid', placeItems: 'center', padding: 120 }}>
        <Spin />
      </div>
    )
  }

  const active = models.available.find((item) => item.active)

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Model Center"
        title={
          <>
            挑一个适合<em>当前场景</em>的模型
          </>
        }
        desc="不同模型擅长不同画面。切换即时生效，只影响之后的检测，已保存的记录不会变化。"
        actions={
          <Button icon={<RefreshCw size={14} />} onClick={() => void refresh()} loading={refreshing}>
            刷新
          </Button>
        }
      />

      <Panel title="当前正在使用" icon={<CheckCircle2 size={15} />}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 13, minWidth: 0 }}>
            <div className="metric-icon" style={{ width: 44, height: 44, borderRadius: 13 }}>
              <Bike size={20} />
            </div>
            <div style={{ minWidth: 0 }}>
              <div className="model-name" style={{ fontSize: 15 }}>
                {models.active.name}
              </div>
              <div style={{ fontSize: 11.5, color: 'var(--text-secondary)', marginTop: 4 }}>
                {active?.note ?? '本地权重'}
              </div>
            </div>
          </div>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginLeft: 'auto' }}>
            {(active?.scenarios ?? []).map((scenario) => (
              <span className="tag-chip accent" key={scenario}>
                {scenario}
              </span>
            ))}
            {active?.accuracy != null && (
              <span className="tag-chip cyan">准确率 {(active.accuracy * 100).toFixed(0)}%</span>
            )}
          </div>
        </div>
      </Panel>

      <div className="section-label">可用模型</div>

      <div className="model-grid">
        {models.available.map((model) => (
          <article key={model.name} className={`model-card${model.active ? ' active' : ''}`}>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10 }}>
              <div style={{ minWidth: 0 }}>
                <div className="model-name">{model.name}</div>
                <div style={{ marginTop: 7 }}>
                  <span className={`tag-chip ${KIND_TONE[model.kind] ?? 'cyan'}`}>{model.kind}</span>
                </div>
              </div>
              {model.active && (
                <span className="tag-chip accent">
                  <CheckCircle2 size={11} />
                  使用中
                </span>
              )}
            </div>

            <p className="model-note">{model.note}</p>

            <div className="model-tags">
              {model.scenarios.map((scenario) => (
                <span className="tag-chip" key={scenario}>
                  {scenario}
                </span>
              ))}
            </div>

            {model.accuracy != null && (
              <div className="model-accuracy">
                <div className="model-accuracy-top">
                  <span>验证集准确率</span>
                  <span>{(model.accuracy * 100).toFixed(1)}%</span>
                </div>
                <div className="accuracy-bar">
                  <span style={{ width: `${model.accuracy * 100}%` }} />
                </div>
              </div>
            )}

            {!model.active && (
              <div className="model-action">
                <Popconfirm
                  title={`切换到 ${model.name}？`}
                  description="后续检测立即使用该模型，历史记录不受影响"
                  onConfirm={() => void activate(model)}
                >
                  <Button
                    type="primary"
                    size="small"
                    style={{ width: '100%' }}
                    loading={activating === model.name}
                  >
                    使用这个模型
                  </Button>
                </Popconfirm>
              </div>
            )}
          </article>
        ))}
      </div>

      <div className="section-label">怎么选</div>
      <div className="guide-grid">
        {GUIDES.map((guide) => (
          <div className="guide-card" key={guide.title}>
            {guide.icon}
            <div>
              <div className="guide-title">{guide.title}</div>
              <div className="guide-desc">{guide.desc}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
