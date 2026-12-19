import { useEffect, useRef, useState } from 'react'
import { ArrowLeft, ChatCircleText, CaretDown, PaperPlaneRight } from '@phosphor-icons/react'
import { api, ApiError, issue } from './api'
import { activity, at, money, name, place, type View } from './lifeText'
import { describeMeal, describeNotice, EncounterChoice, Receipts } from './EncounterChoice'
import { ContinueDay, DaySchedule } from './DaySchedule'
import { clock as scheduleClock } from './PauseChat'
import type { components } from './schema'
import './encounter.css'

type Schema = components['schemas']
type Exchange = Schema['Encounter']
type Ref = Schema['EncounterRef']
type Props = {
  v: View
  actor: string
  disabled: boolean
  seek: (minute: number) => void
}

const reasons: Record<string, string> = {
  unsupported: 'Chỉ nhận lời nói trong ngoặc kép và hành động đợi. Phần còn lại chưa diễn ra.',
  minute_boundary: 'Đã chạm giới hạn của phút này. Hãy chọn một mốc khác trong khu phố.',
  listener_left: 'Người nghe đã rời chỗ. Cuộc trò chuyện dừng ở đây.',
  actor_required: 'Đã dừng trước hành động tiếp theo của bạn. Nhánh này không tự quyết thay bạn.',
  schedule: 'Đã khép lại cuộc trò chuyện để tiếp tục sinh hoạt.',
  schedule_unavailable: 'Chưa thể đi tiếp. Hãy giải quyết lượt đang chờ trước.',
  reply_pending: 'Còn một lời đáp đang chờ. Hãy đợi hoặc nói tiếp với người đó.',
  today: 'Lịch trực hôm nay',
  today_source: 'Nguồn tin về ca hôm nay',
  arrival: 'Có mặt đầu ca',
  arrival_source: 'Quan sát đầu ca',
  checkout: 'Có mặt cuối ca',
  checkout_source: 'Quan sát cuối ca',
  day_end: 'Đã đến cuối ngày.',
  encounter_ended: 'Cuộc trò chuyện này đã kết thúc. Bạn có thể mở lại để xem.',
  decision_changed: 'Diễn biến không khớp với dữ liệu đã lưu. Lựa chọn chưa được áp dụng.',
  choice_required: 'Đang chờ bạn quyết định.',
  check_listener: 'Lời gọi chưa khớp người nghe. Kiểm tra lại trước khi nói.',
  out_of_range: 'Hai người cần cùng ở một nơi và đang thức.',
  missing_address: 'Cặp này chưa có đủ cách xưng hô.',
  invalid_terms: 'Hãy kiểm tra cách xưng hô của hai người trong thiết kế.',
  invalid_plan: 'Mỗi lượt nhận từ 1 đến 24 bước.',
  private: 'Giữ chuyện riêng',
  space_requested: 'Tôn trọng lời đề nghị im lặng',
  occupied: 'Chưa muốn trò chuyện',
  no_evidence: 'Thiếu căn cứ để trả lời trước mọi người',
  already_spoken: 'Đã trả lời',
  unclear: 'Chưa rõ ý',
  gate: 'Cửa từng khóa',
  gate_source: 'Nguồn tin về cửa',
  roster: 'Lịch trực ngày mai',
  board_source: 'Nguồn tin về ca trực',
  activity: 'Việc đang làm',
  condition: 'Tình trạng hiện tại',
  greet: 'Chào hỏi',
  acknowledge: 'Đáp lời cảm ơn',
}
const status: Record<string, string> = {
  quiet: 'Im lặng',
  scheduled: 'Chờ lên tiếng',
  spoken: 'Đã nói',
  wait: 'Đã đợi',
  decision: 'Đã chọn',
  failed: 'Lỗi sinh lời',
}
const explain = (reason: string | null) => (reason && reasons[reason]) || issue(reason)
const message = (error: unknown) => explain(error instanceof ApiError ? error.message : null)
const clock = (c: Ref, seconds: number) =>
  at(c.minute + Math.floor(seconds / 60)) + ':' + String(seconds % 60).padStart(2, '0')
const identify = (v: View, c: Ref) => name(v, c.actor) + ' → ' + name(v, c.listener)
const questions = [
  'Đang làm gì vậy?',
  'Có mệt hông?',
  'Ngày mai ai trực vậy?',
  'Sáng nay cửa có khóa không?',
  'Sao biết vậy?',
]
const wait = '*Tôi đợi 3 giây.*'

function Inspect({ v, c }: { v: View; c: Exchange }) {
  const [person, setPerson] = useState(c.listener)
  const [observed, setObserved] = useState<Schema['Spoken'][] | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setObserved(null)
    setError('')
    void api<Schema['Spoken'][]>('encounters/' + c.id + '/observations/' + person)
      .then((lines) => {
        if (active) setObserved(lines)
      })
      .catch((err) => {
        if (active) setError(message(err))
      })
    return () => {
      active = false
    }
  }, [c.id, c.revision, person])
  return (
    <div className="meet-inspect">
      <b>Ai nghe được gì?</b>
      <select
        aria-label="Góc nghe"
        value={person}
        onChange={(e) => {
          setObserved(null)
          setPerson(e.target.value)
        }}
      >
        {v.package.people.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>
      {error ? (
        <p role="alert">{error}</p>
      ) : observed?.length === 0 ? (
        <p>Chưa nghe câu nào.</p>
      ) : (
        observed?.map((s, i) => (
          <p key={i}>
            <time>{clock(c, s.at)}</time> · <b>{name(v, s.actor)}</b> “{s.words}”
          </p>
        ))
      )}
      {v.package.exchange?.day === c.day + 1 && (
        <Receipts key={'shifts-' + person} v={v} c={c} person={person} topic="shifts" />
      )}
      {c.meal_cash != null && (
        <Receipts key={'meals-' + person} v={v} c={c} person={person} topic="meals" />
      )}
      <h4>Nhật ký quản trò · Bản gốc {c.source_revision}</h4>
      {c.turns.map((turn, i) => (
        <details key={turn.id}>
          <summary>
            Lượt {i + 1} · {turn.cursor}/{turn.plan.length} bước
          </summary>
          <p>{turn.command}</p>
          {turn.steps.map((step) => (
            <div key={step.revision}>
              <b>
                +{step.elapsed} giây · {status[step.status]}
              </b>
              {step.decision && ' · ' + reasons[step.decision]}
              {step.superseded && ' · Hủy lời đáp đang chờ'}
              {step.speech && (
                <small>
                  Đã nghe lúc {clock(c, step.speech.at)} ·{' '}
                  {step.audience?.map((id) => name(v, id)).join(', ')}
                </small>
              )}
              {!!step.unspent && <small>Còn {step.unspent} giây chưa đợi.</small>}
              {step.notices?.map((row) => (
                <small key={'notice-' + row.number}>
                  {clock(c, (row.minute - c.minute) * 60)} · {describeNotice(v, row)}
                </small>
              ))}
              {step.cash_change != null && (
                <small>Thay đổi tiền mặt · {money(step.cash_change)}</small>
              )}
              {step.outcomes?.map((row) => (
                <small key={row.number}>{describeMeal(v, c.actor, row)}</small>
              ))}
              {step.writer && (
                <small>
                  {step.writer.source === 'approved_line'
                    ? 'Câu dự phòng đã kiểm tra'
                    : step.writer.source === 'local_model'
                      ? 'Model nội bộ'
                      : 'Lỗi dịch vụ'}
                  {typeof step.writer.duration_ms === 'number' &&
                    ' · ' + step.writer.duration_ms + ' ms'}
                </small>
              )}
            </div>
          ))}
          <details>
            <summary>Kế hoạch, ngữ cảnh và kết quả</summary>
            <pre>{JSON.stringify(turn, null, 2)}</pre>
          </details>
        </details>
      ))}
    </div>
  )
}

function StepLog({ v, c, step }: { v: View; c: Exchange; step: Schema['EncounterStep'] }) {
  const speech = step.speech
  const changes = (step.presence ?? []).map((change) => {
    const movement = (ids: string[], verb: string) =>
      ids.length ? ids.map((id) => name(v, id)).join(', ') + ' ' + verb + '. ' : ''
    return {
      at: change.at,
      node: (
        <p key={change.at}>
          <time>{clock(c, change.at)}</time> · {movement(change.joined, 'đến')}
          {movement(change.left, 'rời đi')}
        </p>
      ),
    }
  })
  for (const row of step.notices ?? []) {
    const at = (row.minute - c.minute) * 60
    changes.push({
      at,
      node: (
        <p className="meet-notice" key={'notice-' + row.number}>
          <time>{clock(c, at)}</time> · {describeNotice(v, row)}
        </p>
      ),
    })
  }
  const options: Record<string, string> = {
    unread: 'Tin nhắn vẫn chưa đọc.',
    later: 'Sẽ nhắc lại sau 5 phút.',
    no_reply: 'Bạn không trả lời tin nhắn.',
    skip_request: 'Bạn không gửi lời nhờ đổi ca.',
    submit: 'Bạn đã gửi đề nghị đổi ca cho quản lý.',
    withhold: 'Bạn không gửi đề nghị đổi ca cho quản lý.',
    accept_cover: 'Bạn chọn nhận làm thay. Tin nhắn sẽ gửi sau 1 phút.',
    decline_cover: 'Bạn chọn từ chối. Tin nhắn sẽ gửi sau 1 phút.',
  }
  if (step.option && options[step.option] && !step.notices?.length)
    changes.push({
      at: step.elapsed,
      node: (
        <p key="option">
          <time>{clock(c, step.elapsed)}</time> · {options[step.option]}
        </p>
      ),
    })
  if (speech)
    changes.push({
      at: speech.at,
      node: (
        <div className={speech.actor === c.actor ? 'meet-mine' : 'meet-other'} key="speech">
          <small>
            {name(v, speech.actor)} · {clock(c, speech.at)}
          </small>
          <div>{speech.words}</div>
        </div>
      ),
    })
  if (step.outcomes?.length || step.option === 'discard')
    changes.push({
      at: step.elapsed,
      node: (
        <p key="meal">
          <time>{clock(c, step.elapsed)}</time> ·{' '}
          {step.option === 'discard'
            ? 'Đã bỏ phần còn lại.'
            : step.outcomes?.map((row) => describeMeal(v, c.actor, row)).join(' ')}
        </p>
      ),
    })
  if (step.status === 'failed')
    changes.push({
      at: step.due ?? step.elapsed,
      node: (
        <p key="error" role="alert">
          Không có lời đáp do lỗi dịch vụ. {explain(step.reason ?? null)}
        </p>
      ),
    })
  return changes.sort((a, b) => a.at - b.at).map((item) => item.node)
}

function Conversation({ v, initial, leave }: { v: View; initial: Exchange; leave: () => void }) {
  const [c, setC] = useState(initial)
  const [draft, setDraft] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [inspect, setInspect] = useState(false)
  const [retry, setRetry] = useState<Schema['SceneCommand'] | Schema['ScheduleSpeech']>()
  const [dayRetry, setDayRetry] = useState<Schema['ScheduleCommand']>()
  const [history, setHistory] = useState(false)
  const panel = useRef<HTMLDivElement>(null)
  const feed = useRef<HTMLDivElement>(null)
  const path = 'encounters/' + c.id
  const running =
    c.turns.some((t) => t.status === 'running') ||
    !!c.schedule?.turns.some((t) => t.status === 'running')
  const locked = busy || running || !!dayRetry
  const terms = c.address[c.listener]
  const own = c.address[c.actor]
  const others = c.audience.filter((id) => id !== c.actor && id !== c.listener)
  const latest = c.turns.at(-1)
  const ended = !!c.ended
  const unspent = latest?.steps.at(-1)?.unspent
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight
  }, [c, history])
  useEffect(() => {
    if (!running || busy || error) return
    let active = true
    const timer = window.setTimeout(() => {
      void api<Exchange>(path)
        .then((data) => {
          if (active) setC(data)
        })
        .catch((e) => {
          if (active) setError(message(e))
        })
    }, 850)
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [path, running, busy, c, error])
  async function continueDay(action: string) {
    if (busy || running || retry || draft.trim()) return
    const command = dayRetry ?? { id: crypto.randomUUID(), expected_revision: c.revision, action }
    setBusy(true)
    setError('')
    try {
      const data = await api<Exchange>(path + '/schedule', command)
      setC(data)
      setDayRetry(undefined)
      requestAnimationFrame(() =>
        panel.current?.querySelector('.meal-choice')?.scrollIntoView({ block: 'nearest' }),
      )
    } catch (e) {
      if (e instanceof ApiError && e.status < 500) {
        setDayRetry(undefined)
        if (e.status === 409) setC(await api<Exchange>(path).catch(() => c))
      } else setDayRetry(command)
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  const retryDay = dayRetry && (
    <button type="button" disabled={busy} onClick={() => void continueDay(dayRetry.action)}>
      Thử lại lựa chọn
    </button>
  )
  async function send(text: string, listener?: string) {
    if (locked || !text.trim()) return
    const cmd = retry ?? {
      id: crypto.randomUUID(),
      expected_revision: c.revision,
      text,
      ...(listener ? { listener } : {}),
    }
    setBusy(true)
    setError('')
    try {
      const data = await api<Exchange>(
        path + ('listener' in cmd ? '/schedule/speech' : '/turns'),
        cmd,
      )
      setC(data)
      setRetry(undefined)
      if (cmd.text === draft) setDraft('')
    } catch (e) {
      if (e instanceof ApiError && e.status < 500) {
        setRetry(undefined)
        if (e.status === 409) setC(await api<Exchange>(path).catch(() => c))
      } else setRetry(cmd)
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  if (c.schedule && !history)
    return (
      <div className="meet-chat" ref={panel}>
        <DaySchedule
          v={v}
          c={c}
          disabled={locked || !!retry}
          chat={{ draft, edit: setDraft, speak: (words, listener) => void send(words, listener) }}
          choose={(action) => void continueDay(action)}
          leave={leave}
          history={() => setHistory(true)}
        />
        {error && <p role="alert">{error}</p>}
        {retry && (
          <button type="button" disabled={locked} onClick={() => void send(retry.text)}>
            Thử lại lượt này
          </button>
        )}
        {retryDay}
      </div>
    )
  return (
    <div className="meet-chat" ref={panel}>
      <div className="meet-row">
        <button disabled={busy} onClick={leave}>
          <ArrowLeft /> Các cuộc trò chuyện
        </button>
        {c.schedule && <button onClick={() => setHistory(false)}>Trở lại sinh hoạt</button>}
        <span>
          Nhánh riêng · Ngày {c.day} · <time>{c.clock.slice(11, 19)}</time> · {place(v, c.place)}
        </span>
      </div>
      <h3>
        {name(v, c.actor)} nói với {name(v, c.listener)}
      </h3>
      <small>
        Bạn xưng “{own.self_term}”, gọi {name(v, c.listener)} là “{own.address_term}”.{' '}
        {name(v, c.listener)} xưng “{terms.self_term}”, gọi bạn là “{terms.address_term}”.
      </small>
      {!ended && (
        <small>
          {others.length
            ? 'Cùng nghe có ' + others.map((id) => name(v, id)).join(', ') + '.'
            : 'Chỉ có hai người nghe.'}
        </small>
      )}
      <details className="meet-people">
        <summary>Trạng thái tại {c.clock.slice(11, 19)}</summary>
        {c.meal_cash != null && (
          <small>
            Tiền của {name(v, c.actor)} trong bữa trưa · {money(c.meal_cash)}
          </small>
        )}
        {Object.entries(c.cards).map(([id, card]) => (
          <div key={id}>
            <b>{name(v, id)}</b> · {activity[card.activity]} · {card.condition}
            <small>{card.outfit}</small>
            <small>
              {card.posture} · Hướng nhìn {card.gaze.toLocaleLowerCase('vi')} · Tay{' '}
              {card.hands.toLocaleLowerCase('vi')} · Biểu cảm{' '}
              {card.expression.toLocaleLowerCase('vi')}
            </small>
          </div>
        ))}
      </details>
      <div className="meet-feed" ref={feed} role="log" aria-label="Lời đã nói">
        {!c.turns.length && (
          <p>Bạn đang vào vai {name(v, c.actor)}. Chọn một câu gợi ý hoặc tự viết lời mở đầu.</p>
        )}
        {c.turns.flatMap((turn) =>
          turn.steps.map((step) => <StepLog v={v} c={c} step={step} key={step.revision} />),
        )}
      </div>
      {c.choice ? (
        <EncounterChoice
          v={v}
          c={c}
          disabled={locked || !!retry}
          send={(text) => void send(text)}
        />
      ) : (
        <div role="status" className="meet-hint">
          {locked
            ? 'Đang xử lý lượt…'
            : c.ended
              ? explain(c.ended) + (unspent ? ' Còn ' + unspent + ' giây chưa đợi.' : '')
              : latest?.reason
                ? explain(latest.reason)
                : c.due != null
                  ? 'Còn ' +
                    (c.due - c.elapsed) +
                    ' giây tới lượt đáp. Bạn có thể nói tiếp hoặc đợi.'
                  : latest?.steps.at(-1)?.status === 'quiet' ||
                      (latest?.steps.some((step) => step.speech) &&
                        latest.steps.filter((step) => step.speech).at(-1)?.status === 'quiet')
                    ? name(v, c.listener) + ' im lặng.'
                    : 'Thời gian chỉ trôi khi bạn đợi. Mỗi lần có thể đợi tối đa 60 phút.'}
        </div>
      )}
      {!ended && !c.choice && (
        <div className="meet-prompts">
          {questions.map((q) => (
            <button
              key={q}
              disabled={locked || !!retry || !!draft.trim()}
              onClick={() => setDraft('"' + q + '" ' + wait)}
            >
              {q}
            </button>
          ))}
        </div>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (!c.choice && !ended) void send(draft)
        }}
      >
        {!ended && !c.choice && (
          <textarea
            rows={2}
            aria-label="Lời của bạn"
            maxLength={3000}
            placeholder={'"Đang làm gì vậy?" *Tôi đợi 3 giây.*'}
            value={draft}
            disabled={locked || !!retry}
            onChange={(e) => setDraft(e.target.value)}
          />
        )}
        {error && <p role="alert">{error}</p>}
        <div className="meet-row">
          <button type="button" aria-expanded={inspect} onClick={() => setInspect(!inspect)}>
            Luồng dữ liệu <CaretDown />
          </button>
          {!ended && (!c.choice || retry) && (
            <span className="meet-controls">
              {retry ? (
                <button type="button" onClick={() => void send(retry.text)} disabled={locked}>
                  Thử lại lượt này
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    disabled={locked || !!draft.trim()}
                    onClick={() => void send(wait)}
                  >
                    Đợi 3 giây
                  </button>
                  <button
                    type="button"
                    disabled={locked || !!draft.trim()}
                    onClick={() => void send('*Tôi đợi 1 phút.*')}
                  >
                    Đợi 1 phút
                  </button>
                  <button className="life-primary" disabled={locked || !draft.trim()}>
                    <PaperPlaneRight /> Gửi
                  </button>
                </>
              )}
            </span>
          )}
        </div>
      </form>
      {inspect && <Inspect v={v} c={c} />}
      {c.can_continue && (
        <ContinueDay
          day={c.day}
          disabled={locked || !!draft.trim() || !!retry}
          choose={(action) => void continueDay(action)}
        />
      )}
      {retryDay}
    </div>
  )
}

function Picker({
  v,
  actor,
  disabled,
  seek,
  open,
  busy,
}: {
  open: (id: string, origin?: Schema['StartEncounter']) => Promise<void>
  busy: boolean
} & Props) {
  const [role, setRole] = useState(actor)
  const [target, setTarget] = useState('')
  const [list, setList] = useState<Ref[]>([])
  const [error, setError] = useState('')
  const pending = useRef<Schema['StartEncounter'] | undefined>(undefined)
  useEffect(() => {
    let active = true
    void api<Ref[]>('worlds/' + v.id + '/encounters')
      .then((items) => {
        if (active) setList(items)
      })
      .catch((e) => {
        if (active) setError(message(e))
      })
    return () => {
      active = false
    }
  }, [v.id])
  const people = v.package.people.filter((p) => {
    const card = v.cards[p.id]
    return v.minute < 1440 && card.place && !['walk', 'sleep', 'waiting'].includes(card.activity)
  })
  const listeners = (id: string) =>
    people.filter(
      (p) =>
        p.id !== id &&
        v.cards[id].place === v.cards[p.id].place &&
        Object.hasOwn(v.cards[id].ties, p.id) &&
        Object.hasOwn(v.cards[p.id].ties, id),
    )
  const options = people.filter((p) => listeners(p.id).length)
  const selected = options.find((p) => p.id === role) ?? options[0]
  const others = selected ? listeners(selected.id) : []
  const listener = others.find((p) => p.id === target) ?? others[0]
  function start() {
    const prev = pending.current
    const params = {
      expected_revision: v.revision,
      state_hash: v.state_hash,
      day: v.day,
      minute: v.minute,
      actor: selected.id,
      listener: listener.id,
    }
    const id =
      prev && Object.entries(params).every(([key, x]) => prev[key as keyof typeof params] === x)
        ? prev.id
        : crypto.randomUUID()
    pending.current = { id, ...params }
    void open(id, pending.current)
  }
  return (
    <>
      <div className="meet-row">
        <span>
          Chọn hai người ở cùng một nơi. Khi bạn đợi, cư dân vẫn sinh hoạt theo giờ của khu phố.
          Cuộc trò chuyện được lưu riêng.
        </span>
        {v.minute !== 720 && v.package.exchange?.day === v.day + 1 && (
          <button onClick={() => seek(720)} disabled={disabled || busy}>
            Trước khi đọc tin · 12:00
          </button>
        )}
        {v.minute !== 736 && (
          <button onClick={() => seek(736)} disabled={disabled || busy}>
            Đến 12:16
          </button>
        )}
        {v.minute !== 759 && (
          <button onClick={() => seek(759)} disabled={disabled || busy}>
            Trước bữa trưa · 12:39
          </button>
        )}
      </div>
      {selected && listener ? (
        <div className="meet-pick">
          <label>
            Bạn vào vai
            <select
              value={selected.id}
              disabled={busy}
              onChange={(e) => {
                setRole(e.target.value)
                setTarget('')
              }}
            >
              {options.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Nói với
            <select value={listener.id} disabled={busy} onChange={(e) => setTarget(e.target.value)}>
              {others.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <span>
            {at(v.minute)} · {place(v, v.cards[selected.id].place)}
          </span>
          <button className="life-primary" disabled={disabled || busy} onClick={start}>
            Bắt đầu trò chuyện
          </button>
        </div>
      ) : (
        <p>
          {v.minute === 1440
            ? 'Chọn một phút trong ngày để gặp cư dân.'
            : 'Lúc này chưa có hai người cùng thức, ở gần nhau và có đủ cách xưng hô. Hãy thử một mốc khác.'}
        </p>
      )}
      {error && <p role="alert">{error}</p>}
      {list.length > 0 && (
        <div className="meet-history">
          <b>Mở lại cuộc trò chuyện</b>
          {list.map((item, i) => (
            <button key={item.id} disabled={busy} onClick={() => void open(item.id)}>
              {identify(v, item)} · Ngày {item.schedule_day ?? item.day} ·{' '}
              {item.schedule_minute == null
                ? clock(item, item.elapsed)
                : scheduleClock(item.schedule_minute, item.schedule_second ?? 0) +
                  ' · Sinh hoạt'}{' '}
              · #{list.length - i}
            </button>
          ))}
        </div>
      )}
    </>
  )
}

export default function EncounterPanel(props: Props) {
  const { v } = props
  const key = 'worldsim.encounter.' + v.id
  const [saved] = useState(() => localStorage.getItem(key))
  const [expanded, setExpanded] = useState(!!saved)
  const [initial, setInitial] = useState<Exchange>()
  const [busy, setBusy] = useState(!!saved)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!saved) return
    let active = true
    void api<Exchange>('encounters/' + saved)
      .then((data) => {
        if (active && data.world_id === v.id) setInitial(data)
      })
      .catch((e) => {
        if (active) setError(message(e))
      })
      .finally(() => {
        if (active) setBusy(false)
      })
    return () => {
      active = false
    }
  }, [saved, v.id])
  async function open(id: string, origin?: Schema['StartEncounter']) {
    setBusy(true)
    setError('')
    try {
      const data = await api<Exchange>(
        origin ? 'worlds/' + v.id + '/encounters' : 'encounters/' + id,
        origin,
      )
      if (data.world_id !== v.id) throw new ApiError(404, 'not_found')
      setInitial(data)
      localStorage.setItem(key, data.id)
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="meet">
      <button
        className="meet-toggle"
        aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}
      >
        <ChatCircleText size={20} /> Trò chuyện với cư dân <CaretDown />
      </button>
      <div hidden={!expanded}>
        {error && <p role="alert">{error}</p>}
        {busy && <p role="status">Đang mở cuộc trò chuyện…</p>}
        {initial ? (
          <Conversation
            key={initial.id}
            v={v}
            initial={initial}
            leave={() => {
              localStorage.removeItem(key)
              setInitial(undefined)
            }}
          />
        ) : (
          expanded && <Picker {...props} open={open} busy={busy} />
        )}
      </div>
    </section>
  )
}
