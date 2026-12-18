import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  ArrowUp,
  CaretDown,
  Check,
  Clock,
  EnvelopeSimple,
  HourglassSimple,
  MapPin,
  Plus,
  X,
  UsersThree,
} from '@phosphor-icons/react'
import type { components } from './schema'
import { api, ApiError, issue } from './api'
import Reactions from './Reactions'
import './scene.css'

type Schemas = components['schemas']
type Scene = Schemas['Scene']
type Resident = Schemas['Resident']
type Evidence = Schemas['Evidence']
type Turn = Schemas['Turn']
type Person = Resident['id']
type Panel = 'Nhân vật' | 'Góc nhìn' | 'Kế hoạch' | 'Phản ứng'
const tabs: Panel[] = ['Nhân vật', 'Góc nhìn', 'Kế hoạch', 'Phản ứng']
const zones = {
  counter_staff: 'Sau quầy',
  counter_customer: 'Trước quầy',
  remote: 'Ở xa · Chưa rõ nơi',
  kitchen: 'Trong bếp',
  outside: 'Ngoài quán',
}
const names: Record<Person, string> = {
  resident_01: 'Mai',
  resident_02: 'Vy',
  resident_03: 'Huy',
  customer_01: 'Cô Sáu',
}
const steps: Record<string, string> = {
  say: 'Nói',
  phone: 'Dùng điện thoại',
  send: 'Gửi tin',
  wait: 'Đợi',
  move: 'Di chuyển',
  take_key: 'Lấy chìa khóa',
  put_away: 'Cất điện thoại',
  set_address: 'Chọn cách xưng hô',
  remove_apron: 'Tháo tạp dề',
  wear_apron: 'Đeo tạp dề',
  thought: 'Nghĩ thầm',
  clarify: 'Xác định người nhận',
  unsupported: 'Xác định hành động',
}
const problems: Record<string, string> = {
  speech_paused: 'Vy thấy Huy bước ra nên dừng nói. Phần còn lại chưa ai nghe.',
  power_loss: 'Điện thoại hết pin. Tin chưa gửi.',
  typing_paused: 'Cô Sáu gọi Vy. Vy dừng gõ theo lời bạn dặn. Tin chưa gửi.',
  ambiguous_target: 'Vy đang trả lời ai? Chọn người nhận để soạn lại câu này.',
  missing_key: 'Không thấy chìa khóa. Vy vẫn ở chỗ cũ.',
  hands_busy: 'Cần rảnh hai tay. Vy vẫn đang cầm điện thoại.',
  no_hook: 'Móc treo tạp dề ở sau quầy.',
  apron_state: 'Kiểm tra lại xem Vy có đang đeo tạp dề không.',
  unsupported_action: 'Chưa xử lý được bước này. Dùng "…" cho lời nói và *…* cho hành động.',
  out_of_range: 'Người nghe không ở trong tầm nói chuyện của Vy.',
  already_there: 'Vy đang ở đó rồi.',
  phone_unavailable: 'Vy không có điện thoại trong tay.',
  service_restart: 'Máy chủ đã khởi động lại. Các bước hoàn tất vẫn được giữ.',
  too_many_steps: 'Mỗi lượt tối đa 24 bước.',
}
const interruption =
  '"Cô Sáu ơi, con đi đây."\n*Tôi nhắn cho chị Mai.* "Lát em gọi lại cho chị nhé!"\n*Nếu cô Sáu gọi thì tôi dừng gõ.*'
const entry =
  '"Cô Sáu ơi, chị Mai dặn… khoan chuyển."\n*Nếu thấy anh Huy bước ra thì tôi ngừng nói.*'
const sample =
  '"Dạ không cô Sáu ơi, chị ấy ở lại nhà bạn chơi vài ngày."\n*Sau đó tôi rút điện thoại ra nhắn cho Chị Mai.*\n"Em đang đi đường, lát em gọi lại cho chị nhé! Cô Sáu vừa hỏi thăm chị, nào chị về nhớ ghé ủng hộ cô nha!"'
const clock = (scene: Scene, elapsed: number) =>
  new Date(Date.parse(scene.clock) + (elapsed - scene.elapsed) * 1000).toLocaleTimeString('vi-VN', {
    timeZone: 'Asia/Ho_Chi_Minh',
    hour12: false,
  })
const target = (pid?: Person | null) => (pid ? names[pid] : '')
const stamp = (n: number) => '+' + n + 's'

function describe(e: Evidence) {
  const actions: Record<string, string> = {
    phone: 'Vy dùng điện thoại.',
    put_away: 'Vy cất điện thoại.',
    set_address: 'Vy chọn xưng “' + e.self_term + '” với ' + target(e.target) + ' ở quầy.',
    remove_apron: 'Vy treo tạp dề lên móc sau quầy.',
    wear_apron: 'Vy đeo lại tạp dề xanh rêu.',
    wait: 'Vy đợi ' + e.duration + ' giây.',
    move:
      e.actor === 'resident_03'
        ? 'Huy từ bếp bước ra quầy.'
        : 'Vy di chuyển đến ' + (e.zone ? zones[e.zone].toLowerCase() : '') + '.',
    left: target(e.actor) + ' rời quầy.',
    power_loss: 'Màn hình điện thoại tắt ngấm.',
    noise: 'Tiếng máy xay át tiếng người ở quầy.',
    alert: 'Điện thoại của ' + target(e.actor) + ' báo có tin mới.',
    nod:
      target(e.actor) +
      ' gật đầu với ' +
      (target(e.target) === 'Cô Sáu' ? 'cô Sáu' : target(e.target)) +
      '.',
    thought: 'Vy nghĩ thầm.',
  }
  return actions[e.kind] ?? e.kind
}

function Avatar({ person }: { person: Person }) {
  return (
    <span className={'portrait ' + person} aria-hidden="true">
      {names[person] === 'Cô Sáu' ? 'S' : names[person][0]}
    </span>
  )
}

function Cast({ scene }: { scene: Scene }) {
  const [open, setOpen] = useState<Person | undefined>()
  return (
    <>
      <div className="scene-map">
        <div className="small-label">
          <MapPin size={16} />
          Vị trí hiện tại
        </div>
        {Object.entries(zones).map(([id, label]) => {
          const people = scene.residents.filter((r) => r.zone === id)
          return (
            people.length > 0 && (
              <div key={id}>
                <span>{label}</span>
                <strong>{people.map((r) => r.name).join(', ')}</strong>
              </div>
            )
          )
        })}
      </div>
      {scene.residents.map((r) => (
        <div className="resident" key={r.id}>
          <button
            onClick={() => setOpen(open === r.id ? undefined : r.id)}
            aria-expanded={open === r.id}
          >
            <Avatar person={r.id} />
            <span>
              <b>
                {r.name}
                {r.id === scene.actor ? ' · Bạn' : ''}
              </b>
              <small>{r.activity}</small>
            </span>
            <CaretDown size={14} />
          </button>
          {open === r.id && (
            <dl>
              <dt>Vị trí</dt>
              <dd>{zones[r.zone]}</dd>
              <dt>Trạng thái</dt>
              <dd>
                {r.condition} · {r.posture}
              </dd>
              <dt>Trang phục</dt>
              <dd>{r.outfit}</dd>
              <dt>Trên tay</dt>
              <dd>{r.hands}</dd>
              <dt>Biểu cảm</dt>
              <dd>{r.expression}</dd>
              <dt>Ánh nhìn</dt>
              <dd>{r.gaze}</dd>
              <dt>Với Vy</dt>
              <dd>{r.relationship}</dd>
              {r.speech_terms &&
                Object.entries(r.speech_terms).map(([id, term]) => (
                  <dd key={id}>
                    Ở quầy, xưng “{term}” với {target(id as Person)}
                  </dd>
                ))}
              {r.self_term && (
                <>
                  <dt>Xưng hô</dt>
                  <dd>
                    Xưng “{r.self_term}”, gọi Vy là “{r.address_term}”
                  </dd>
                  <dt>Thân thiết</dt>
                  <dd>{r.closeness} / 100</dd>
                  <dt>Tin tưởng</dt>
                  <dd>{r.trust} / 100</dd>
                  <dt>Va chạm</dt>
                  <dd>{r.friction} / 100</dd>
                </>
              )}
            </dl>
          )}
        </div>
      ))}
    </>
  )
}

function Perspective({ scene }: { scene: Scene }) {
  const [viewer, setViewer] = useState(scene.actor)
  const [data, setData] = useState<Evidence[] | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let ignore = false
    setFailed(false)
    setData(null)
    api<Evidence[]>('scenes/' + scene.id + '/observations/' + viewer)
      .then((items) => {
        if (!ignore) setData(items)
      })
      .catch(() => {
        if (!ignore) setFailed(true)
      })
    return () => {
      ignore = true
    }
  }, [scene.id, scene.revision, viewer])
  return (
    <>
      <label className="scene-field">
        Điều nhân vật trực tiếp biết
        <select
          value={viewer}
          onChange={(e) => {
            setData(null)
            setViewer(e.target.value as Person)
          }}
        >
          {scene.residents.map((r) => (
            <option value={r.id} key={r.id}>
              {r.name}
            </option>
          ))}
        </select>
      </label>
      {failed && <p role="alert">Không tải được góc nhìn.</p>}
      {data?.map((item, i) => {
        const kind =
          item.kind === 'speech'
            ? item.actor === viewer
              ? 'Đã nói'
              : 'Nghe thấy'
            : item.kind === 'read'
              ? 'Đã đọc'
              : item.words
                ? item.actor === viewer
                  ? 'Đã gửi'
                  : 'Tin nhắn'
                : 'Quan sát'
        return (
          <section className="observation" key={i}>
            <small>
              {clock(scene, item.elapsed)} · {kind}
            </small>
            <p>
              {item.words ? (
                <>
                  <b>
                    {target(item.actor)} → {target(item.target)}
                  </b>
                  <br />
                  {item.words}
                </>
              ) : (
                describe(item)
              )}
            </p>
            {item.outfit && <small>{item.outfit}</small>}
            {item.self_term && item.address_term && (
              <small>
                Xưng “{item.self_term}” · gọi “{item.address_term}”
              </small>
            )}
          </section>
        )
      })}
    </>
  )
}

function Plans({ scene }: { scene: Scene }) {
  if (!scene.turns.length)
    return <p className="muted">Nhập lời nói hoặc hành động để xem thứ tự thực hiện.</p>
  return (
    <>
      {[...scene.turns].reverse().map((turn, index) => (
        <details key={turn.id} className="plan" open={index === 0}>
          <summary>
            Lượt {scene.turns.length - index} · {turn.cursor}/{turn.plan.length} bước
          </summary>
          <div className="source-line">{turn.command}</div>
          {turn.plan.map((item, i) => {
            const stopped = i === turn.cursor && turn.reason
            const applied = stopped ? undefined : turn.applied[i]
            return (
              <div
                key={i}
                className={'plan-step ' + (stopped ? 'halt' : applied ? 'passed' : 'later')}
              >
                <span>{applied ? <Check weight="bold" /> : i + 1}</span>
                <div>
                  <b>
                    {steps[item.kind]}
                    {item.target ? ' → ' + target(item.target) : ''}
                    {item.zone ? ' · ' + zones[item.zone] : ''}
                  </b>
                  <p>{item.body || item.source}</p>
                  {item.stop_if_called_by && <p>Dừng gõ nếu cô Sáu gọi Vy.</p>}
                  {item.stop_if_seen && <p>Ngừng nói nếu thấy Huy bước ra.</p>}
                  <small>
                    {applied
                      ? stamp(applied.elapsed) + ' · Bản ' + applied.revision
                      : stopped
                        ? 'Dừng tại đây'
                        : 'Chưa thực hiện'}
                  </small>
                  {stopped && <p>{problems[turn.reason ?? ''] ?? 'Lượt bị gián đoạn.'}</p>}
                </div>
              </div>
            )
          })}
          <details>
            <summary>Dữ liệu JSON</summary>
            <pre>{JSON.stringify(turn, null, 2)}</pre>
          </details>
        </details>
      ))}
    </>
  )
}

function Feed({ scene }: { scene: Scene }) {
  return (
    <div className="scene-feed">
      <div className="setting-line">
        Vy đứng sau quầy cùng Huy. Cô Sáu cầm túi cơm phía đối diện.
      </div>
      {scene.timeline.map((item, i) => {
        if (!item.words)
          return (
            <p className="action-event" key={i}>
              {describe(item)}
            </p>
          )
        const own = item.actor === scene.actor
        const privateLine = item.kind !== 'speech'
        return (
          <div
            key={i}
            className={'entry ' + (own ? 'mine ' : '') + (privateLine ? 'private-line' : '')}
          >
            {!own && <Avatar person={item.actor} />}
            <div>
              <div className="byline">
                <b>{target(item.actor)}</b>
                {privateLine ? (
                  <span>
                    <EnvelopeSimple size={14} />{' '}
                    {own ? 'Tin riêng cho ' + target(item.target) : 'Tin nhắn riêng'}
                  </span>
                ) : (
                  <span>với {target(item.target)}</span>
                )}
                <time>{clock(scene, item.elapsed)}</time>
              </div>
              <p>{item.words}</p>
            </div>
          </div>
        )
      })}
    </div>
  )
}

function StopNotice({
  turn,
  fill,
  inspect,
}: {
  turn: Turn
  fill: (s: string) => void
  inspect: () => void
}) {
  const body = turn.plan[turn.cursor]?.body
  return (
    <div className="stop-notice" role="status">
      <div>
        <b>Dừng ở bước {turn.cursor + 1}.</b> {problems[turn.reason ?? ''] ?? 'Lượt bị gián đoạn.'}{' '}
        <button onClick={inspect}>Xem kế hoạch</button>
      </div>
      {turn.status === 'clarify' && body && (
        <div className="targets">
          {['cô Sáu', 'anh Huy', 'chị Mai'].map((name, i) => (
            <button
              key={name}
              onClick={() =>
                fill('*Tôi ' + (i === 2 ? 'nhắn cho ' : 'nói với ') + name + '.* "' + body + '"')
              }
            >
              {i === 2 ? 'Nhắn ' : 'Nói với '}
              {name}
            </button>
          ))}
        </div>
      )}
      {turn.reason === 'typing_paused' && body && (
        <button onClick={() => fill('*Tôi nhắn cho chị Mai.* "' + body + '"')}>Soạn lại tin</button>
      )}
    </div>
  )
}

export default function ScenePlayer({ exit }: { exit: () => void }) {
  const [scene, setScene] = useState<Scene>()
  const [branches, setBranches] = useState<Schemas['Branch'][]>([])
  const [busy, setBusy] = useState(true)
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [retry, setRetry] = useState<Schemas['SceneCommand']>()
  const [tab, setTab] = useState<Panel>('Nhân vật')
  const [drawer, setDrawer] = useState(false)
  const scroll = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const current = scene?.turns.at(-1)
  useEffect(() => {
    const close = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDrawer(false)
    }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [])
  function remember(data: Scene) {
    setScene(data)
    localStorage.setItem('worldsim.scene', data.id)
  }
  async function load(id?: string, draft = '', variant: Scene['variant'] = 'standard') {
    setBusy(true)
    setError('')
    try {
      const data = id
        ? await api<Scene>('scenes/' + id)
        : await api<Scene>('scenes?variant=' + variant, {})
      remember(data)
      setText(draft)
      setRetry(undefined)
      setTab('Nhân vật')
      setBranches(await api<Schemas['Branch'][]>('scenes'))
    } catch {
      setError('Không mở được cảnh. Hãy thử lại.')
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    api<Schemas['Branch'][]>('scenes')
      .then((list) => {
        const id = localStorage.getItem('worldsim.scene')
        return load(list.find((s) => s.id === id)?.id ?? list[0]?.id)
      })
      .catch(() => {
        setError('Chưa kết nối được máy chủ.')
        setBusy(false)
      })
  }, [])
  useEffect(() => {
    const el = scroll.current
    if (el) el.scrollTop = el.scrollHeight
    if (!scene || current?.status !== 'running') return
    const timer = setTimeout(() => {
      api<Scene>('scenes/' + scene.id)
        .then(remember)
        .catch(() => setError('Tải lại trang để xem kết quả.'))
    }, 350)
    return () => clearTimeout(timer)
  }, [scene])
  function fill(value: string) {
    setText(value)
    input.current?.focus()
  }
  async function submit(value: string) {
    if (!scene || busy || current?.status === 'running' || (!value.trim() && !retry)) return
    const command = retry ?? {
      id: crypto.randomUUID(),
      text: value.trim(),
      expected_revision: scene.revision,
    }
    setBusy(true)
    setError('')
    try {
      const data = await api<Scene>('scenes/' + scene.id + '/turns', command)
      remember(data)
      setRetry(undefined)
      setText('')
      if (data.turns.at(-1)?.reason) setTab('Kế hoạch')
    } catch (err) {
      if (err instanceof ApiError && err.status < 500) {
        setRetry(undefined)
        setError(problems[err.message] ?? issue(err.message))
        if (err.status === 409)
          await api<Scene>('scenes/' + scene.id)
            .then(remember)
            .catch(() => {})
      } else {
        setRetry(command)
        setError('Chưa nhận được kết quả. Kiểm tra lại cùng lượt để tránh thực hiện hai lần.')
      }
    } finally {
      setBusy(false)
    }
  }
  if (!scene)
    return (
      <div className="scene-loading">
        {error || 'Đang mở quán cơm…'}
        <button onClick={exit}>Về trò chuyện</button>
      </div>
    )
  const vy = scene.residents.find((r) => r.id === scene.actor)!
  const waiting = busy || current?.status === 'running'
  const freshExample =
    scene.elapsed > 0 || scene.reactions.length > 0 || scene.variant !== 'standard'
  const failedNow = scene.reactions.some(
    (r) =>
      r.status === 'failed' &&
      current?.applied.some((step) => step.revision === r.resolved_revision),
  )
  return (
    <div className="world">
      <header className="world-bar">
        <button className="back-chat" onClick={exit} aria-label="Về trò chuyện">
          <ArrowLeft size={19} />
          <span>Trò chuyện</span>
        </button>
        <div className="world-title">
          <img src="/shop.svg" alt="" />
          <div>
            <b>Quán cơm</b>
            <small>Vai Vy · {zones[vy.zone]}</small>
          </div>
        </div>
        <div className="world-clock">
          <Clock size={17} />
          <div>
            <strong>{clock(scene, scene.elapsed)}</strong>
            <small>
              {new Date(scene.clock).toLocaleDateString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' })}
            </small>
          </div>
        </div>
        <button
          className="icon cast-open"
          aria-label="Mở bảng cảnh"
          onClick={() => setDrawer(true)}
        >
          <UsersThree />
        </button>
      </header>
      <div className="world-layout">
        <main>
          <div className="branch-bar">
            <select
              aria-label="Chọn phiên cảnh"
              value={scene.id}
              disabled={busy || !!retry}
              onChange={(e) => load(e.target.value)}
            >
              {branches.map((b, i) => (
                <option key={b.id} value={b.id}>
                  Phiên {branches.length - i}
                </option>
              ))}
            </select>
            <button onClick={() => load()} disabled={busy || !!retry}>
              <Plus />
              Phiên mới
            </button>
            <select
              aria-label="Thử tình huống mới"
              disabled={waiting || !!retry}
              value=""
              onChange={(e) => {
                const variant = e.target.value as Scene['variant']
                if (variant)
                  void load(
                    undefined,
                    variant === 'battery' ? sample : variant === 'blender' ? interruption : entry,
                    variant,
                  )
              }}
            >
              <option value="" disabled>
                Thử tình huống
              </option>
              <option value="entry">Thấy Huy bước ra</option>
              <option value="obscured_entry">Khuất tầm nhìn</option>
              <option value="blender">Tiếng máy xay</option>
              <option value="battery">Máy hết pin</option>
            </select>
            <span role="status">{waiting ? 'Đang xử lý…' : 'Đến lượt Vy'}</span>
          </div>
          <div className="scroll" ref={scroll}>
            <Feed scene={scene} />
          </div>
          <footer>
            {failedNow && (
              <div className="stop-notice" role="alert">
                Có lời thoại chưa phát được.{' '}
                <button
                  onClick={() => {
                    setTab('Phản ứng')
                    setDrawer(true)
                  }}
                >
                  Xem phản ứng
                </button>
              </div>
            )}
            {current?.reason && (
              <StopNotice
                turn={current}
                fill={fill}
                inspect={() => {
                  setTab('Kế hoạch')
                  setDrawer(true)
                }}
              />
            )}
            {error && (
              <div className="warning" role="alert">
                {error}
                {retry && (
                  <button disabled={busy} onClick={() => submit('')}>
                    Kiểm tra lại
                  </button>
                )}
              </div>
            )}
            <div className="scene-shortcuts">
              <button disabled={waiting || !!retry} onClick={() => fill(sample)}>
                Lượt mẫu
              </button>
              <button
                disabled={waiting || !!retry}
                onClick={() => (freshExample ? load(undefined, interruption) : fill(interruption))}
              >
                {freshExample ? 'Thử ngắt lời · phiên mới' : 'Thử ngắt lời'}
              </button>
              <button disabled={waiting || !!retry} onClick={() => fill('*Tôi đi vào bếp.*')}>
                Vào bếp
              </button>
              <button
                disabled={waiting || !!retry}
                onClick={() => fill('*Tôi lấy chìa khóa rồi đi ra ngoài.*')}
              >
                Lấy chìa khóa
              </button>
              <button
                disabled={waiting || !!retry || !!text.trim()}
                onClick={() => submit('*Tôi đợi 30 giây.*')}
              >
                <HourglassSimple />
                Đợi 30 giây
              </button>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                void submit(text)
              }}
            >
              <textarea
                ref={input}
                aria-label="Lượt của Vy"
                placeholder={'"Lời nói" hoặc *Hành động*'}
                value={text}
                maxLength={3000}
                rows={text.length > 90 ? 4 : 1}
                readOnly={waiting || !!retry}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault()
                    void submit(text)
                  }
                }}
              />
              <button
                className="send"
                disabled={!text.trim() || waiting || !!retry}
                aria-label="Thực hiện"
              >
                <ArrowUp weight="bold" size={21} />
              </button>
            </form>
            <p className="hint">
              Thời gian dừng khi bạn nhập. Chọn Đợi 30 giây để người khác có thời gian đáp.
            </p>
          </footer>
        </main>
        {drawer && (
          <button className="world-shade" aria-label="Ẩn bảng" onClick={() => setDrawer(false)} />
        )}
        <aside className={'cast-panel ' + (drawer ? 'expanded' : '')}>
          <div className="cast-head">
            <div className="tabs">
              {tabs.map((name) => (
                <button key={name} aria-pressed={tab === name} onClick={() => setTab(name)}>
                  {name}
                </button>
              ))}
            </div>
            <button
              className="icon cast-open"
              aria-label="Đóng bảng cảnh"
              onClick={() => setDrawer(false)}
            >
              <X />
            </button>
          </div>
          <div className="panel-data" key={scene.id + tab}>
            {tab === 'Nhân vật' ? (
              <Cast scene={scene} />
            ) : tab === 'Góc nhìn' ? (
              <Perspective scene={scene} />
            ) : tab === 'Phản ứng' ? (
              <Reactions
                items={scene.reactions}
                names={names}
                clock={(elapsed) => clock(scene, elapsed)}
              />
            ) : (
              <Plans scene={scene} />
            )}
          </div>
          <div className="panel-foot">
            {scene.setting} · Độ căng {scene.tension}/4
          </div>
        </aside>
      </div>
    </div>
  )
}
