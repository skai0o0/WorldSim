import type { components } from './schema'
import type { Package } from './worldDraft'
import { at, money } from './lifeText'
import './profileRules.css'

type Schema = components['schemas']
export type Rulings = Schema['WorldView']['rulings']
export type Field = Schema['FieldRuling']['field']
export const labels: Record<Field, string> = {
  start: 'Vào ca',
  finish: 'Tan ca',
  day_off: 'Ngày nghỉ',
  wage: 'Tiền công mỗi ca',
  cash: 'Tiền ban đầu',
  uniform: 'Đồng phục',
  outfit: 'Trang phục',
}
export const weekdays = ['Thứ hai', 'Thứ ba', 'Thứ tư', 'Thứ năm', 'Thứ sáu', 'Thứ bảy', 'Chủ nhật']
function format(field: Field, value: number | string) {
  if (typeof value === 'string') return value
  if (field === 'day_off') return weekdays[value]
  if (field === 'start' || field === 'finish') return at(value)
  return money(value)
}

function forPerson(rulings: Rulings, id: string) {
  return Object.hasOwn(rulings, id) ? rulings[id] : []
}

export function effectiveProfile(pkg: Package, rulings: Rulings, id: string) {
  const base = pkg.people.find((p) => p.id === id)!
  const updates = forPerson(rulings, id)
  return updates.reduce((p, r) => ({ ...p, [r.field]: r.value }), base)
}

type Props = { pkg: Package; rulings: Rulings; person: string }
export function Changes({ pkg, rulings, person }: Props) {
  const info = forPerson(rulings, person)
  const names = (ids: string[]) =>
    ids.map((id) => pkg.profile_rules?.find((r) => r.id === id)?.name).join(', ')
  return (
    <div className="rule-change-list">
      {info.map((r) => (
        <div key={r.field} className="rule-change">
          <span>{labels[r.field]}</span>
          <div>
            {r.original !== r.value && (
              <>
                <span>{format(r.field, r.original)}</span> →{' '}
              </>
            )}
            <b>{format(r.field, r.value)}</b>
          </div>
          <small>
            {names(r.winners)} · ưu tiên {r.priority}
            {r.overridden.length > 0 && ' · Thay cho ' + names(r.overridden)}
          </small>
        </div>
      ))}
    </div>
  )
}

export function RuleImpact(props: Props) {
  const count = forPerson(props.rulings, props.person).length
  if (!count) return null
  return (
    <details className="rule-impact" key={props.person}>
      <summary>Luật đang áp dụng · {count} trường</summary>
      <Changes {...props} />
    </details>
  )
}
