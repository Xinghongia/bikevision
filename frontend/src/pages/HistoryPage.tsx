import { Download, History, Search, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Button, Input, Modal, Popconfirm, Select, Space, Table, Tag } from 'antd'
import type { TableColumnsType } from 'antd'
import dayjs from 'dayjs'
import Lightbox from 'yet-another-react-lightbox'
import type { Slide } from 'yet-another-react-lightbox'
import Captions from 'yet-another-react-lightbox/plugins/captions'
import Counter from 'yet-another-react-lightbox/plugins/counter'
import Zoom from 'yet-another-react-lightbox/plugins/zoom'
import Video from 'yet-another-react-lightbox/plugins/video'
import 'yet-another-react-lightbox/styles.css'
import 'yet-another-react-lightbox/plugins/captions.css'
import 'yet-another-react-lightbox/plugins/counter.css'
import {
  bulkDeleteRecords,
  deleteRecord,
  exportRecordsUrl,
  getErrorMessage,
  getRecord,
  getRecordFilters,
  listRecords,
} from '../api/client'
import PageHead from '../components/PageHead'
import Panel from '../components/Panel'
import { toast } from '../components/Toast'
import RecordDetail, { type RecordDetailData } from '../features/history/RecordDetail'
import type { PageResponse, RecordItem } from '../types'

type Detail = RecordDetailData | null

const SORT_OPTIONS = [
  { value: 'created_at:desc', label: '最新优先' },
  { value: 'created_at:asc', label: '最早优先' },
  { value: 'detection_count:desc', label: '自行车最多' },
  { value: 'avg_conf:desc', label: '置信度最高' },
  { value: 'elapsed_ms:asc', label: '耗时最短' },
]

export default function HistoryPage() {
  const [data, setData] = useState<PageResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [mediaType, setMediaType] = useState<'image' | 'video' | undefined>()
  const [modelName, setModelName] = useState<string | undefined>()
  const [models, setModels] = useState<string[]>([])
  const [keywordInput, setKeywordInput] = useState('')
  const [keyword, setKeyword] = useState('')
  const [sort, setSort] = useState('created_at:desc')
  const [selected, setSelected] = useState<string[]>([])
  const [detail, setDetail] = useState<Detail>(null)
  const [detailOpen, setDetailOpen] = useState(false)
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null)
  const debounceRef = useRef<number | null>(null)

  useEffect(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current)
    debounceRef.current = window.setTimeout(() => {
      setKeyword(keywordInput.trim())
      setPage(1)
    }, 320)
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current)
    }
  }, [keywordInput])

  const [sortBy, order] = sort.split(':') as [string, 'asc' | 'desc']

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setData(
        await listRecords({
          page,
          pageSize,
          mediaType,
          keyword: keyword || undefined,
          modelName,
          sortBy,
          order,
        }),
      )
      setSelected([])
    } catch {
      toast.error('加载失败', '请确认后端已启动')
    } finally {
      setLoading(false)
    }
  }, [page, pageSize, mediaType, keyword, modelName, sortBy, order])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    void getRecordFilters()
      .then((result) => setModels(result.models))
      .catch(() => setModels([]))
  }, [])

  const openDetail = async (record: RecordItem) => {
    try {
      setDetail(await getRecord(record.id))
      setDetailOpen(true)
    } catch (error) {
      toast.error('加载详情失败', getErrorMessage(error))
    }
  }

  const remove = async (id: string) => {
    try {
      await deleteRecord(id)
      toast.success('已删除记录', '原图和结果文件一并清理')
      if (data && data.items.length === 1 && page > 1) setPage(page - 1)
      else void load()
    } catch {
      toast.error('删除失败')
    }
  }

  const removeSelected = async () => {
    if (selected.length === 0) return
    try {
      const result = await bulkDeleteRecords(selected)
      toast.success(`已删除 ${result.deleted} 条记录`, '原图和结果文件一并清理')
      setSelected([])
      setPage(1)
      void load()
    } catch {
      toast.error('批量删除失败')
    }
  }

  const columns: TableColumnsType<RecordItem> = [
    {
      title: '预览',
      width: 76,
      render: (_value, record) => {
        const index = (data?.items ?? []).findIndex((item) => item.id === record.id)
        return (
          <button
            type="button"
            className="thumb-button"
            title={record.media_type === 'image' ? '点击放大预览' : '点击播放预览'}
            aria-label={`${record.media_type === 'image' ? '放大预览' : '播放预览'} ${record.original_name}`}
            onClick={(event) => {
              event.stopPropagation()
              setLightboxIndex(index >= 0 ? index : 0)
            }}
          >
            {record.media_type === 'image' ? (
              <img className="thumb-cell" src={record.result_url} alt={record.original_name} />
            ) : (
              <div className="thumb-placeholder">VID</div>
            )}
          </button>
        )
      },
    },
    {
      title: '类型',
      dataIndex: 'media_type',
      width: 76,
      render: (value: string) => (
        <Tag color={value === 'image' ? 'blue' : 'purple'}>
          {value === 'image' ? '图片' : '视频'}
        </Tag>
      ),
    },
    { title: '文件名', dataIndex: 'original_name', ellipsis: true },
    {
      title: '自行车',
      dataIndex: 'detection_count',
      width: 88,
      sorter: true,
      align: 'right',
      render: (value: number) => (
        <span className="col-num" style={{ color: value ? 'var(--accent)' : 'var(--text-tertiary)' }}>
          {value}
        </span>
      ),
    },
    {
      title: '平均置信度',
      dataIndex: 'avg_conf',
      width: 108,
      sorter: true,
      align: 'right',
      render: (value: number) => <span className="col-num">{(value * 100).toFixed(1)}%</span>,
    },
    {
      title: '模型',
      dataIndex: 'model_name',
      width: 190,
      ellipsis: true,
      render: (value: string) => <span className="mono" style={{ fontSize: 11 }}>{value}</span>,
    },
    {
      title: '耗时',
      dataIndex: 'elapsed_ms',
      width: 92,
      sorter: true,
      align: 'right',
      render: (value: number) => <span className="col-num">{value} ms</span>,
    },
    {
      title: '时间',
      dataIndex: 'created_at',
      width: 150,
      render: (value: string) => (
        <span className="mono" style={{ fontSize: 11 }}>
          {dayjs(value).format('MM-DD HH:mm:ss')}
        </span>
      ),
    },
    {
      title: '',
      width: 104,
      align: 'right',
      fixed: 'right',
      render: (_value, record) => (
        <Space size={2}>
          <Button size="small" type="text" onClick={() => void openDetail(record)}>
            查看
          </Button>
          <Popconfirm
            title="删除这条记录？"
            description="原图和结果文件会一起删除"
            onConfirm={() => void remove(record.id)}
          >
            <Button size="small" type="text" danger icon={<Trash2 size={13} />} />
          </Popconfirm>
        </Space>
      ),
    },
  ]

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / pageSize))

  const slides: Slide[] = (data?.items ?? []).map((item): Slide => {
    const caption = `${dayjs(item.created_at).format('YYYY-MM-DD HH:mm:ss')} · ${
      item.media_type === 'image' ? `检出 ${item.detection_count} 辆自行车` : `视频 · ${item.frame_count ?? 0} 帧`
    }`
    if (item.media_type === 'image') {
      return { src: item.result_url, title: item.original_name, description: caption }
    }
    return {
      type: 'video' as const,
      width: 1280,
      height: 720,
      sources: [{ src: item.result_url, type: 'video/mp4' }],
      title: item.original_name,
      description: caption,
    }
  })

  return (
    <div className="stagger">
      <PageHead
        eyebrow="Detection Archive"
        title={
          <>
            每一次检测都<em>留痕</em>
          </>
        }
        desc="按类型、模型、文件名筛选，按任意指标排序。记录可以导出成 CSV，方便写报告。"
        actions={
          <>
            {selected.length > 0 && (
              <Button
                icon={<Download size={14} />}
                href={exportRecordsUrl({ ids: selected })}
                target="_blank"
              >
                导出选中 {selected.length} 条
              </Button>
            )}
            <Button
              icon={<Download size={14} />}
              href={exportRecordsUrl({
                mediaType,
                keyword: keyword || undefined,
                modelName,
                sortBy,
                order,
              })}
              target="_blank"
              title="按当前搜索 / 筛选 / 排序条件导出 CSV"
            >
              导出当前筛选
            </Button>
          </>
        }
      />

      <Panel title="检测记录" icon={<History size={15} />} sub={data ? `${data.total} 条` : ''} tight>
        <div className="toolbar">
          <Input
            allowClear
            prefix={<Search size={13} style={{ color: 'var(--text-tertiary)' }} />}
            placeholder="搜索文件名或模型"
            style={{ width: 220 }}
            value={keywordInput}
            onChange={(event) => setKeywordInput(event.target.value)}
          />
          <Select
            allowClear
            placeholder="全部类型"
            style={{ width: 116 }}
            value={mediaType}
            onChange={(value) => {
              setMediaType(value)
              setPage(1)
            }}
            options={[
              { value: 'image', label: '图片' },
              { value: 'video', label: '视频' },
            ]}
          />
          <Select
            allowClear
            placeholder="全部模型"
            style={{ width: 196 }}
            value={modelName}
            onChange={(value) => {
              setModelName(value)
              setPage(1)
            }}
            options={models.map((model) => ({ value: model, label: model }))}
          />
          <Select
            style={{ width: 148 }}
            value={sort}
            onChange={(value) => {
              setSort(value)
              setPage(1)
            }}
            options={SORT_OPTIONS}
          />
          <div className="toolbar-spacer" />
          {selected.length > 0 && (
            <Popconfirm
              title={`删除选中的 ${selected.length} 条记录？`}
              description="原图和结果文件会一起删除，不可恢复"
              onConfirm={() => void removeSelected()}
            >
              <Button danger icon={<Trash2 size={13} />}>
                删除选中 {selected.length} 条
              </Button>
            </Popconfirm>
          )}
          <Button onClick={() => void load()} loading={loading}>
            刷新
          </Button>
        </div>

        <Table
          className="data-table"
          rowKey="id"
          size="middle"
          loading={loading}
          columns={columns}
          dataSource={data?.items ?? []}
          scroll={{ x: 1040 }}
          rowSelection={{
            columnWidth: 48,
            selectedRowKeys: selected,
            onChange: (keys) => setSelected(keys as string[]),
          }}
          pagination={{
            current: page,
            pageSize,
            total: data?.total ?? 0,
            showSizeChanger: true,
            showQuickJumper: true,
            pageSizeOptions: [10, 20, 50, 100],
            showTotal: (total, range) =>
              `第 ${range[0]}-${range[1]} 条 / 共 ${total} 条 · ${totalPages} 页`,
            onChange: (nextPage, nextSize) => {
              setPage(nextPage)
              setPageSize(nextSize)
            },
          }}
        />
      </Panel>

      <Modal
        title={detail?.original_name ?? '记录详情'}
        open={detailOpen}
        onCancel={() => setDetailOpen(false)}
        footer={null}
        width={900}
        centered
      >
        {detail && <RecordDetail detail={detail} showOpenLink />}
      </Modal>

      <Lightbox
        open={lightboxIndex !== null}
        close={() => setLightboxIndex(null)}
        index={lightboxIndex ?? 0}
        slides={slides}
        plugins={[Zoom, Counter, Captions, Video]}
        zoom={{ maxZoomPixelRatio: 3 }}
        captions={{ showToggle: true, descriptionTextAlign: 'center' }}
        counter={{ container: { style: { top: 'auto', bottom: 0 } } }}
      />
    </div>
  )
}
