import { Fragment, useEffect, useRef, useState } from 'react'
import { CaretDown, ChatCircleDots, PaperPlaneRight } from '@phosphor-icons/react'
import { api } from './api'
import { at, name, type View } from './lifeText'
import type { components } from './schema'

type Schema = components['schemas']
type Exchange = Schema['Encounter']
type Props = { c: Exchange; v: View }
export type ChatControls = {
  draft: string
  edit: (value: string) => void
  speak: (words: string, listener: string) => void
}

export function clock(minute: number, second = 0) {
  return at(minute) + ':' + String(second).padStart(2, '0')
}

const explanations: Record<string, string> = {
  pause_limit: 'Chỉ có thể nói và đợi trong phút này. Phần còn lại chưa diễn ra.',
  check_listener: 'Lời gọi chưa khớp với người bạn chọn.',
  unsupported: 'Chỉ nhận lời trong ngoặc kép và hành động đợi trong dấu sao.',
  service_restart: 'Lượt nói bị gián đoạn khi khởi động lại.',
  interrupted: 'Lượt nói bị gián đoạn.',
}

export function PauseChat({
  v,
  c,
  disabled,
  chat,
}: Props & { disabled: boolean; chat: ChatControls }) {
  const s = c.schedule!
  const turns = s.turns.filter((t) => t.pause?.index === s.actions.length)
  const [open, setOpen] = useState(!!turns.length || !!chat.draft)
  const [selected, setSelected] = useState(s.listener ?? '')
  const feed = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (open && feed.current) feed.current.scrollTop = feed.current.scrollHeight
  }, [open, c.revision])
  const contacts = Object.keys(s.contacts)
  if (!contacts.length) return null
  const listener =
    s.due != null && s.listener
      ? s.listener
      : contacts.includes(selected)
        ? selected
        : contacts.includes(c.listener)
          ? c.listener
          : contacts[0]
  const terms = s.contacts[listener]
  const own = terms[c.actor]
  const other = terms[listener]
  const last = turns.at(-1)
  const wait = Math.min(3, 59 - s.second)
  const busy = disabled || last?.status === 'running'
  const canSpeak = s.second <= 57
  const questions = [
    'Bữa nay ai trực vậy?',
    'Đầu ca ' + own.address_term + ' có thấy ' + own.self_term + ' hông?',
    'Cuối ca ' + own.address_term + ' có thấy ' + own.self_term + ' hông?',
    'Sao biết vậy?',
    'Có mệt hông?',
  ]
  const others = s.audience.filter((id) => id !== listener && id !== c.actor)
  const say = (words: string) => chat.speak(words, listener)
  const forced = s.due != null || !!chat.draft
  return (
    <section className="pause-chat" aria-label="Trò chuyện lúc chờ">
      <button
        type="button"
        className="pause-toggle"
        aria-expanded={open || forced}
        disabled={forced}
        onClick={() => setOpen(!open)}
      >
        <ChatCircleDots size={19} /> Trò chuyện tại đây <CaretDown />
      </button>
      {(open || forced) && (
        <>
          <label>
            Nói với
            <select
              aria-label="Người nghe tại đây"
              disabled={busy || forced}
              value={listener}
              onChange={(e) => setSelected(e.target.value)}
            >
              {contacts.map((id) => (
                <option key={id} value={id}>
                  {name(v, id)}
                </option>
              ))}
            </select>
          </label>
          <small>
            Bạn xưng “{own.self_term}”, gọi “{own.address_term}”. {name(v, listener)} xưng “
            {other.self_term}”, gọi “{other.address_term}”.
          </small>
          <small>
            {others.length
              ? 'Cùng nghe có ' + others.map((id) => name(v, id)).join(', ') + '.'
              : 'Chỉ có hai người nghe.'}
          </small>
          {!!turns.length && (
            <div className="meet-feed" ref={feed} aria-live="polite">
              {turns.flatMap((t) =>
                t.steps.map((step) => (
                  <Fragment key={step.revision}>
                    {step.speech && (
                      <div className={step.speech.actor === c.actor ? 'meet-mine' : 'meet-other'}>
                        <small>
                          {name(v, step.speech.actor)} → {name(v, step.speech.target)} ·{' '}
                          {clock(s.minute, step.speech.at)}
                        </small>
                        <div>{step.speech.words}</div>
                      </div>
                    )}
                    {step.status === 'quiet' && <p>{name(v, t.pause!.listener)} im lặng.</p>}
                    {step.status === 'failed' && (
                      <p>Dịch vụ tạo lời gặp lỗi. Chưa có câu trả lời.</p>
                    )}
                  </Fragment>
                )),
              )}
            </div>
          )}
          <p className="meet-hint" role="status">
            {last?.reason
              ? (explanations[last.reason] ?? 'Lượt nói đã dừng.')
              : s.due != null
                ? 'Còn ' + (s.due - s.second) + ' giây tới lượt đáp. Bạn có thể đợi hoặc nói tiếp.'
                : !canSpeak
                  ? 'Đã hết thời gian trò chuyện trong phút này.'
                  : 'Có thể trò chuyện đến ' +
                    clock(s.minute, 59) +
                    '. Quyết định bên dưới vẫn đang chờ bạn.'}
          </p>
          {canSpeak && (
            <div className="meet-prompts">
              {questions.map((q) => (
                <button
                  type="button"
                  key={q}
                  disabled={busy || !!chat.draft}
                  onClick={() => chat.edit('“' + q + '” *Đợi ' + wait + ' giây.*')}
                >
                  {q}
                </button>
              ))}
            </div>
          )}
          {(canSpeak || s.due != null) && (
            <form
              onSubmit={(e) => {
                e.preventDefault()
                if (!busy && chat.draft.trim()) say(chat.draft)
              }}
            >
              {canSpeak && (
                <textarea
                  aria-label="Lời nói tại đây"
                  maxLength={3000}
                  rows={2}
                  value={chat.draft}
                  disabled={busy}
                  onChange={(e) => chat.edit(e.target.value)}
                  placeholder={'“Chào ' + own.address_term + '.” *Đợi ' + wait + ' giây.*'}
                />
              )}
              <div className="meet-row">
                <button
                  disabled={busy || !!chat.draft.trim()}
                  type="button"
                  onClick={() => say('*Đợi ' + wait + ' giây.*')}
                >
                  Đợi {wait} giây
                </button>
                {canSpeak && (
                  <button className="life-primary" disabled={busy || !chat.draft.trim()}>
                    <PaperPlaneRight /> Gửi lời
                  </button>
                )}
              </div>
            </form>
          )}
        </>
      )}
    </section>
  )
}

export function HeardDuringDay({ v, c, person }: Props & { person: string }) {
  const [rows, setRows] = useState<Schema['ScheduleLine'][]>()
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let active = true
    void api<Schema['ScheduleLine'][]>('encounters/' + c.id + '/schedule/speech/' + person)
      .then((items) => {
        if (active) setRows(items)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
    }
  }, [c.id, person])
  return (
    <section className="day-heard">
      <b>Lời {name(v, person)} nghe được</b>
      {failed ? (
        <p role="alert">Chưa tải được lời thoại.</p>
      ) : !rows ? (
        <p>Đang tải…</p>
      ) : !rows.length ? (
        <p>Chưa nghe câu nào.</p>
      ) : (
        rows.map((r, i) => (
          <p key={i}>
            <time>
              Ngày {r.day} · {clock(r.minute, r.at)}
            </time>{' '}
            · {name(v, r.actor)} “{r.words}”
          </p>
        ))
      )}
    </section>
  )
}

function sourceNote(step: Schema['EncounterStep']) {
  if (step.decision === 'no_evidence') return 'Im lặng · Chưa có thông tin có thể chia sẻ'
  const packet = step.writer?.packet
  if (!packet || typeof packet !== 'object' || !('evidence' in packet)) return null
  const e = packet.evidence
  if (!e || typeof e !== 'object' || !('day' in e) || !('minute' in e)) return null
  if (typeof e.minute !== 'number' || typeof e.day !== 'number') return null
  const stamp = ' · Ngày ' + e.day + ' · '
  if ('kind' in e && e.kind === 'board') return 'Bảng phân ca' + stamp + at(e.minute)
  if (!('channel' in e)) return null
  if (e.channel === 'sight') return 'Tự quan sát' + stamp + at(e.minute)
  if (
    e.channel === 'speech' &&
    'source' in e &&
    'second' in e &&
    typeof e.source === 'string' &&
    typeof e.second === 'number'
  ) {
    return 'Nghe kể · ' + e.source + stamp + clock(e.minute, e.second)
  }
  return null
}

export function PauseTrace({ v, c }: Props) {
  return (
    <details className="day-trace">
      <summary>Nhật ký quản trò · Lời thoại</summary>
      {c.schedule!.turns.map((turn) => (
        <details key={turn.id}>
          <summary>
            Ngày {turn.pause!.day} · {at(turn.pause!.minute)} · {name(v, turn.pause!.listener)} ·{' '}
            {turn.cursor}/{turn.plan.length} bước
          </summary>
          {turn.steps.map((step) => {
            const origin = sourceNote(step)
            return (
              <div key={step.revision}>
                {step.speech && (
                  <p>
                    {clock(turn.pause!.minute, step.speech.at)} · {name(v, step.speech.actor)} “
                    {step.speech.words}”
                  </p>
                )}
                {!!step.audience?.length && (
                  <small>Cùng nghe · {step.audience.map((id) => name(v, id)).join(', ')}</small>
                )}
                {origin && <small>{origin}</small>}
                {step.writer && (
                  <small>
                    {step.writer.source === 'local_model'
                      ? 'Model nội bộ'
                      : step.writer.source === 'approved_line'
                        ? 'Câu dự phòng đã kiểm tra'
                        : 'Lỗi dịch vụ'}
                  </small>
                )}
              </div>
            )
          })}
          <details>
            <summary>Kế hoạch, ngữ cảnh và kết quả</summary>
            <pre>{JSON.stringify(turn, null, 2)}</pre>
          </details>
        </details>
      ))}
    </details>
  )
}
