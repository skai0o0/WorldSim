import { useState, useEffect } from 'react'
import { ArrowRight, Plus, ClockCounterClockwise, MapPin, UsersThree } from '@phosphor-icons/react'
import { api, ApiError } from './api'
import { at } from './lifeText'
import WorldEditor from './WorldEditor'
import PlaySession from './PlaySession'
import type { components } from './schema'
import './play.css'

type Schema = components['schemas']
type Package = Schema['Package']
type Save = Schema['PlaySave']
type World = Schema['World']

function Setup({ pkg }: { pkg: Package }) {
  const [actor, setActor] = useState(pkg.people[1].id)
  const [place, setPlace] = useState(pkg.places[0].id)
  const [clock, setClock] = useState('12:05')
  const [setting, setSetting] = useState('')
  const [person, setPerson] = useState(pkg.people[0].id)
  const [voices, setVoices] = useState<Record<string, string>>({})
  const [notes, setNotes] = useState<Record<string, string>>({})
  const [water, setWater] = useState<Record<string, number>>({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [id] = useState(() => crypto.randomUUID())
  const profile = pkg.people.find((p) => p.id === actor)!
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
      <fieldset disabled={busy}>
        <div className="play-roles">
          {pkg.people.map((p) => (
            <button key={p.id} aria-pressed={actor === p.id} onClick={() => setActor(p.id)}>
              <b>{p.name}</b>
              <small>
                {p.age} tuổi · {p.job}
              </small>
            </button>
          ))}
        </div>
        <p className="play-bio">
          {profile.goal} · Ca {at(profile.start)} – {at(profile.finish)}
        </p>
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
            Ghi chú riêng của người tạo · Chỉ hiện trên thẻ
            <input
              maxLength={400}
              value={notes[person] || ''}
              onChange={(e) => setNotes({ ...notes, [person]: e.target.value })}
            />
          </label>
        </details>
        <details>
          <summary>Ly nước có sẵn trên bàn</summary>
          {pkg.places.map((p) => (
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
          ))}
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
  const [error, setError] = useState('')
  useEffect(() => {
    if (mode === 'save') return
    let live = true
    Promise.all([
      api<Package[]>('worlds/templates'),
      api<World[]>('worlds'),
      api<Save[]>('play'),
      mode === 'world' ? api<Schema['WorldView']>('worlds/' + id + '?day=0') : undefined,
    ])
      .then(([t, w, s, v]) => {
        if (live) {
          setTemplates(t)
          setWorlds(w)
          setSaves(s)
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
  }, [mode, id])
  if (mode === 'save') return <PlaySession id={id} />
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
      ) : !pkg ? (
        <p role="status">Đang mở danh sách thế giới…</p>
      ) : route === '#create' ? (
        <div className="life">
          <WorldEditor
            templates={templates}
            cancel={() => {
              location.hash = 'play'
            }}
            saved={(w) => {
              location.hash = 'play/world/' + w.id
            }}
          />
        </div>
      ) : (
        <div className="play-home">
          <section>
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
                aria-pressed={t === pkg}
                key={t.name}
                onClick={() => setPackage(t)}
              >
                {t.name}
                <small>{t.people.length} người</small>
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
          <Setup key={JSON.stringify(pkg)} pkg={pkg} />
        </div>
      )}
    </div>
  )
}
