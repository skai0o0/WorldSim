import { useState } from 'react'
import type { components } from './schema'

type Schema = components['schemas']
type View = Schema['PlayView']
type Resident = Schema['PlayerCard']
type Usage = Schema['AddressUsage']
type Change = Partial<Usage> & { result: string; speaker: string }
const results: Record<string, string> = {
  accepted: 'Đã nhận lời',
  withdrawn: 'Đã ngừng dùng',
  reported: 'Đã trả lời',
  clarify: 'Hỏi lại',
  silent: 'Im lặng',
  failed: 'Lỗi dịch vụ',
  decline: 'Từ chối',
}
const sources: Record<string, string> = {
  room: 'Nói trực tiếp',
  whisper: 'Nói nhỏ',
  message: 'Nhắn tin',
  call: 'Điện thoại',
}
const scopeName = (v: View, rule: Partial<Usage>) =>
  rule.scope === 'private'
    ? 'Khi nói riêng'
    : rule.scope === 'message'
      ? 'Chỉ khi nhắn tin'
      : rule.scope === 'place'
        ? (v.package.places.find((p) => p.id === rule.site)?.name ?? 'Tại đây')
        : 'Thông thường'
function phrase(rule: Partial<Usage>) {
  const verb = rule.field === 'self_term' ? 'xưng' : 'gọi'
  return (rule.kind === 'withdraw' ? 'Ngừng ' : '') + verb + ' “' + rule.value + '”'
}
export function AddressCard({ v, r }: { v: View; r: Resident }) {
  const active = r.address
  if (!active) return null
  return (
    <div className="address-card">
      <p>
        Với {v.actor_name} · xưng “{active.self_term}”, gọi “{active.address_term}”
      </p>
      <small>{sources[active.channel]}</small>
      {active.rules.map((rule, i) => (
        <p key={i}>
          <b>{scopeName(v, rule)}</b> · {phrase(rule)}
          <small>
            {sources[rule.channel]} · Ngày {Math.floor(rule.at / 1440) + 1},{' '}
            {String(Math.floor(rule.at / 60) % 24).padStart(2, '0')}:
            {String(rule.at % 60).padStart(2, '0')}
          </small>
        </p>
      ))}
    </div>
  )
}

export function AddressTrace({ v, step }: { v: View; step: View['trace'][number] }) {
  const item = step.form as Change | undefined
  if (!item) return null
  const form = step.address as { self_term: string; address_term: string }
  const name = v.residents.find((p) => p.id === item.speaker)?.name
  return (
    <div className="play-episode">
      <b>
        Xưng hô · {name} → {v.actor_name}
      </b>
      <p>
        {results[item.result]}
        {item.value && ' · ' + phrase(item)}
      </p>
      {item.kind === 'request' && <p>{scopeName(v, item)}</p>}
      <p>
        Đang xưng “{form.self_term}”, gọi “{form.address_term}”
      </p>
    </div>
  )
}

export function AddressDraft({
  v,
  person,
  channel,
  locked,
  draft,
}: {
  v: View
  person: string
  channel: string
  locked: boolean
  draft: (text: string) => void
}) {
  const [field, setField] = useState<Usage['field']>('address_term')
  const [value, setValue] = useState('')
  const [scope, setScope] = useState('general')
  const speaker = v.residents.find((r) => r.id === person)
  if (!speaker?.address) return null
  const me = v.residents.find((r) => r.id === v.actor)!
  const pair = me.connections.find((t) => t.target === person)
  const remote =
    channel === 'message' &&
    v.package.bonds.find((b) => b.actor === v.actor && b.target === person)?.forms?.message
  const preferred = remote ? remote.own : pair?.self_term
  const own =
    preferred &&
    /^(anh|chị|cô|chú|dì|bác|em|con|bạn|cháu|tui|tớ|cậu|tôi|mình|tao|mày)$/iu.test(preferred)
      ? preferred
      : 'mình'
  const term = field === 'self_term' ? 'xưng' : 'gọi ' + own
  const current = channel === 'room' ? 'general' : 'private'
  const where =
    scope === 'place'
      ? 'Ở đây, '
      : scope === 'private'
        ? 'Lúc nói riêng, '
        : scope === 'message'
          ? 'Khi nhắn tin, '
          : 'Từ giờ '
  const clean = value.trim().replace(/\s+/g, ' ')
  const valid = /^\p{L}{1,12}( \p{L}{1,12}){0,2}$/u.test(clean.normalize('NFC'))
  const verb = term[0].toUpperCase() + term.slice(1)
  return (
    <details className="address-draft">
      <summary>Xưng hô với {speaker.name}</summary>
      <div>
        <select
          aria-label="Điều muốn đổi"
          value={field}
          onChange={(e) => setField(e.target.value as Usage['field'])}
        >
          <option value="address_term">Gọi {me.name}</option>
          <option value="self_term">{speaker.name} tự xưng</option>
        </select>
        <input
          aria-label="Từ xưng hô"
          placeholder={field === 'address_term' ? 'Ví dụ, Út' : 'Ví dụ, tui'}
          value={value}
          maxLength={26}
          onChange={(e) => setValue(e.target.value)}
        />
        <select
          aria-label="Hoàn cảnh xưng hô"
          value={scope === 'general' ? current : scope}
          onChange={(e) => setScope(e.target.value)}
        >
          {channel === 'room' && (
            <>
              <option value="general">Thông thường</option>
              <option value="place">Chỉ ở đây</option>
            </>
          )}
          <option value="private">Khi nói riêng</option>
          <option value="message">Chỉ khi nhắn tin</option>
        </select>
      </div>
      <p>
        {channel === 'room'
          ? 'Người ở gần cũng nghe được lời đề nghị.'
          : 'Bạn có thể sửa câu trước khi gửi.'}
      </p>
      <div>
        <button
          disabled={locked || !valid}
          onClick={() => draft(where + 'cứ ' + term + ' là ' + clean + ' nha.')}
        >
          Soạn lời đề nghị
        </button>
        <button
          disabled={locked || !valid}
          onClick={() => draft('Đừng ' + term + ' là ' + clean + ' nữa nha.')}
        >
          Soạn lời ngừng dùng
        </button>
        <button disabled={locked} onClick={() => draft(verb + ' là gì vậy?')}>
          Hỏi cách xưng hô
        </button>
      </div>
    </details>
  )
}
