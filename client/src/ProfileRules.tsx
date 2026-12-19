import { useEffect, useState } from 'react'
import type { components } from './schema'
import { at } from './lifeText'
import { type EditorProps, type Package, explain, newId } from './worldDraft'
import { Options } from './SocialEditor'
import { Changes, type Field, type Rulings, labels, weekdays } from './RuleImpact'

type Rule = components['schemas']['ProfileRule']
type Preview = { source: Package; rulings?: Rulings; error?: string }
const fields = Object.keys(labels) as Field[]
const defaults: Required<Rule['effects']> = {
  start: 540,
  finish: 1080,
  day_off: 6,
  wage: 180000,
  cash: 100000,
  uniform: 'Tạp dề màu gạch',
  outfit: 'Áo thun trắng',
}

function usePreview(draft: Package, open: boolean) {
  const [result, setResult] = useState<Preview>()
  const incomplete =
    !draft.name.trim() || [...draft.people, ...draft.places].some((p) => !p.name.trim())
  useEffect(() => {
    if (!open || incomplete || !draft.profile_rules?.length) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const response = await fetch('/api/worlds/preview-rules', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(draft),
          signal: controller.signal,
        })
        const data = await response.json()
        if (controller.signal.aborted) return
        if (response.ok) setResult({ source: draft, rulings: data })
        else setResult({ source: draft, error: explain(data.detail, draft, true) })
      } catch {
        if (!controller.signal.aborted)
          setResult({
            source: draft,
            error: 'Chưa kiểm tra được. Kiểm tra kết nối rồi mở lại mục này.',
          })
      }
    }, 280)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [draft, open, incomplete])
  if (incomplete)
    return { source: draft, error: 'Điền đủ tên thế giới, địa điểm và cư dân để xem trước.' }
  return result?.source === draft ? result : undefined
}

function EffectInput({
  field,
  value,
  set,
}: {
  field: Field
  value: string | number
  set: (value: string | number) => void
}) {
  if (field === 'day_off')
    return (
      <select value={value} onChange={(e) => set(+e.target.value)}>
        {weekdays.map((day, i) => (
          <option key={day} value={i}>
            {day}
          </option>
        ))}
      </select>
    )
  if (field === 'start' || field === 'finish')
    return (
      <input
        type="time"
        min={field === 'start' ? '08:00' : '10:00'}
        max={field === 'start' ? '16:00' : '20:00'}
        value={at(+value)}
        onChange={(e) => {
          if (e.target.value) set(e.target.valueAsNumber / 60000)
        }}
      />
    )
  if (field === 'outfit' || field === 'uniform')
    return <input value={value} maxLength={80} onChange={(e) => set(e.target.value)} />
  return (
    <input
      type="number"
      value={value}
      min={0}
      max={field === 'cash' ? 100000000 : 5000000}
      onChange={(e) => set(+e.target.value)}
    />
  )
}

function RuleForm({
  rule,
  draft,
  update,
}: {
  rule: Rule
  draft: Package
  update: (fields: Partial<Rule>) => void
}) {
  const active = fields.filter((k) => rule.effects[k] != null)
  const unused = fields.filter((k) => rule.effects[k] == null)
  const change = (field: Field, value: string | number | null) =>
    update({ effects: { ...rule.effects, [field]: value } })
  return (
    <>
      <div className="rule-inputs">
        <label>
          Tên luật
          <input
            maxLength={80}
            value={rule.name}
            onChange={(e) => update({ name: e.target.value })}
          />
        </label>
        <label>
          Mức ưu tiên
          <input
            type="number"
            min={0}
            max={100}
            value={rule.priority}
            onChange={(e) => update({ priority: +e.target.value })}
          />
        </label>
        <label>
          Nơi làm áp dụng
          <select
            value={rule.work ?? ''}
            onChange={(e) => update({ work: e.target.value || null })}
          >
            <option value="">Mọi nơi làm</option>
            <Options items={draft.places} label="Địa điểm" />
          </select>
        </label>
        <label>
          Vai trò áp dụng
          <select
            value={rule.role}
            onChange={(e) => update({ role: e.target.value as Rule['role'] })}
          >
            <option value="all">Mọi vai trò</option>
            <option value="staff">Nhân viên</option>
            <option value="manager">Quản lý</option>
          </select>
        </label>
        <label>
          Nơi ở áp dụng
          <select
            value={rule.home ?? ''}
            onChange={(e) => update({ home: e.target.value || null })}
          >
            <option value="">Mọi nơi ở</option>
            <Options items={draft.places} label="Địa điểm" />
          </select>
        </label>
        <label>
          Giới hạn theo người
          <select
            value={rule.resident ?? ''}
            onChange={(e) => update({ resident: e.target.value || null })}
          >
            <option value="">Mọi người đủ điều kiện</option>
            <Options items={draft.people} label="Cư dân" />
          </select>
        </label>
      </div>
      <div className="rule-values">
        {active.map((field) => (
          <div key={field}>
            <label>
              {labels[field]}
              <EffectInput
                field={field}
                value={rule.effects[field]!}
                set={(next) => change(field, next)}
              />
            </label>
            <button aria-label={'Bỏ trường ' + labels[field]} onClick={() => change(field, null)}>
              Bỏ
            </button>
          </div>
        ))}
        {unused.length > 0 && (
          <label>
            Thêm trường áp dụng
            <select
              value=""
              onChange={(e) => {
                const field = e.target.value as Field
                if (field) change(field, defaults[field])
              }}
            >
              <option value="">Chọn trường…</option>
              {unused.map((k) => (
                <option key={k} value={k}>
                  {labels[k]}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
    </>
  )
}

function PreviewPanel({
  draft,
  preview,
  person,
  rule,
}: {
  draft: Package
  preview?: Preview
  person: string
  rule: Rule
}) {
  const [viewer, setViewer] = useState<string>()
  if (!preview) return <p role="status">Đang đối chiếu với hồ sơ cư dân…</p>
  if (!preview.rulings) return <p role="alert">{preview.error}</p>
  const results = preview.rulings
  const people = draft.people.filter((p) => Object.hasOwn(results, p.id))
  const selected = people.find((p) => p.id === (viewer ?? person)) ?? people[0]
  const matched = people.filter((p) =>
    results[p.id].some((r) => r.winners.includes(rule.id) || r.overridden.includes(rule.id)),
  )
  return (
    <section className="rule-preview" aria-label="Xem trước tác động">
      <strong>{matched.length} người khớp luật đang chọn</strong>
      <small>
        {matched.length
          ? matched.map((p) => p.name).join(', ')
          : 'Luật sẽ áp dụng khi có cư dân thỏa tất cả điều kiện.'}
      </small>
      {selected && (
        <>
          <label>
            Kết quả sau tất cả các luật
            <select value={selected.id} onChange={(e) => setViewer(e.target.value)}>
              <Options items={people} label="Cư dân" />
            </select>
          </label>
          <Changes pkg={draft} rulings={results} person={selected.id} />
        </>
      )}
    </section>
  )
}

export function ProfileRules({ draft, change, person }: EditorProps & { person: string }) {
  const [open, setOpen] = useState(false)
  const [id, setId] = useState('')
  const rules = draft.profile_rules ?? []
  const rule = rules.find((r) => r.id === id) ?? rules[0]
  const preview = usePreview(draft, open)
  const work = draft.people.find((p) => p.id === person)!.work
  const workplace = draft.places.find((p) => p.id === work)?.name
  const apply = (list: Rule[]) => change({ ...draft, profile_rules: list })
  function add(example: boolean) {
    const standard: Rule = {
      id: newId('rule'),
      name: example ? 'Ca chung' : 'Luật mới',
      work,
      role: 'all',
      priority: 10,
      effects: example
        ? { finish: 1080, wage: 180000, uniform: defaults.uniform }
        : { finish: 1080 },
    }
    const manager: Rule = {
      id: newId('rule'),
      name: 'Quản lý chốt ca',
      work,
      role: 'manager',
      priority: 30,
      effects: { finish: 1170, wage: 260000 },
    }
    apply([...rules, standard, ...(example ? [manager] : [])])
    setId(standard.id)
  }
  return (
    <details className="profile-rules" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Luật áp dụng cho cư dân · {rules.length}/48</summary>
      <p>
        Áp dụng cho cả người thêm sau khi đủ mọi điều kiện. Với từng trường, số ưu tiên lớn hơn sẽ
        thắng. Hồ sơ gốc vẫn được giữ lại.
      </p>
      {!rule && (
        <p>
          Thử đặt giờ tan ca, tiền công và đồng phục chung ở {workplace || 'nơi làm đang chọn'}.
          Quản lý có giờ tan ca và tiền công riêng.
        </p>
      )}
      <div className="rule-bar">
        {rule ? (
          <label>
            Chọn luật
            <select value={rule.id} onChange={(e) => setId(e.target.value)}>
              {rules.map((r, i) => (
                <option key={r.id} value={r.id}>
                  {r.name || 'Luật ' + (i + 1)} · {r.priority}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <button onClick={() => add(true)}>Thử hai luật mẫu</button>
        )}
        <button disabled={rules.length >= 48} onClick={() => add(false)}>
          Thêm luật cư dân
        </button>
        {rule && (
          <button onClick={() => apply(rules.filter((r) => r.id !== rule.id))}>Bỏ luật này</button>
        )}
      </div>
      {rule && (
        <div className="rule-columns">
          <div>
            <RuleForm
              rule={rule}
              draft={draft}
              update={(patch) =>
                apply(rules.map((r) => (r.id === rule.id ? { ...r, ...patch } : r)))
              }
            />
          </div>
          <PreviewPanel
            key={person + ':' + rule.id}
            draft={draft}
            preview={preview}
            person={person}
            rule={rule}
          />
        </div>
      )}
    </details>
  )
}
