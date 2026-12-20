import { useState, useEffect, lazy, Suspense } from 'react'
import { ArrowRight, Plus, ClockCounterClockwise, MapPin, UsersThree } from '@phosphor-icons/react'
import { api, ApiError } from './api'
import { at } from './lifeText'
import { Avatar } from './avatar'
import WorldEditor from './WorldEditor'
import { effectiveProfile, RuleImpact } from './RuleImpact'
import { restaurant } from './ZoneEditor'
import { DatingSettings, datingDefaults } from './Courtship'
import { initialRule, initialTraits, PersonalitySettings } from './Relationships'
import type { components } from './schema'
import './play.css'

const PlaySession = lazy(() => import('./PlaySession'))

type Schema = components['schemas']
type Package = Schema['Package']
type Save = Schema['PlaySave']
type World = Schema['World']
type Memory = Schema['PlayMemory']

function QuickStart({ pkg }: { pkg: Package }) {
  const [id] = useState(() => crypto.randomUUID())
  const [eveningId] = useState(() => crypto.randomUUID())
  const [dateId] = useState(() => crypto.randomUUID())
  const [tableId] = useState(() => crypto.randomUUID())
  const [loanId] = useState(() => crypto.randomUUID())
  const [history, setHistory] = useState<'open' | 'consider' | 'promise'>('open')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(false)
  async function enter(example: 'rain' | 'evening' | 'date' | 'table' | 'loan') {
    setBusy(true)
    setError(false)
    const owner = 'resident_01'
    const actor = 'resident_02'
    const loanWorld: Package = {
      ...pkg,
      name: 'Lời hứa hôm qua',
      people: pkg.people.map((p) => (p.id === owner ? { ...p, cash: 2100000 } : p)),
      prior_message:
        history === 'open'
          ? null
          : {
              author: owner,
              recipient: actor,
              minute: 1125,
              terms: history,
              amount: 5000000,
            },
    }
    try {
      const next = await api<Schema['PlayView']>(
        'play',
        example === 'table' || example === 'loan'
          ? {
              id: example === 'loan' ? loanId : tableId,
              package:
                example === 'loan'
                  ? loanWorld
                  : {
                      ...pkg,
                      name: 'Bàn sát cửa',
                      places: pkg.places.map((p) =>
                        p.id === 'rice_shop' ? { ...p, zones: restaurant() } : p,
                      ),
                    },
              actor,
              minute: 725,
              place: 'rice_shop',
            }
          : example === 'date'
            ? {
                id: dateId,
                package: { ...pkg, name: 'Lời ngỏ' },
                actor,
                minute: 1200,
                place: 'rooms',
                interests: [
                  {
                    owner: 'resident_03',
                    toward: actor,
                    attraction: 68,
                    approach: 'open',
                    hand_holding: 'ask',
                  },
                ],
                dating_rule: { ...datingDefaults, days_together: 1, closeness: 42 },
              }
            : example === 'evening'
              ? {
                  id: eveningId,
                  package: { ...pkg, name: 'Sau giờ tan ca' },
                  actor,
                  minute: 1200,
                  place: 'rooms',
                  friendship_rule: { ...initialRule, days_together: 2, closeness: 44 },
                  temperaments: { resident_03: { ...initialTraits, initiative: 62 } },
                }
              : {
                  id,
                  package: { ...pkg, name: 'Bữa mưa ở quán' },
                  actor,
                  minute: 725,
                  place: 'rice_shop',
                  water: { rice_shop: 1 },
                  boundaries: { [owner]: 'Không cho người khác xem nhật ký của mình.' },
                  memories: [
                    [90, 'Vy và Mai đi chợ hoa mua cúc vàng cho má.'],
                    [
                      5110,
                      'Hồi đi học hai chị em lấy tấm bảng thực đơn của quán cơm che đầu chạy về trong cơn mưa rào.',
                    ],
                    [310, 'Vy cho Mai mượn bộ màu nước để vẽ thiệp tặng bạn.'],
                  ].map(([days_ago, text]) => ({
                    owner,
                    contact: actor,
                    days_ago,
                    text,
                    disclosure: 'pair',
                  })),
                },
      )
      location.hash = 'play/save/' + next.id + '/' + example
    } catch {
      setBusy(false)
      setError(true)
    }
  }
  return (
    <div className="play-quick">
      <div className="quick-card">
        <button className="play-go" disabled={busy} onClick={() => enter('loan')}>
          Chơi ngay · Lời hứa hôm qua <ArrowRight size={17} />
        </button>
        <small>Vy nhắc chuyện mượn 5 triệu. Thử đổi tin nhắn cũ của Mai rồi so sánh hai phiên.</small>
        <label className="loan-history">
          Tin nhắn hôm qua
          <select
            value={history}
            disabled={busy}
            onChange={(e) => setHistory(e.target.value as typeof history)}
          >
            <option value="open">Chưa có bằng chứng</option>
            <option value="consider">Mai nói sẽ cân nhắc</option>
            <option value="promise">Mai hứa cho mượn</option>
          </select>
        </label>
      </div>
      <div className="quick-card">
        <button className="play-go" disabled={busy} onClick={() => enter('table')}>
          Chơi ngay · Bàn sát cửa <ArrowRight size={17} />
        </button>
        <small>Tìm Huy ở bàn sát cửa. Thử chờ xem anh đi đâu giữa ca.</small>
      </div>
      <div className="quick-card">
        <button className="play-go" disabled={busy} onClick={() => enter('rain')}>
          Chơi ngay · Bữa mưa ở quán <ArrowRight size={17} />
        </button>
        <small>Gặp Mai lúc 12:05. Thử gợi lại một kỷ niệm riêng của hai chị em.</small>
      </div>
      <div className="quick-card">
        <button className="play-go" disabled={busy} onClick={() => enter('evening')}>
          Chơi ngay · Sau giờ tan ca <ArrowRight size={17} />
        </button>
        <small>
          Về dãy trọ lúc 20:00. Phiên thử rút ngắn thời gian cân nhắc kết bạn còn hai ngày.
        </small>
      </div>
      <div className="quick-card">
        <button className="play-go" disabled={busy} onClick={() => enter('date')}>
          Chơi ngay · Lời ngỏ <ArrowRight size={17} />
        </button>
        <small>
          Huy có cảm tình với Vy. Thử trò chuyện sau ca làm rồi tự quyết xem Vy có muốn hẹn hò không.
        </small>
      </div>
      {error && <p role="alert">Chưa mở được phiên. Thử lại để tiếp tục.</p>}
    </div>
  )
}

function Setup({ pkg, source }: { pkg: Package; source?: Schema['WorldView'] }) {
  const [actor, setActor] = useState(pkg.people[1].id)
  const [place, setPlace] = useState(pkg.places[0].id)
  const [clock, setClock] = useState('12:05')
  const [setting, setSetting] = useState('')
  const [person, setPerson] = useState(pkg.people[0].id)
  const [voices, setVoices] = useState<Record<string, string>>({})
  const [notes, setNotes] = useState<Record<string, string>>({})
  const [boundaries, setBoundaries] = useState<Record<string, string>>({})
  const [memories, setMemories] = useState<Memory[]>([])
  const [owner, setOwner] = useState(pkg.people[0].id)
  const [temperaments, setTemperaments] = useState<Record<string, Schema['Temperament']>>({})
  const [rule, setRule] = useState(initialRule)
  const [interests, setInterests] = useState<Schema['RomanticInterest'][]>([])
  const [datingRule, setDatingRule] = useState(datingDefaults)
  const [circle, setCircle] = useState<string[]>([])
  const [character, setCharacter] = useState(pkg.people[0].id)
  const npc = character === actor ? pkg.people.find((p) => p.id !== actor)!.id : character
  const personal = memories.filter((m) => m.owner === owner)
  const updateMemory = (item: Memory, fields: Partial<Memory>) =>
    setMemories((all) => all.map((m) => (m === item ? { ...m, ...fields } : m)))
  const [water, setWater] = useState<Record<string, number>>({})
  const [roleQuery, setRoleQuery] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [id] = useState(() => crypto.randomUUID())
  const profile = effectiveProfile(pkg, source?.rulings ?? {}, actor)
  const queryNorm = roleQuery.trim().toLocaleLowerCase('vi-VN')
  const visiblePeople = queryNorm
    ? pkg.people.filter(
        (p) =>
          p.name.toLocaleLowerCase('vi-VN').includes(queryNorm) ||
          p.job.toLocaleLowerCase('vi-VN').includes(queryNorm),
      )
    : pkg.people
  async function start() {
    if (!clock || busy) return
    setBusy(true)
    const [hour, minute] = clock.split(':').map(Number)
    try {
      const next = await api<Schema['PlayView']>('play', {
        id,
        package: pkg,
        actor,
        minute: hour * 60 + minute,
        place,
        setting,
        voices,
        notes,
        boundaries,
        temperaments,
        friendship_rule: rule,
        interests: interests.filter((i) => i.owner !== actor),
        dating_rule: datingRule,
        private_circle: circle.filter((id) => id !== actor),
        memories: memories.filter((m) => m.text.trim()),
        water,
      })
      location.hash = 'play/save/' + next.id
    } catch (e) {
      setError(
        e instanceof ApiError && e.message === 'closed'
          ? 'Nơi này chưa mở cửa. Chọn thời điểm hoặc nơi khác.'
          : 'Chưa mở được phiên. Kiểm tra kết nối rồi thử lại.',
      )
      setBusy(false)
    }
  }
  return (
    <div className="play-setup">
      <h1>{pkg.name}</h1>
      <p className="subtle">
        <UsersThree />
        {pkg.people.length} cư dân <MapPin /> {pkg.places.length} địa điểm ·{' '}
        {pkg.start_date.split('-').reverse().join('/')}
      </p>
      {source && (
        <a className="play-new" href={'#play/edit/' + source.id}>
          <Plus size={17} /> Tạo nhánh để sửa luật hoặc thêm cư dân
        </a>
      )}
      <fieldset disabled={busy}>
        {pkg.people.length > 12 && (
          <input
            type="search"
            className="role-search"
            aria-label="Tìm cư dân vào vai"
            placeholder="Tìm theo tên hoặc nghề nghiệp…"
            value={roleQuery}
            onChange={(e) => setRoleQuery(e.target.value)}
          />
        )}
        <div className="play-roles">
          {visiblePeople.map((p) => (
            <button key={p.id} aria-pressed={actor === p.id} onClick={() => setActor(p.id)}>
              <div className="role-card-row">
                <Avatar id={p.id} name={p.name} size="sm" />
                <div className="role-card-copy">
                  <b>{p.name}</b>
                  <small>
                    {p.age} tuổi · {p.job}
                  </small>
                </div>
              </div>
            </button>
          ))}
        </div>
        <p className="play-bio">
          {profile.goal} · Ca {at(profile.start)} – {at(profile.finish)}
        </p>
        {source && <RuleImpact pkg={pkg} rulings={source.rulings} person={actor} />}
        <div className="play-pair">
          <label>
            Nơi bắt đầu
            <select value={place} onChange={(e) => setPlace(e.target.value)}>
              {pkg.places.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Giờ vào vai
            <input type="time" value={clock} onChange={(e) => setClock(e.target.value)} />
          </label>
        </div>
        <details>
          <summary>Bối cảnh và giọng nói</summary>
          <label>
            Điều mọi người đều biết
            <textarea
              placeholder="Hôm nay là ngày đầu chợ đêm mở lại."
              maxLength={450}
              value={setting}
              onChange={(e) => setSetting(e.target.value)}
            />
          </label>
          <label>
            Nhân vật
            <select value={person} onChange={(e) => setPerson(e.target.value)}>
              {pkg.people.map((p) => (
                <option value={p.id} key={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Cách nói chuyện
            <input
              maxLength={400}
              placeholder="Nói gọn, hay pha trò, giọng miền Nam"
              value={voices[person] || ''}
              onChange={(e) => setVoices({ ...voices, [person]: e.target.value })}
            />
          </label>
          <label>
            Giới hạn riêng khi trò chuyện
            <textarea
              value={boundaries[person] || ''}
              placeholder="Không muốn nói chuyện tiền nhà trước mặt khách."
              maxLength={400}
              onChange={(e) => setBoundaries({ ...boundaries, [person]: e.target.value })}
            />
            <small>Chỉ dùng để chọn phản ứng. Không gửi cho model viết lời.</small>
          </label>
          <label>
            Ghi chú riêng của người tạo · Chỉ hiện trên thẻ
            <input
              maxLength={400}
              value={notes[person] || ''}
              onChange={(e) => setNotes({ ...notes, [person]: e.target.value })}
            />
          </label>
        </details>
        <details>
          <summary>Tính cách và quan hệ</summary>
          <label>
            Cư dân tự quyết
            <select value={npc} onChange={(e) => setCharacter(e.target.value)}>
              {pkg.people
                .filter((p) => p.id !== actor)
                .map((p) => (
                  <option value={p.id} key={p.id}>
                    {p.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Khi có cơ hội kết bạn mới
            <select
              value={circle.includes(npc) ? 'closed' : 'open'}
              onChange={(e) =>
                setCircle(
                  e.target.value === 'closed' ? [...circle, npc] : circle.filter((i) => i !== npc),
                )
              }
            >
              <option value="open">Tự cân nhắc</option>
              <option value="closed">Không muốn kết bạn mới</option>
            </select>
          </label>
          <small>
            Thang 0–100. Những trải nghiệm lặp lại qua nhiều ngày có thể làm các chỉ số thay đổi.
          </small>
          <PersonalitySettings
            traits={temperaments[npc] ?? initialTraits}
            setTraits={(values) => setTemperaments({ ...temperaments, [npc]: values })}
            rule={rule}
            setRule={setRule}
          />
        </details>
        <DatingSettings
          pkg={pkg}
          actor={actor}
          values={interests}
          change={setInterests}
          rule={datingRule}
          setRule={setDatingRule}
        />
        <details>
          <summary>Ký ức trước ngày đầu{memories.length ? ' · ' + memories.length : ''}</summary>
          <label>
            Người nhớ
            <select value={owner} onChange={(e) => setOwner(e.target.value)}>
              {pkg.people.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <small>
            Ký ức thuộc về một người. Người được nhắc tới có thể nhớ khác hoặc chưa biết chuyện.
          </small>
          {personal.map((m, index) => (
            <div className="play-episode" key={index}>
              <div className="play-pair">
                <label>
                  Chuyện với
                  <select
                    value={m.contact}
                    onChange={(e) => updateMemory(m, { contact: e.target.value })}
                  >
                    {pkg.people
                      .filter((p) => p.id !== owner)
                      .map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                  </select>
                </label>
                <label>
                  Số ngày trước
                  <input
                    type="number"
                    min={1}
                    max={36500}
                    value={m.days_ago}
                    onChange={(e) =>
                      updateMemory(m, {
                        days_ago: Math.max(1, Math.min(36500, Math.trunc(+e.target.value))),
                      })
                    }
                  />
                </label>
              </div>
              <label>
                Chuyện còn nhớ
                <textarea
                  value={m.text}
                  maxLength={240}
                  placeholder="Bữa mưa lớn, hai đứa lấy tấm bảng thực đơn che đầu chạy về."
                  onChange={(e) => updateMemory(m, { text: e.target.value })}
                />
              </label>
              <label>
                Khi nào có thể nhắc lại
                <select
                  value={m.disclosure}
                  onChange={(e) =>
                    updateMemory(m, { disclosure: e.target.value as Memory['disclosure'] })
                  }
                >
                  <option value="pair">Chỉ khi nói nhỏ hoặc nhắn riêng</option>
                  <option value="open">Cả khi nói trước mọi người</option>
                </select>
              </label>
              <button
                type="button"
                onClick={() => setMemories((all) => all.filter((value) => value !== m))}
              >
                Bỏ ký ức
              </button>
            </div>
          ))}
          <button
            className="play-new"
            disabled={personal.length >= 12 || memories.length >= 96}
            onClick={() =>
              setMemories([
                ...memories,
                {
                  owner,
                  contact: pkg.people.find((p) => p.id !== owner)!.id,
                  days_ago: 1,
                  text: '',
                  disclosure: 'pair',
                },
              ])
            }
          >
            <Plus /> Thêm ký ức
          </button>
        </details>
        <details>
          <summary>Ly nước có sẵn trên bàn</summary>
          {pkg.places.map((p) =>
            p.zones?.length ? (
              <p key={p.id}>{p.name} · Đã đặt ly theo từng khu trong thế giới.</p>
            ) : (
              <label key={p.id}>
                {p.name}
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={water[p.id] ?? 0}
                  onChange={(e) =>
                    setWater({
                      ...water,
                      [p.id]: Math.max(0, Math.min(100, Math.trunc(+e.target.value))),
                    })
                  }
                />
              </label>
            ),
          )}
        </details>
        {error && <p role="alert">{error}</p>}
        <button className="play-go" disabled={!clock} onClick={start}>
          {busy ? 'Đang mở phiên…' : 'Vào vai ' + profile.name} <ArrowRight size={19} />
        </button>
      </fieldset>
    </div>
  )
}

export default function Play({ route }: { route: string }) {
  const [, mode, id] = route.split('/')
  const [templates, setTemplates] = useState<Package[]>([])
  const [worlds, setWorlds] = useState<World[]>([])
  const [saves, setSaves] = useState<Save[]>([])
  const [pkg, setPackage] = useState<Package>()
  const [source, setSource] = useState<Schema['WorldView']>()
  const fromWorld = mode === 'world' || mode === 'edit'
  const [error, setError] = useState('')
  useEffect(() => {
    if (mode === 'save') return
    setError('')
    let live = true
    Promise.all([
      api<Package[]>('worlds/templates'),
      api<World[]>('worlds'),
      api<Save[]>('play'),
      fromWorld ? api<Schema['WorldView']>('worlds/' + id + '?day=0') : undefined,
    ])
      .then(([t, w, s, v]) => {
        if (live) {
          setTemplates(t)
          setWorlds(w)
          setSaves(s)
          setSource(v)
          setPackage(v?.package ?? t[0])
        }
      })
      .catch(() => {
        if (live)
          setError(
            'Không tải được dữ liệu phiên này. Kiểm tra trình duyệt đang dùng hoặc trở về trang chính.',
          )
      })
    return () => {
      live = false
    }
  }, [mode, id, fromWorld])
  if (mode === 'save')
    return (
      <Suspense fallback={<p role="status">Đang mở phiên…</p>}>
        <PlaySession id={id} example={route.split('/')[3]} />
      </Suspense>
    )
  return (
    <div className="play-shell">
      <div className="play-head">
        <a className="play-brand" href="#play">
          <img src="/mark.svg" alt="" /> WorldSim
        </a>
        <div>
          <a href="#worlds">Khu phố</a>
          <a href="#chat">Chat & cảnh thử</a>
        </div>
      </div>
      {error ? (
        <p role="alert">
          {error} <a href="#play">Trang chính</a>
        </p>
      ) : !pkg || (fromWorld && source?.id !== id) ? (
        <p role="status">Đang mở danh sách thế giới…</p>
      ) : route === '#create' || mode === 'edit' ? (
        <div className="life">
          <WorldEditor
            key={route}
            parent={mode === 'edit' ? source : undefined}
            templates={templates}
            cancel={() => {
              location.hash = mode === 'edit' ? 'play/world/' + id : 'play'
            }}
            saved={(w) => {
              location.hash = 'play/world/' + w.id
            }}
          />
        </div>
      ) : (
        <div className="play-home">
          <section>
            <QuickStart pkg={templates[0]} />
            <h2>Thế giới</h2>
            <a className="play-new" href="#create">
              <Plus size={17} /> Tạo thế giới
            </a>
            {worlds.length > 0 && (
              <label>
                Đã tạo
                <select
                  value={templates.includes(pkg) ? '' : (id ?? '')}
                  onChange={(e) => {
                    location.hash = e.target.value ? 'play/world/' + e.target.value : 'play'
                  }}
                >
                  <option value="">Chọn thế giới…</option>
                  {worlds.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name} · {w.id.slice(0, 5)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {templates.map((t) => (
              <button
                className="play-choice"
                aria-pressed={t.name === pkg.name}
                key={t.name}
                onClick={() => setPackage(t)}
              >
                <span className="choice-main">
                  <b>{t.name}</b>
                  <small>
                    {t.people.length} người · {t.places.length} nơi
                    {t.intimacy_mode === 'romantic_fade' ? ' · Lược cảnh' : ''}
                    {t.intimacy_mode === 'adult_explicit' ? ' · 18+' : ''}
                  </small>
                </span>
              </button>
            ))}
            <h2>
              <ClockCounterClockwise size={21} /> Chơi tiếp
            </h2>
            {!saves.length && <p className="subtle">Các phiên tự lưu sẽ hiện ở đây.</p>}
            {saves.map((s) => (
              <a className="play-save" key={s.id} href={'#play/save/' + s.id}>
                <b>
                  {s.name} · {s.actor_name}
                </b>
                <small>
                  {s.revision} bước · {new Date(s.updated_at).toLocaleString('vi-VN')}
                </small>
              </a>
            ))}
          </section>
          <Setup
            key={pkg === source?.package ? source.id : JSON.stringify(pkg)}
            pkg={pkg}
            source={pkg === source?.package ? source : undefined}
          />
        </div>
      )}
    </div>
  )
}
