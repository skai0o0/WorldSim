import { useEffect, useState } from 'react'
import { CaretDown, Check, FlowArrow, X, XCircle } from '@phosphor-icons/react'
import { api, stages, type Message, type Trace } from './api'
import { modelName, reasoningName } from './ModelSettings'

const stateLabels: Record<string, string> = {
  running: 'Đang chạy',
  completed: 'Hoàn tất',
  failed: 'Thất bại',
  cancelled: 'Đã dừng',
  interrupted: 'Gián đoạn',
  skipped: 'Bỏ qua',
}
const descriptions = [
  'Kiểm tra phiên, mã gửi và phiên bản hội thoại.',
  'Chỉ lấy các lượt trước đã hoàn tất và tin nhắn hiện tại.',
  'Cấu hình dùng cho riêng lượt này.',
  'Tách văn bản công khai khỏi phần suy luận.',
  'Kiểm tra nội dung và tín hiệu kết thúc.',
  'Lưu câu trả lời và tăng phiên bản cùng lúc.',
]
const duration = (ms: number | null) =>
  ms === null ? '…' : ms >= 1000 ? (ms / 1000).toFixed(2) + ' s' : ms + ' ms'

function StageInfo({ info }: { info: Record<string, unknown> }) {
  const labels: Record<string, string> = {
    revision: 'Phiên bản',
    characters: 'Ký tự',
    omitted_count: 'Đã lược bớt',
    template: 'Chỉ dẫn',
    model: 'Model yêu cầu',
    reported_model: 'Model phản hồi',
    upstream_provider: 'Nhà cung cấp',
    request_id: 'Mã yêu cầu',
    reasoning: 'Mức suy luận',
    reasoning_seen: 'Đã nhận tín hiệu suy luận',
    budget: 'Token dành cho suy luận',
    endpoint: 'Máy chủ',
    codec: 'Giao thức',
    cached_tokens: 'Token đã lưu đệm',
    cost_usd: 'Chi phí (USD)',
    billing_source: 'Nguồn chi phí',
    max_tokens: 'Giới hạn token',
    first_text_ms: 'Có chữ đầu tiên',
    prompt_tokens: 'Token đầu vào',
    completion_tokens: 'Token đầu ra',
    reasoning_tokens: 'Token suy luận',
    total_tokens: 'Tổng token',
    finish_reason: 'Kết thúc',
    public_only: 'Chỉ có lời đáp',
    error: 'Mã lỗi',
    reason: 'Lý do',
  }
  return (
    <>
      <dl>
        {Object.entries(labels).map(([key, label]) => {
          const value = info[key]
          if (value == null)
            return key === 'cost_usd' && key in info ? (
              <div key={key}>
                <dt>{label}</dt>
                <dd>Chưa có số liệu</dd>
              </div>
            ) : null
          const display =
            key === 'first_text_ms'
              ? duration(Number(value))
              : typeof value === 'boolean'
                ? value
                  ? 'Có'
                  : 'Không'
                : key === 'reasoning'
                  ? reasoningName(String(value))
                  : String(value)
          return (
            <div key={key}>
              <dt>{label}</dt>
              <dd>{display}</dd>
            </div>
          )
        })}
      </dl>
      <details>
        <summary>Dữ liệu JSON</summary>
        <pre>{JSON.stringify(info, null, 2)}</pre>
      </details>
    </>
  )
}

export default function Inspector({
  id,
  messages,
  tick,
  close,
}: {
  id?: string
  messages: Message[]
  tick: string
  close: () => void
}) {
  const [trace, setTrace] = useState<Trace>()
  const [failed, setFailed] = useState(false)
  const [open, setOpen] = useState(4)
  useEffect(() => {
    if (!id) return
    let active = true
    setFailed(false)
    api<Trace>('turns/' + id + '/trace')
      .then((data) => {
        if (active) setTrace(data)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
    }
  }, [id, tick])
  const rows = trace?.turn_id === id ? trace : undefined
  const number = messages.filter((m) => m.role === 'user').findIndex((m) => m.turn_id === id) + 1
  return (
    <aside className="inspector" aria-label="Luồng xử lý">
      <header>
        <FlowArrow size={20} weight="bold" />
        <strong>Luồng xử lý</strong>
        <button className="icon" aria-label="Đóng luồng xử lý" onClick={close}>
          <X />
        </button>
      </header>
      <section className="trace-body">
        {failed && <p role="alert">Chưa tải được dữ liệu lượt này.</p>}
        {rows ? (
          <div className="trace-title">
            <b>
              Lượt {number} · {stateLabels[rows.status]}
            </b>
            <span>{duration(rows.duration_ms)}</span>
          </div>
        ) : (
          <p className="muted">{id ? 'Đang tải…' : 'Gửi tin nhắn để theo dõi từng bước.'}</p>
        )}
        {stages.map((label, i) => {
          const stage = rows?.stages[i]
          const selected = open === i + 1
          const status = stage?.status || 'waiting'
          const ids = stage?.details.message_ids
          const included = Array.isArray(ids) ? messages.filter((m) => ids.includes(m.id)) : []
          return (
            <div key={label} className={'step ' + status}>
              <button aria-expanded={selected} onClick={() => setOpen(selected ? 0 : i + 1)}>
                <span className="step-index">
                  {status === 'completed' ? (
                    <Check weight="bold" />
                  ) : status === 'failed' ? (
                    <XCircle />
                  ) : (
                    i + 1
                  )}
                </span>
                <span>{label}</span>
                <small>
                  {stage
                    ? status === 'completed'
                      ? duration(stage.duration_ms)
                      : stateLabels[status]
                    : ''}
                </small>
                <CaretDown size={13} />
              </button>
              {selected && (
                <div className="step-detail">
                  <p>{descriptions[i]}</p>
                  {included.map((m) => (
                    <div key={m.id} className="evidence">
                      <b>{m.role === 'user' ? 'Bạn' : modelName(m.model)}</b> {m.content}
                    </div>
                  ))}
                  {stage && <StageInfo info={stage.details} />}
                </div>
              )}
            </div>
          )
        })}
      </section>
    </aside>
  )
}
