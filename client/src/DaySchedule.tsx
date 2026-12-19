import { useEffect, useState } from 'react'
import { ArrowLeft, Clock, MapPin, Moon, Sun, Wallet } from '@phosphor-icons/react'
import { api } from './api'
import { labels } from './EncounterChoice'
import { clock, HeardDuringDay, PauseChat, PauseTrace, type ChatControls } from './PauseChat'
import { activity, at, money, name, place, recall, status, type View } from './lifeText'
import type { components } from './schema'

type Schema = components['schemas']
type Exchange = Schema['Encounter']
type Row = Schema['ScheduleRecord']
type Prompt = Schema['ScheduleQuestion']
type Handlers = { disabled: boolean; choose: (option: string) => void }

const buttonText: Record<string, string> = {
  ...labels,
  start: 'Khép lại cuộc trò chuyện',
  go_home: 'Về nhà',
  go_work: 'Đi làm',
  stay_home: 'Ở nhà',
  wait_gate: 'Chờ mở cửa',
  turn_back: 'Quay về nhà',
  study: 'Học',
  craft: 'Làm việc riêng',
  savings: 'Để dành 20.000 đ',
  rest: 'Nghỉ ngơi',
  sleep: 'Ngủ đến 06:30',
  tell: 'Kể lại',
  quiet: 'Không nói gì',
  thank: 'Cảm ơn',
  attend: 'Dự cuộc hẹn',
  skip_appointment: 'Không tham dự',
}

function question(v: View, q: Prompt) {
  const other = name(v, q.other)
  const prompts: Record<string, string> = {
    order: 'Bạn có mua cơm trưa không?',
    offer: other + ' chưa có phần. Bạn muốn chia cơm không?',
    receive: 'Bạn có nhận phần cơm ' + other + ' mời không?',
    inbox: 'Bạn muốn mở tin nhắn không?',
    cover_reply: other + ' nhờ bạn trực thay ngày mai. Bạn trả lời sao?',
    cover_busy: 'Mai bạn có ca rồi. Bạn muốn trả lời ' + other + ' không?',
    request: 'Bạn muốn nhờ ' + other + ' trực thay ngày mai không?',
    submission: other + ' nhận lời rồi. Gửi quản lý duyệt không?',
    review: 'Bạn có duyệt cho ' + other + ' trực thay ' + name(v, q.worker) + ' ngày mai không?',
    commute: q.other ? 'Bạn có đi trực thay ' + other + ' không?' : 'Bạn có đi làm hôm nay không?',
    return: 'Hết ca rồi. Bạn về nhà chứ?',
    evening: 'Tối nay bạn muốn làm gì?',
    night: 'Bạn muốn đi ngủ chưa?',
    appointment: 'Đến giờ hẹn rồi. Bạn có tham dự không?',
    gate_report: 'Bạn có kể cho ' + other + ' chuyện mở cửa trễ không?',
    locked: 'Cửa vẫn khóa. Bạn muốn chờ hay quay về?',
    thanks: other + ' đã làm xong ca thay. Bạn muốn nói gì không?',
  }
  return prompts[q.kind]
}

function describe(v: View, row: Row) {
  if (row.receipt) {
    if (row.kind === 'decline' && row.receipt.target)
      return 'Từ chối phần cơm ' + name(v, row.receipt.target) + ' mời'
    if (row.kind === 'buy') return 'Mua một phần cơm · ' + money(Number(row.receipt.amount))
    return (
      recall(v, row.receipt) + (row.worked != null ? ' · ' + row.worked + ' phút làm việc' : '')
    )
  }
  const verbs: Record<string, string> = {
    wake: 'Thức dậy',
    sleep: 'Đi ngủ',
    stay_home: 'Ở nhà',
    depart: 'Đi bộ đến ' + place(v, row.site),
    clock_in: 'Vào ca ở ' + place(v, row.site),
    return_home: 'Về đến nhà',
    turn_back: 'Quay về nhà',
    craft: 'Làm việc riêng',
    study: 'Học',
    savings: 'Để dành 20.000 đ',
    rest: 'Nghỉ ngơi',
    appointment: 'Dự cuộc hẹn',
  }
  return verbs[row.kind]
}

function Rows({ v, rows }: { v: View; rows: Row[] }) {
  if (!rows.length) return <p>Chưa có ghi nhận mới.</p>
  return (
    <ol className="day-events">
      {rows.map((r, i) => (
        <li key={i}>
          <time>
            Ngày {r.day} · {r.second ? clock(r.minute, r.second) : at(r.minute)}
          </time>
          <span>{describe(v, r)}</span>
        </li>
      ))}
    </ol>
  )
}

function OtherRecords({ v, id, person }: { v: View; id: string; person: string }) {
  const [rows, setRows] = useState<Row[]>()
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let active = true
    void api<Row[]>('encounters/' + id + '/schedule/' + person)
      .then((items) => {
        if (active) setRows(items)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
    }
  }, [id, person])
  if (failed) return <p role="alert">Chưa tải được ghi nhận của người này.</p>
  return rows ? <Rows v={v} rows={rows} /> : <p>Đang tải…</p>
}

export function ContinueDay({ disabled, choose, day }: Handlers & { day: number }) {
  return (
    <details className="day-start">
      <summary>Tiếp tục sinh hoạt cùng nhân vật</summary>
      <p>
        Cuộc trò chuyện này sẽ được lưu lại để xem. Bạn có thể nói chuyện với người ở gần khi dừng
        để chọn. Mỗi lần chọn, thời gian chỉ trôi đến quyết định kế tiếp, muộn nhất là 21:00 ngày{' '}
        {day + 1}. Lịch của khu phố gốc vẫn giữ nguyên.
      </p>
      <button type="button" disabled={disabled} onClick={() => choose('start')}>
        Khép lại trò chuyện và đi tiếp
      </button>
    </details>
  )
}

export function DaySchedule({
  c,
  v,
  chat,
  disabled,
  choose,
  leave,
  history,
}: Handlers & {
  chat: ChatControls
  c: Exchange
  v: View
  leave: () => void
  history: () => void
}) {
  const [inspect, setInspect] = useState(false)
  const [person, setPerson] = useState(c.actor)
  const s = c.schedule!
  const q = s.question
  const resident = v.package.people.find((p) => p.id === c.actor)!
  const where =
    s.body.activity === 'waiting' ? 'Trước cửa ' + place(v, s.destination) : place(v, s.place)
  const recent = s.records.slice(-5)
  const Icon = s.minute >= 1080 ? Moon : Sun
  return (
    <section className="day-panel" aria-label="Sinh hoạt của nhân vật">
      <div className="meet-row">
        <button disabled={disabled || !!chat.draft} onClick={leave}>
          <ArrowLeft /> Các cuộc trò chuyện
        </button>
        <button disabled={disabled || !!chat.draft} onClick={history}>
          Xem lại lời thoại
        </button>
      </div>
      <div className="day-heading">
        <div>
          <Icon size={23} />
          <time>
            Ngày {s.day} · {clock(s.minute, s.second)}
          </time>
        </div>
        <h3>
          {resident.name} <span>· {activity[s.body.activity]}</span>
        </h3>
        <div className="day-facts">
          <span>
            <MapPin />
            {where}
          </span>
          <span>
            <Wallet />
            {money(s.cash)}
          </span>
          {s.commitment && <span>{status[s.commitment]}</span>}
          {s.unread && <span>Có tin chưa đọc</span>}
        </div>
        <details>
          <summary>Trạng thái hiện tại</summary>
          <p>
            {s.body.outfit} · {s.body.condition}
          </p>
          <p>
            {s.body.posture} · {s.body.gaze} · {s.body.hands} · Biểu cảm{' '}
            {s.body.expression.toLocaleLowerCase('vi')}
          </p>
          <p>
            Sức lực {s.energy}/100 · Độ đói {s.hunger}/100
          </p>
        </details>
      </div>
      <div className="day-recent">
        <b>Diễn biến gần đây</b>
        <Rows v={v} rows={recent} />
      </div>
      <PauseChat key={s.actions.length} v={v} c={c} disabled={disabled} chat={chat} />
      <section className="meal-choice" aria-live="polite" aria-label="Quyết định tiếp theo">
        <div className="meal-head">
          <Clock size={18} /> {q ? 'Đang đợi bạn chọn' : 'Đã dừng ở cuối lượt'} ·{' '}
          {clock(s.minute, s.second)}
        </div>
        <h4>{q ? question(v, q) : 'Đã đến 21:00 ngày ' + s.day + '.'}</h4>
        {q && (
          <>
            {q.kind === 'order' && (
              <p>Một phần {money(v.package.meal_price)}. Chỉ trừ tiền nếu mua được.</p>
            )}
            {q.kind === 'commute' && (
              <p>
                {place(v, q.site)} · {at(q.start!)} – {at(q.finish!)}. Nếu ở nhà, bạn sẽ nghỉ ca
                này.
              </p>
            )}
            {q.kind === 'evening' && (
              <p>{q.actions.length > 1 ? resident.goal : 'Hiện chỉ có thể nghỉ ngơi.'}</p>
            )}
            {q.kind === 'submission' && <p>Quản lý chỉ nhận tên hai người và ca cần đổi.</p>}
            {q.reason && <p>Lý do · {q.reason}</p>}
            <div className="meal-buttons">
              {q.actions.map((option) => (
                <button
                  disabled={disabled || !!chat.draft || s.due != null}
                  key={option}
                  onClick={() => choose(option)}
                >
                  {buttonText[option]}
                </button>
              ))}
            </div>
            <small>
              {s.day === c.day + 1 && s.minute === 1260
                ? 'Lượt sinh hoạt kết thúc sau lựa chọn này.'
                : 'Thời gian sẽ trôi đến quyết định tiếp theo, muộn nhất là 21:00 ngày ' +
                  (c.day + 1) +
                  '.'}
            </small>
          </>
        )}
      </section>
      <button aria-expanded={inspect} onClick={() => setInspect(!inspect)}>
        Luồng dữ liệu
      </button>
      {inspect && (
        <div className="meet-inspect">
          <details>
            <summary>Các lựa chọn của bạn</summary>
            <ol className="day-events">
              {s.actions.map((a, i) => (
                <li key={i}>
                  <time>
                    Ngày {a.day} · {a.second ? clock(a.minute, a.second) : at(a.minute)}
                  </time>
                  <span>
                    {buttonText[a.action]}
                    {a.other ? ' · ' + name(v, a.other) : ''}
                  </span>
                </li>
              ))}
            </ol>
          </details>
          <label>
            Góc nhìn sau cuộc trò chuyện
            <select
              aria-label="Góc nhìn sinh hoạt"
              value={person}
              onChange={(e) => setPerson(e.target.value)}
            >
              {v.package.people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <div className="day-observed">
            {person === c.actor ? (
              <Rows v={v} rows={s.records} />
            ) : (
              <OtherRecords key={person + '-' + c.revision} v={v} id={c.id} person={person} />
            )}
          </div>
          {!!s.turns.length && (
            <>
              <HeardDuringDay key={person + '-' + c.revision} v={v} c={c} person={person} />
              <PauseTrace v={v} c={c} />
            </>
          )}
        </div>
      )}
    </section>
  )
}
