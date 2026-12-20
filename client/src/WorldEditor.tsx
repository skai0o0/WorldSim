import { useEffect, useState } from 'react'
import type { EditorDraft, TrialTab } from './creatorSession'
import { ArrowRight, Buildings, PencilSimple, X } from '@phosphor-icons/react'
import type { components } from './schema'

import { Addresses, Options, Rules } from './SocialEditor'
import ZoneEditor from './ZoneEditor'
import { ProfileRules } from './ProfileRules'
import {
  type Package,
  emptyWorld,
  explain,
  makePerson,
  newId,
  personInUse,
  placeInUse,
} from './worldDraft'

type Schema = components['schemas']

export default function WorldEditor({
  templates,
  trial,
  onDraft,
  parent,
  cancel,
  saved,
}: {
  templates: Package[]
  trial?: TrialTab
  onDraft?: (data: EditorDraft) => void
  parent?: Schema['WorldView']
  cancel?: () => void
  saved: (world: Schema['World']) => void
}) {
  const [blank] = useState(() => emptyWorld(templates[0].start_date))
  const [source, setSource] = useState(trial ? blank : (parent?.package ?? templates[0]))
  const [draft, setDraft] = useState(trial?.editor?.draft ?? source)
  const [raw, setRaw] = useState<string>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [identity] = useState(() => trial?.creationId ?? crypto.randomUUID())
  const [person, setPerson] = useState(trial?.editor?.person ?? 0)
  const [site, setSite] = useState(trial?.editor?.site ?? 0)
  useEffect(() => {
    onDraft?.({ draft, person, site })
  }, [onDraft, draft, person, site])
  const selected = draft.people[person]
  const place = draft.places[site]
  const canRemovePerson = draft.people.length > 2 && !personInUse(draft, selected.id)
  const canRemovePlace = draft.places.length > 2 && !placeInUse(draft, place.id)
  function choose(t: Package) {
    setSource(t)
    setDraft(t)
    setSite(0)
    setPerson(0)
    setRaw(undefined)
    setError('')
  }
  const field = (key: keyof typeof selected, value: string | number | boolean) => {
    setDraft({
      ...draft,
      people: draft.people.map((p, i) => (i === person ? { ...p, [key]: value } : p)),
    })
  }
  const locationField = <K extends keyof typeof place>(key: K, value: (typeof place)[K]) => {
    setDraft({
      ...draft,
      places: draft.places.map((p, i) => (i === site ? { ...p, [key]: value } : p)),
    })
  }
  async function save() {
    setError('')
    setBusy(true)
    try {
      const pkg = raw === undefined ? draft : JSON.parse(raw)
      const response = await fetch('/api/worlds', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          id: identity,
          trial_id: trial?.id,
          package: pkg,
          parent: parent?.id,
          parent_revision: parent?.revision,
        }),
      })
      const data = await response.json()
      if (!response.ok) {
        setError(explain(data.detail, raw === undefined ? draft : undefined))
        return
      }
      saved(data)
    } catch (e) {
      setError(
        e instanceof SyntaxError
          ? 'JSON chưa đúng cú pháp.'
          : 'Chưa xác nhận được. Bấm lại để kiểm tra cùng mã tạo.',
      )
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="life-editor">
      <div className="life-row">
        <h1>{parent ? 'Tạo nhánh đối chiếu' : 'Tạo khu phố'}</h1>
        {cancel && (
          <button onClick={cancel} disabled={busy} aria-label="Đóng trình tạo">
            <X size={20} />
          </button>
        )}
      </div>
      <p>
        {parent
          ? 'Chạy từ ngày đầu với luật mới. Nhánh gốc vẫn giữ nguyên.'
          : trial
            ? 'Dùng dữ liệu hư cấu. Có thể bỏ qua mục đổi ca và khoản vay.'
            : 'Chọn một bối cảnh hoặc tự đặt địa điểm, cư dân và lịch làm việc.'}
      </p>
      <fieldset disabled={busy}>
        {!parent && !trial && (
          <div className="life-templates">
            {[...templates, blank].map((t) => (
              <button
                key={t.name}
                aria-pressed={source === t}
                onClick={() => {
                  if (source !== t) choose(t)
                }}
              >
                <Buildings size={22} />
                <span>
                  {t === blank ? 'Tự thiết kế' : t.name}
                  <small>
                    {t.people.length} người · {t.places.length} nơi
                  </small>
                </span>
              </button>
            ))}
          </div>
        )}
        {raw === undefined ? (
          <div className="life-fields" key={source.name}>
            {source === blank && (
              <p className="life-guide">
                Bắt đầu bằng tên thế giới. Đặt tên cho hai nơi và hai cư dân trong các mục bên dưới.
                Bạn có thể thêm người, chọn nơi làm, rồi đặt cách xưng hô. Đổi ca và khoản vay đều
                tùy chọn.
              </p>
            )}
            <label>
              Tên thế giới
              <input
                value={draft.name}
                onChange={(e) => setDraft({ ...draft, name: e.target.value })}
              />
            </label>
            <label>
              Ngày đầu
              <input
                type="date"
                value={draft.start_date}
                onChange={(e) => setDraft({ ...draft, start_date: e.target.value })}
              />
            </label>
            <label>
              Hạt giống
              <input
                type="number"
                min="0"
                value={draft.seed}
                onChange={(e) => setDraft({ ...draft, seed: Number(e.target.value) })}
              />
            </label>
            {draft.boards.map((rule, i) => (
              <label key={i}>
                Bảng ca · {draft.places.find((p) => p.id === rule.site)?.name || 'Chưa đặt tên'} ·
                luật {i + 1}
                <select
                  value={rule.audience}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      boards: draft.boards.map((r, j) =>
                        i === j ? { ...r, audience: e.target.value as typeof rule.audience } : r,
                      ),
                    })
                  }
                >
                  <option value="staff">Nhân viên tại chỗ</option>
                  <option value="managers">Chỉ quản lý</option>
                  <option value="closed">Không đăng</option>
                </select>
              </label>
            ))}
            <label>
              Giá một phần ăn (đ)
              <input
                type="number"
                value={draft.meal_price}
                step="1000"
                onChange={(e) => setDraft({ ...draft, meal_price: Number(e.target.value) })}
              />
            </label>
            <label>
              Mức độ thân mật của thế giới
              <select
                value={draft.intimacy_mode ?? 'general'}
                onChange={(e) =>
                  setDraft({
                    ...draft,
                    intimacy_mode: e.target.value as NonNullable<Package['intimacy_mode']>,
                  })
                }
              >
                <option value="general">Chung (lãng mạn nhẹ)</option>
                <option value="romantic_fade">Lãng mạn (lược cảnh nóng)</option>
                <option value="adult_explicit">Người lớn (18+ tường minh)</option>
              </select>
            </label>
            {draft.exchange && (
              <label>
                Ngày đổi ca
                <input
                  type="number"
                  min="2"
                  max="30"
                  value={draft.exchange.day}
                  onChange={(e) =>
                    setDraft({
                      ...draft,
                      exchange: { ...draft.exchange!, day: Number(e.target.value) },
                    })
                  }
                />
              </label>
            )}
            {(draft.report || draft.prior_message) && (
              <label>
                Tin nhắn từ hôm trước
                <select
                  value={draft.prior_message?.terms ?? 'none'}
                  onChange={(e) => {
                    const choice = e.target.value
                    setDraft({
                      ...draft,
                      prior_message:
                        choice === 'none'
                          ? null
                          : {
                              ...(draft.prior_message ?? {
                                author: draft.report!.listener,
                                recipient: draft.report!.speaker,
                                amount: draft.report!.amount,
                                minute: 1200,
                              }),
                              terms: choice === 'promise' ? 'promise' : 'consider',
                            },
                    })
                  }}
                >
                  <option value="none">Không có dữ kiện</option>
                  <option value="consider">Chỉ hẹn sẽ cân nhắc</option>
                  <option value="promise">Có lời hứa rõ ràng</option>
                </select>
              </label>
            )}
            <details open={source === blank}>
              <summary>Địa điểm và đường đi · {draft.places.length}/12</summary>
              <div className="life-fields">
                <label>
                  Địa điểm
                  <select value={site} onChange={(e) => setSite(+e.target.value)}>
                    {draft.places.map((p, i) => (
                      <option key={p.id} value={i}>
                        {p.name || 'Địa điểm ' + (i + 1)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Tên địa điểm
                  <input
                    value={place.name}
                    onChange={(e) => locationField('name', e.target.value)}
                  />
                </label>
                <label>
                  Phần ăn mỗi ngày
                  <input
                    type="number"
                    min={0}
                    value={place.meals}
                    onChange={(e) => locationField('meals', +e.target.value)}
                  />
                </label>
                <label>
                  Phút đi bộ tới ngã ba
                  <input
                    type="number"
                    min={1}
                    value={place.walk}
                    onChange={(e) => locationField('walk', +e.target.value)}
                  />
                </label>
                <button
                  disabled={draft.places.length >= 12}
                  onClick={() => {
                    setSite(draft.places.length)
                    setDraft({
                      ...draft,
                      places: [
                        ...draft.places,
                        { id: newId('place'), name: '', meals: 2, walk: 5 },
                      ],
                    })
                  }}
                >
                  Thêm địa điểm
                </button>
                <button
                  disabled={!canRemovePlace}
                  onClick={() => {
                    setSite(0)
                    setDraft({ ...draft, places: draft.places.filter((p) => p !== place) })
                  }}
                >
                  Bỏ địa điểm
                </button>
                {!canRemovePlace && (
                  <small className="life-guide">
                    {draft.places.length <= 2
                      ? 'Cần ít nhất hai địa điểm.'
                      : 'Muốn bỏ nơi này, hãy chuyển cư dân và gỡ các luật liên quan trước.'}
                  </small>
                )}
              </div>
              <ZoneEditor
                key={place.id}
                place={place}
                people={draft.people}
                change={(zones) => locationField('zones', zones)}
              />
            </details>
            <details open={source === blank}>
              <summary>Cư dân và lịch làm · {draft.people.length}/32</summary>
              <div className="life-fields">
                <label>
                  Cư dân
                  <select value={person} onChange={(e) => setPerson(+e.target.value)}>
                    {draft.people.map((p, i) => (
                      <option key={p.id} value={i}>
                        {p.name || 'Cư dân ' + (i + 1)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Tên gọi
                  <input value={selected.name} onChange={(e) => field('name', e.target.value)} />
                </label>
                {(['home', 'work'] as const).map((k) => (
                  <label key={k}>
                    {k === 'home' ? 'Nơi ở' : 'Nơi làm'}
                    <select value={selected[k]} onChange={(e) => field(k, e.target.value)}>
                      <Options items={draft.places} label="Địa điểm" />
                    </select>
                  </label>
                ))}
                <label>
                  Tuổi
                  <input
                    type="number"
                    min={18}
                    max={105}
                    value={selected.age}
                    onChange={(e) => field('age', +e.target.value)}
                  />
                </label>
                <label>
                  Vai trò
                  <select
                    value={selected.manager ? 'manager' : 'staff'}
                    onChange={(e) => field('manager', e.target.value === 'manager')}
                  >
                    <option value="staff">Nhân viên</option>
                    <option value="manager">Quản lý</option>
                  </select>
                </label>
                <label>
                  Công việc
                  <input value={selected.job} onChange={(e) => field('job', e.target.value)} />
                </label>
                <label>
                  Mục tiêu
                  <input value={selected.goal} onChange={(e) => field('goal', e.target.value)} />
                </label>
                <label>
                  Việc riêng
                  <select
                    value={selected.pursuit}
                    onChange={(e) => field('pursuit', e.target.value)}
                  >
                    <option value="savings">Tiết kiệm</option>
                    <option value="study">Học</option>
                    <option value="craft">Làm thủ công</option>
                  </select>
                </label>
                <label>
                  Ngày nghỉ
                  <select
                    value={selected.day_off}
                    onChange={(e) => field('day_off', +e.target.value)}
                  >
                    {[
                      'Thứ hai',
                      'Thứ ba',
                      'Thứ tư',
                      'Thứ năm',
                      'Thứ sáu',
                      'Thứ bảy',
                      'Chủ nhật',
                    ].map((d, i) => (
                      <option key={d} value={i}>
                        {d}
                      </option>
                    ))}
                  </select>
                </label>
                {(['start', 'finish'] as const).map((k) => (
                  <label key={k}>
                    {k === 'start' ? 'Vào ca' : 'Tan ca'}
                    <input
                      type="time"
                      min={k === 'start' ? '08:00' : '10:00'}
                      max={k === 'start' ? '16:00' : '20:00'}
                      value={new Date(selected[k] * 60000).toISOString().slice(11, 16)}
                      onChange={(e) => {
                        if (e.target.value) field(k, e.target.valueAsNumber / 60000)
                      }}
                    />
                  </label>
                ))}
                <label>
                  Tiền ban đầu (đ)
                  <input
                    type="number"
                    min={0}
                    max={100000000}
                    value={selected.cash}
                    onChange={(e) => field('cash', +e.target.value)}
                  />
                </label>
                <label>
                  Tiền công mỗi ca (đ)
                  <input
                    type="number"
                    min={0}
                    max={5000000}
                    value={selected.wage}
                    onChange={(e) => field('wage', +e.target.value)}
                  />
                </label>
                <label>
                  Trang phục
                  <input
                    value={selected.outfit}
                    onChange={(e) => field('outfit', e.target.value)}
                  />
                </label>
                <label>
                  Đồng phục
                  <input
                    value={selected.uniform}
                    onChange={(e) => field('uniform', e.target.value)}
                  />
                </label>
                <button
                  disabled={draft.people.length >= 32}
                  onClick={() => {
                    setPerson(draft.people.length)
                    setDraft({
                      ...draft,
                      people: [
                        ...draft.people,
                        makePerson(newId('resident'), selected.home, selected.work),
                      ],
                    })
                  }}
                >
                  Thêm cư dân
                </button>
                <button
                  disabled={!canRemovePerson}
                  onClick={() => {
                    setPerson(0)
                    setDraft({ ...draft, people: draft.people.filter((p) => p !== selected) })
                  }}
                >
                  Bỏ cư dân
                </button>
                {!canRemovePerson && (
                  <small className="life-guide">
                    {draft.people.length <= 2
                      ? 'Cần ít nhất hai cư dân.'
                      : 'Muốn bỏ người này, hãy gỡ các luật, vị trí, quan hệ, tin nhắn và đề nghị có liên quan trước.'}
                  </small>
                )}
              </div>
            </details>
            <ProfileRules draft={draft} change={setDraft} person={selected.id} />
            <Addresses draft={draft} change={setDraft} />
            <Rules draft={draft} change={setDraft} />
          </div>
        ) : (
          <label>
            Dữ liệu đầy đủ · JSON
            <small>
              Dán nội dung tệp bối cảnh đã tải để tạo một bản riêng từ ngày đầu. Dữ liệu được kiểm
              tra khi lưu.
            </small>
            <textarea
              rows={16}
              spellCheck={false}
              value={raw}
              onChange={(e) => setRaw(e.target.value)}
            />
          </label>
        )}
        {error && <p role="alert">{error}</p>}
        <div className="life-row life-actions">
          {!trial && (
            <button
              onClick={() => setRaw(raw === undefined ? JSON.stringify(draft, null, 2) : undefined)}
            >
              <PencilSimple />
              {raw === undefined ? 'Sửa JSON' : 'Bỏ sửa JSON'}
            </button>
          )}
          <button className="life-primary" onClick={save}>
            {busy ? 'Đang lưu…' : parent ? 'Lưu nhánh mới' : 'Tạo thế giới'}
            <ArrowRight size={17} />
          </button>
        </div>
      </fieldset>
    </section>
  )
}
