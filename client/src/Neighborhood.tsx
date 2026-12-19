import { useCallback, useEffect, useState } from 'react'
import {
  ArrowLeft,
  ArrowsClockwise,
  CaretRight,
  ClockCounterClockwise,
  GitBranch,
  MapPin,
  Play,
  Plus,
  UsersThree,
} from '@phosphor-icons/react'
import { api, ApiError } from './api'
import type { components } from './schema'
import WorldEditor from './WorldEditor'
import { effectiveProfile, RuleImpact } from './RuleImpact'
import EncounterPanel from './Encounter'
import {
  activity,
  at,
  basis,
  describe,
  money,
  name,
  place,
  recall,
  status,
  type View,
} from './lifeText'
import CreatorTrial from './CreatorTrial'
import {
  readTrialTab,
  storeTrialTab,
  type EditorDraft,
  type TrialProgress,
  type TrialTab,
} from './creatorSession'
import { downloadJson } from './worldDraft'
import './life.css'

type Schema = components['schemas']
type World = Schema['World']
type Package = Schema['Package']
type Receipt = Schema['Verification']
const root = 'worlds/'
const branchKey = 'worldsim.world'
const hot = [
  'gate_locked',
  'gate_open',
  'gate_report',
  'corrected',
  'confirmed',
  'unconfirmed',
  'send',
  'read',
  'kept',
  'thanks',
  'decline_cover',
  'offer',
  'shared',
  'cover_started',
  'appointment',
  'no_meal',
]

function Ledger({ v, actor }: { v: View; actor: string }) {
  const [filter, setFilter] = useState('highlights')
  const rows = v.events.filter(
    (e) =>
      filter === 'all' ||
      (filter === 'highlights' ? hot.includes(e.kind) : e.actor === actor || e.seen[actor]),
  )
  return (
    <section className="life-ledger">
      <div className="life-row">
        <h2>Nhật ký ngày {v.day}</h2>
        <select aria-label="Lọc nhật ký" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="highlights">Đáng chú ý</option>
          <option value="actor">Liên quan đến {name(v, actor)}</option>
          <option value="all">Tất cả sự kiện</option>
        </select>
      </div>
      {!rows.length && <p>Chưa có sự kiện phù hợp tại mốc này.</p>}
      {rows.map((e) => (
        <details key={e.seq}>
          <summary>
            <time>{at(e.minute)}</time>
            <span>
              {describe(v, e)}
              {e.basis && <small>{basis[e.basis] ?? e.basis}</small>}
            </span>
            <CaretRight />
          </summary>
          <div className="life-detail">
            {e.options.length > 0 && (
              <p>Đã cân nhắc · {e.options.map((k) => basis[k] ?? k).join(' / ')}</p>
            )}
            {Object.entries(e.seen).map(([id, r]) => (
              <p key={id}>
                <b>{name(v, id)}</b> · {recall(v, r)}
              </p>
            ))}
            <details>
              <summary>Luồng dữ liệu · #{e.seq}</summary>
              <pre>{JSON.stringify(e, null, 2)}</pre>
            </details>
          </div>
        </details>
      ))}
    </section>
  )
}

function Card({ v, actor, compare }: { v: View; actor: string; compare?: View }) {
  const [data, setData] = useState('')
  const [packetOpen, setPacketOpen] = useState(false)
  const p = effectiveProfile(v.package, v.rulings, actor)
  const card = v.cards[actor],
    self = v.personal[actor]
  const belief = self.belief
  const prior =
    compare && Object.hasOwn(compare.personal, actor) ? compare.personal[actor] : undefined
  useEffect(() => {
    if (!packetOpen) return
    let cancelled = false
    setData('')
    api(root + v.id + '/packets/' + actor + '?day=' + v.day + '&minute=' + v.minute)
      .then((value) => {
        if (!cancelled) setData(JSON.stringify(value, null, 2))
      })
      .catch(() => {
        if (!cancelled) setData('Chưa tải được dữ liệu.')
      })
    return () => {
      cancelled = true
    }
  }, [v, actor, packetOpen])
  return (
    <section className="life-card">
      <div className="life-row">
        <h2>{p.name}</h2>
        <small>
          {p.age} tuổi · {p.job}
        </small>
      </div>
      <p className="life-current">
        <MapPin />
        {card.place
          ? place(v, card.place)
          : (card.activity === 'waiting' ? 'Trước cửa ' : 'Đang đến ') +
            place(v, card.destination)}{' '}
        · {card.activity === 'work' ? p.job : activity[card.activity]}
      </p>
      <p>{card.outfit}</p>
      <RuleImpact pkg={v.package} rulings={v.rulings} person={actor} />
      <p>
        {card.posture} · {card.gaze} · {card.hands}
      </p>
      <p>
        {card.condition} · Biểu cảm {card.expression.toLowerCase()}
      </p>
      <details>
        <summary>Quan hệ và xưng hô</summary>
        {!Object.keys(card.ties).length && <p>Chưa có quan hệ đã ghi nhận.</p>}
        {Object.entries(card.ties).map(([target, tie]) => (
          <div key={target} className="life-bond">
            <b>Với {name(v, target)}</b> · xưng “{tie.own}”, gọi “{tie.other}”
            <small>
              Thân {tie.closeness} · Tin {tie.trust} · Xích mích {tie.friction}
            </small>
            {tie.source && (
              <small>
                Ngày {String(tie.source.day)} · {recall(v, tie.source)}
              </small>
            )}
          </div>
        ))}
      </details>
      <div className="life-private">
        <h3>Góc nhìn riêng</h3>
        <p>{p.goal}</p>
        <small>
          {p.pursuit === 'savings'
            ? 'Đã để dành ' + money(self.progress)
            : self.progress + ' buổi đã thực hiện'}{' '}
          · Còn {money(self.cash)}
        </small>
        <small>
          Thể lực {self.energy} · Mức đói {self.hunger}
        </small>
        {self.gate_news && (
          <div className="life-note">
            <b>Chuyện mở cửa trễ · {place(v, self.gate_news.site)}</b>
            <p>
              {self.gate_news.reports} lời kể · {self.gate_news.named_origins.length} nguồn được nêu
              tên
            </p>
            {self.gate_news.named_origins.length > 0 && (
              <small>{self.gate_news.named_origins.map((id) => name(v, id)).join(', ')}</small>
            )}
            {self.gate_news.repeated > 0 && (
              <small>{self.gate_news.repeated} lời kể trùng nguồn</small>
            )}
            {self.gate_news.unattributed > 0 && (
              <small>{self.gate_news.unattributed} lời kể chưa rõ nguồn ban đầu</small>
            )}
          </div>
        )}
        {belief && (
          <div className="life-note">
            <b>Lịch ngày {String(belief.source.due)}</b>
            <p>
              {belief.previous ? 'Trước đó thấy tên ' + name(v, belief.previous.value) + '. ' : ''}
              Bảng ca ghi {name(v, belief.value)} lúc {at(Number(belief.source.minute))} ngày{' '}
              {String(belief.source.day)}.
            </p>
          </div>
        )}
        {compare && prior && (
          <div className="life-note">
            Nhánh gốc ·{' '}
            {prior?.belief
              ? 'Thấy tên ' + name(compare, prior.belief.value) + ' trên bảng ca'
              : 'Chưa thấy lịch'}
            <small>
              Nhánh này · {belief ? 'Thấy tên ' + name(v, belief.value) : 'Chưa thấy lịch'}
            </small>
          </div>
        )}
        {self.commitment && <p>Cam kết · {status[String(self.commitment.status)]}</p>}
        <details>
          <summary>Ký ức gần đây ({self.memory.length})</summary>
          {self.memory
            .slice()
            .reverse()
            .map((r) => (
              <p key={String(r.number)}>
                <small>
                  Ngày {String(r.day)} · {at(Number(r.minute))}
                </small>
                {recall(v, r)}
              </p>
            ))}
        </details>
        <details onToggle={(e) => setPacketOpen(e.currentTarget.open)}>
          <summary>Ngữ cảnh của {p.name}</summary>
          <pre>{data || 'Đang tải…'}</pre>
        </details>
      </div>
    </section>
  )
}

function MapList({ v, actor, select }: { v: View; actor: string; select: (id: string) => void }) {
  const travel = v.package.people.some((p) => !v.cards[p.id].place)
  return (
    <section className="life-map">
      <h2>Cư dân</h2>
      {[...v.package.places.map((p) => p.id), ...(travel ? [null] : [])].map((id) => {
        const group = v.package.people.filter((p) => v.cards[p.id].place === id)
        return (
          <div key={id ?? 'travel'}>
            <h3>
              {id ? place(v, id) : 'Ngoài đường'} <span>{group.length}</span>
            </h3>
            {group.map((p) => (
              <button key={p.id} aria-pressed={actor === p.id} onClick={() => select(p.id)}>
                <span className="life-avatar">{p.name.split(' ').at(-1)?.[0]}</span>
                <span>
                  {p.name}
                  <small>
                    {v.cards[p.id].activity === 'work'
                      ? p.job
                      : v.cards[p.id].activity === 'waiting'
                        ? 'Chờ trước cửa ' + place(v, v.cards[p.id].destination)
                        : activity[v.cards[p.id].activity]}
                  </small>
                </span>
              </button>
            ))}
          </div>
        )
      })}
    </section>
  )
}

export default function Neighborhood({ trial = false }: { trial?: boolean }) {
  const [previous] = useState(() => (trial ? readTrialTab() : undefined))
  const [session, setSession] = useState<TrialTab>()
  const [storageIssue, setStorageIssue] = useState(false)
  const [trialId] = useState(() => crypto.randomUUID())
  const [templates, setTemplates] = useState<Package[]>([])
  const [worlds, setWorlds] = useState<World[]>([])
  const [view, setView] = useState<View>()
  const [compare, setCompare] = useState<View>()
  const [editor, setEditor] = useState<'new' | 'fork'>()
  const [actor, setActor] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [receipt, setReceipt] = useState<Receipt>()
  const [start, setStart] = useState(0)
  const [pending, setPending] = useState<Schema['Advance']>()
  const [minute, setMinute] = useState(1440)
  const [days, setDays] = useState(7)
  const [tab, setTab] = useState('journal')

  const captureDraft = useCallback((editor: EditorDraft) => {
    setSession((prev) => prev && { ...prev, editor })
  }, [])

  useEffect(() => {
    if (!session) return
    setStorageIssue(
      !storeTrialTab({
        id: session.id,
        creationId: session.creationId,
        recoveries: session.recoveries,
        editor: view ? undefined : session.editor,
        pending,
      }),
    )
  }, [session, view, pending])

  async function load(id: string, day?: number, m = 1440) {
    const v = await api<View>(root + id + '?minute=' + m + (day === undefined ? '' : '&day=' + day))
    let before: View | undefined
    if (v.parent && v.day <= (v.parent_revision ?? 0))
      before = await api<View>(root + v.parent + '?day=' + v.day + '&minute=' + v.minute)
    setCompare(before)
    if (!trial) setWorlds(await api<World[]>('worlds'))
    setActor((prev) =>
      Object.hasOwn(v.cards, prev) && view?.id === id
        ? prev
        : (v.package.report?.speaker ?? v.package.people[0].id),
    )
    if (!view || view.id !== id || view.revision !== v.revision) {
      setStart(0)
      setReceipt(undefined)
      setDays(Math.min(7, 30 - v.revision))
    }
    setView(v)
    setMinute(v.minute)
    setEditor(undefined)
    if (!trial) localStorage.setItem(branchKey, id)
    if (!view || view.id !== id) window.scrollTo(0, 0)
    return v
  }

  async function attempt(work: () => Promise<unknown>) {
    setBusy(true)
    setError('')
    try {
      await work()
    } catch (e) {
      if (e instanceof ApiError && e.status < 500) {
        setPending(undefined)
        if (e.message === 'stale_revision' && view) {
          await load(view.id).catch(() => {})
          setError('Nhánh vừa thay đổi. Đã yêu cầu tải lại mốc mới nhất.')
        } else if (trial && (e.status === 404 || e.status === 401)) {
          setError('Không thể mở buổi thử trong phiên này. Hãy kiểm tra lại hồ sơ trình duyệt.')
        } else setError('Không thể xác nhận trạng thái. Mã lỗi · ' + e.message)
      } else setError('Chưa xác nhận được kết quả. Hãy kiểm tra lại kết nối.')
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    void attempt(async () => {
      if (trial) {
        await api('profiles')
        setTemplates(await api<Package[]>('worlds/templates'))
        return
      }
      const [seeds, list] = await Promise.all([
        api<Package[]>('worlds/templates'),
        api<World[]>('worlds'),
      ])
      setTemplates(seeds)
      setWorlds(list)
      const id = list.find((w) => w.id === localStorage.getItem(branchKey))?.id ?? list[0]?.id
      if (id) await load(id)
      else setEditor('new')
    })
  }, [])

  function beginTrial(resume: boolean) {
    if (busy || session) return
    const saved = resume ? previous : undefined
    if (
      !saved &&
      previous &&
      !window.confirm(
        'Bắt đầu buổi mới sẽ thay thế bản nháp trong thẻ này. Bạn muốn tiếp tục không?',
      )
    )
      return
    void attempt(async () => {
      const progress = saved
        ? await api<TrialProgress>(root + 'trials/' + saved.id)
        : await api<TrialProgress>(root + 'trials', { id: trialId })
      const next: TrialTab = saved
        ? { ...saved, recoveries: saved.recoveries + 1 }
        : { id: progress.id, creationId: crypto.randomUUID(), recoveries: 0 }
      if (progress.world_id) {
        const latest = await load(progress.world_id)
        if (saved?.pending && saved.pending.expected_revision === latest.revision) {
          setPending(saved.pending)
          setDays(saved.pending.days)
        }
        next.editor = undefined
      } else setEditor('new')
      setSession(next)
    })
  }

  function advance() {
    if (!view || busy) return
    const cmd = pending ?? { id: crypto.randomUUID(), expected_revision: view.revision, days }
    setPending(cmd)
    void attempt(async () => {
      await api(root + view.id + '/runs', cmd)
      await load(view.id)
      setPending(undefined)
      setTab('journal')
    })
  }
  const v = view
  const remaining = 30 - (v?.revision ?? 0)
  const disabled = busy || !!pending
  return (
    <div className="life">
      <header>
        {trial ? (
          <b>WorldSim · Buổi thử riêng</b>
        ) : (
          <a href="#chat" aria-label="Trở về trò chuyện">
            <ArrowLeft size={17} />
            <img src="/mark.svg" alt="" />
            WorldSim
          </a>
        )}
        <div className="life-nav">
          {!!worlds.length && !editor && (
            <select
              aria-label="Chọn thế giới"
              disabled={disabled}
              value={view?.id}
              onChange={(e) => void attempt(() => load(e.target.value))}
            >
              {worlds.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} · {w.id.slice(0, 5)} · {w.revision} ngày
                </option>
              ))}
            </select>
          )}
          {!trial && !editor && (
            <button disabled={disabled} onClick={() => setEditor('new')}>
              <Plus size={17} />
              Tạo mới
            </button>
          )}
        </div>
      </header>
      {error && <p role="alert">{error}</p>}
      {trial && templates.length > 0 && (
        <CreatorTrial
          session={session}
          hasPrevious={!!previous}
          begin={beginTrial}
          busy={busy}
          storageIssue={storageIssue}
          refresh={(id) =>
            void attempt(async () => {
              await load(id)
              setPending(undefined)
            })
          }
          view={v}
          receipt={receipt}
          pending={!!pending}
        />
      )}
      {editor && (
        <WorldEditor
          templates={templates}
          trial={session}
          onDraft={session ? captureDraft : undefined}
          parent={editor === 'fork' ? v : undefined}
          cancel={v ? () => setEditor(undefined) : undefined}
          saved={(w) => void attempt(() => load(w.id))}
        />
      )}
      {busy && !view && !editor && <p role="status">Đang mở khu phố…</p>}
      {!editor && v && (
        <>
          <section className="life-intro">
            <div>
              <h1>{v.name}</h1>
              <span>
                <UsersThree size={17} />
                {v.package.people.length} cư dân · {v.package.places.length} nơi · Đã chạy{' '}
                {v.revision}/30 ngày
              </span>
            </div>
            <div className="life-row">
              {!trial && (
                <button
                  className="life-primary"
                  disabled={disabled}
                  onClick={() => {
                    location.hash = 'play/world/' + v.id
                  }}
                >
                  <UsersThree /> Nhập vai từ ngày đầu
                </button>
              )}
              {!trial && (
                <button disabled={disabled} onClick={() => setEditor('fork')}>
                  <GitBranch />
                  Tách nhánh
                </button>
              )}
              {remaining > 0 && (
                <>
                  <select
                    value={days}
                    aria-label="Số ngày chạy thêm"
                    disabled={disabled}
                    onChange={(e) => setDays(+e.target.value)}
                  >
                    {Array.from({ length: remaining }, (_, i) => (
                      <option key={i} value={i + 1}>
                        {i + 1} ngày
                      </option>
                    ))}
                  </select>
                  <button className="life-primary" disabled={busy} onClick={advance}>
                    <Play weight="fill" />
                    {busy && pending ? 'Đang chạy…' : pending ? 'Kiểm tra lại' : 'Chạy thêm'}
                  </button>
                </>
              )}
            </div>
          </section>
          <section className="life-clock">
            <div className="life-row">
              <ClockCounterClockwise size={19} />
              <select
                aria-label="Xem lại ngày"
                disabled={disabled || !v.revision}
                value={v.day}
                onChange={(e) => void attempt(() => load(v.id, +e.target.value, minute))}
              >
                {!v.revision && <option value={0}>Ban đầu</option>}
                {Array.from({ length: v.revision }, (_, i) => (
                  <option key={i} value={i + 1}>
                    Ngày {i + 1}
                  </option>
                ))}
              </select>
              <b>{minute === 1440 ? 'Hết ngày' : at(minute)}</b>
              <input
                type="range"
                min="0"
                max="1440"
                value={minute}
                aria-label="Phút trong ngày"
                aria-valuetext={at(minute)}
                disabled={disabled || !v.day}
                onChange={(e) => setMinute(+e.target.value)}
                onPointerUp={(e) => {
                  const m = +e.currentTarget.value
                  if (m !== v.minute) void attempt(() => load(v.id, v.day, m))
                }}
                onKeyUp={(e) => {
                  if (minute !== v.minute) void attempt(() => load(v.id, v.day, minute))
                }}
              />
              <button disabled={disabled || !v.day} onClick={() => void attempt(() => load(v.id))}>
                Mốc mới nhất
              </button>
            </div>
            <div className="life-row life-meta">
              <span>
                Đang xem {v.clock.slice(11, 16)} ·{' '}
                {v.clock.slice(0, 10).split('-').reverse().join('/')} · Giờ Việt Nam
              </span>
              <span>{busy ? 'Đang cập nhật…' : 'Đã tạm dừng'}</span>
            </div>
          </section>
          {!trial && v.revision > 0 && (
            <EncounterPanel
              key={v.id}
              v={v}
              actor={actor}
              disabled={disabled || minute !== v.minute}
              seek={(selectedMinute) => void attempt(() => load(v.id, v.day, selectedMinute))}
            />
          )}
          <div className="life-mobile">
            {[
              ['journal', 'Nhật ký'],
              ['map', 'Cư dân'],
              ['card', name(v, actor)],
            ].map(([key, label]) => (
              <button key={key} aria-pressed={key === tab} onClick={() => setTab(key)}>
                {label}
              </button>
            ))}
          </div>
          <div className={'life-layout show-' + tab}>
            <MapList
              v={v}
              actor={actor}
              select={(id) => {
                setActor(id)
                setTab('card')
              }}
            />
            <div className="life-center">
              {!v.revision ? (
                <div className="life-start">
                  <img src="/shop.svg" alt="" />
                  <h2>Một ngày chưa bắt đầu</h2>
                  <p>
                    Chọn số ngày rồi bấm Chạy thêm. Bạn có thể xem lại từng phút mà không làm thay
                    đổi cảnh quán cơm.
                  </p>
                </div>
              ) : (
                <>
                  <section className="life-summary">
                    {v.package.exchange && (
                      <p>
                        Ca ngày {v.package.exchange.day} · <b>{status[v.exchange]}</b>
                      </p>
                    )}
                    {v.report && (
                      <details>
                        <summary>
                          Lời hứa {money(Number(v.report.amount))} ·{' '}
                          {v.report.status === 'supported'
                            ? 'Có tin nhắn xác nhận'
                            : 'Chưa xác minh'}
                        </summary>
                        <p>
                          {name(v, v.report.source)} đã nhắc lại với {name(v, v.report.target)}.{' '}
                          {v.report.status === 'supported'
                            ? 'Tin nhắn hôm trước xác nhận lời hứa.'
                            : v.report.reason === 'consider'
                              ? 'Tin nhắn hôm trước chỉ nói sẽ cân nhắc.'
                              : 'Chưa có bằng chứng độc lập về lời hứa.'}{' '}
                          Chưa ghi nợ hay chuyển tiền.
                        </p>
                      </details>
                    )}
                    {v.day !== v.revision || v.minute !== 1440 ? (
                      <small>Đang xem lại. Lượt mới nối tiếp ngày {v.revision}.</small>
                    ) : null}
                  </section>
                  <Ledger v={v} actor={actor} key={v.state_hash} />
                </>
              )}
            </div>
            <Card key={actor} v={v} actor={actor} compare={compare} />
          </div>
          <section className="life-replay">
            <div className="life-row">
              <h2>Kiểm tra phát lại</h2>
              <div className="life-row">
                <select
                  value={start}
                  disabled={disabled || !v.revision}
                  aria-label="Mốc phát lại"
                  onChange={(e) => {
                    setStart(+e.target.value)
                    setReceipt(undefined)
                  }}
                >
                  {Array.from({ length: Math.max(1, v.revision) }, (_, i) => (
                    <option key={i} value={i}>
                      {i ? 'Sau ngày ' + i : 'Từ đầu'}
                    </option>
                  ))}
                </select>
                <button
                  disabled={disabled || !v.revision}
                  onClick={() =>
                    void attempt(async () => {
                      setReceipt(await api<Receipt>(root + v.id + '/replay?start=' + start))
                    })
                  }
                >
                  <ArrowsClockwise />
                  Phát lại
                </button>
              </div>
            </div>
            {receipt && (
              <p role="status">
                Khớp {receipt.checkpoints.length} mốc · {receipt.events} sự kiện ·{' '}
                {receipt.inference_calls} lần gọi model
              </p>
            )}
            <small>
              Luật {v.version.slice(0, 10)} · Hạt giống {v.package.seed} ·{' '}
              {v.runs.reduce((n, r) => n + r.elapsed_ms, 0)} ms xử lý
              {v.parent
                ? ' · Tách từ nhánh ' + v.parent.slice(0, 6) + ' ở ngày ' + v.parent_revision
                : ''}
            </small>
            <details>
              <summary>Phiên bản và lịch sử chạy</summary>
              {!trial && (
                <>
                  <p>
                    Tệp bối cảnh có cả việc riêng và dữ kiện ban đầu. Lịch sử chạy và nội dung trò
                    chuyện được giữ trên máy.
                  </p>
                  <button onClick={() => downloadJson('world-package.json', v.package)}>
                    Tải bối cảnh
                  </button>
                </>
              )}
              <pre>
                {JSON.stringify(
                  {
                    engine: v.engine,
                    version: v.version,
                    state_hash: v.state_hash,
                    runs: v.runs,
                    checkpoints: receipt?.checkpoints,
                  },
                  null,
                  2,
                )}
              </pre>
            </details>
          </section>
        </>
      )}
    </div>
  )
}
