import type { components } from './schema'
import { romanticEvents } from './Courtship'
import { at, money } from './lifeText'
import { Avatar, StatRow } from './avatar'

type Schema = components['schemas']
type View = Schema['PlayView']
type Resident = Schema['PlayerCard']
type Traits = Schema['Temperament']
type Rule = Schema['FriendshipRule']

const axes: Record<keyof Traits, string> = {
  initiative: 'Chủ động',
  generosity: 'Rộng rãi',
  patience: 'Kiên nhẫn',
  focus: 'Tập trung',
  discretion: 'Kín đáo',
}
const labels: Record<string, string> = {
  ...romanticEvents,
  family: 'Người nhà',
  colleague: 'Đồng nghiệp',
  neighbor: 'Hàng xóm',
  friend: 'Bạn bè',
  acquaintance: 'Người quen',
  offered: 'Đang chờ trả lời',
  accepted: 'Đã thành bạn',
  declined: 'Đã từ chối',
  ended: 'Đã dừng tình bạn',
  company: 'Ngồi chơi cùng nhau',
  shared: 'Chia cơm',
  accepted_meal: 'Nhận lời mời ăn cơm',
  helped: 'Được mời ăn',
  practice: 'Theo đuổi dự tính riêng',
  missed_meal: 'Lỡ bữa',
  care: 'Được quan tâm',
  hurt: 'Bị tổn thương',
  repair: 'Nhận lời xin lỗi',
  pressure: 'Bị ép buộc',
  exhaustion: 'Quá mệt',
  rejected: 'Bị từ chối',
  present: 'Thấy có mặt trong ca',
  kept_secret: 'Giữ kín bí mật',
  confided: 'Tâm sự riêng',
  agreed_close: 'Đồng ý ngồi sát',
  refused_close: 'Từ chối ngồi sát',
  agreed_kiss: 'Đồng ý hôn',
  refused_kiss: 'Từ chối hôn',
  agreed_intimate: 'Đồng ý gần gũi',
  refused_intimate: 'Từ chối gần gũi',
  agreed_explicit: 'Đồng ý thân mật trọn vẹn',
  refused_explicit: 'Từ chối thân mật',
  suggest_private_room: 'Đề nghị sang chỗ riêng tư',
  slow_down_intimacy: 'Xin chậm lại',
  intimate_withdrawn: 'Đã dừng lại',
}
const describe = (key: string) => labels[key] || 'Trải nghiệm khác'
const changes = (values: Record<string, number>) =>
  Object.entries(values)
    .map(([key, value]) => axes[key as keyof Traits] + ' ' + (value > 0 ? '+' : '') + value)
    .join(' · ')
export const initialRule: Rule = {
  closeness: 50,
  trust: 55,
  max_friction: 10,
  days_together: 5,
  cooldown_days: 3,
}
const limits: Record<keyof Rule, string> = {
  closeness: 'Gần gũi tối thiểu',
  trust: 'Tin tưởng tối thiểu',
  max_friction: 'Va chạm tối đa',
  days_together: 'Số ngày có dịp gần nhau',
  cooldown_days: 'Số ngày chờ khi bị từ chối',
}
export const initialTraits: Traits = {
  initiative: 50,
  generosity: 50,
  patience: 50,
  focus: 50,
  discretion: 50,
}

export function PersonalitySettings({
  traits,
  setTraits,
  rule,
  setRule,
}: {
  traits: Traits
  setTraits: (values: Traits) => void
  rule: Rule
  setRule: (values: Rule) => void
}) {
  return (
    <>
      <div className="play-pair">
        {(Object.keys(axes) as (keyof Traits)[]).map((key) => (
          <label key={key}>
            {axes[key]}
            <input
              type="number"
              min={0}
              max={100}
              value={traits[key]}
              onChange={(e) =>
                setTraits({
                  ...traits,
                  [key]: Math.min(100, Math.max(0, Math.trunc(+e.target.value))),
                })
              }
            />
          </label>
        ))}
      </div>
      <b>Điều kiện cân nhắc kết bạn trong phiên</b>
      <small>Áp dụng cho mọi cư dân. Mỗi người vẫn có thể từ chối.</small>
      <div className="play-pair">
        {(Object.keys(limits) as (keyof Rule)[]).map((key) => {
          const days = key.endsWith('days') || key.startsWith('days')
          const min = days ? 1 : 0,
            max = days ? 30 : 100
          return (
            <label key={key}>
              {limits[key]}
              <input
                type="number"
                min={min}
                max={max}
                value={rule[key]}
                onChange={(e) =>
                  setRule({
                    ...rule,
                    [key]: Math.min(max, Math.max(min, Math.trunc(+e.target.value))),
                  })
                }
              />
            </label>
          )
        })}
      </div>
    </>
  )
}

export function Growth({ r, v }: { r: Resident; v: View }) {
  if (!r.development) return null
  const { traits, history, today } = r.development
  const pursuit = v.package.people.find((p) => p.id === r.id)?.pursuit
  return (
    <details className="play-growth">
      <summary>Thay đổi qua từng ngày</summary>
      <div className="play-traits">
        {(Object.keys(axes) as (keyof Traits)[]).map((key) => (
          <StatRow key={key} label={axes[key]} value={traits[key]} tone="calm" />
        ))}
      </div>
      <p>
        {pursuit === 'savings'
          ? 'Đã để dành ' + money(r.progress)
          : (pursuit === 'study' ? 'Học thêm' : 'Làm đồ thủ công') + ' · ' + r.progress + ' buổi'}
      </p>
      <small>Hôm nay · {today.length ? today.map(describe).join(', ') : 'Chưa có thay đổi'}</small>
      {!history.length && <p>Các thay đổi được tính vào cuối ngày.</p>}
      {history
        .slice()
        .reverse()
        .map((e) => (
          <div className="play-episode" key={e.day}>
            <b>
              Ngày {e.day} · Hệ số {(e.rate / 100).toLocaleString('vi-VN')}
            </b>
            <p>{changes(e.changes) || 'Chưa thay đổi'}</p>
            <small>{e.causes.map(describe).join(', ')}</small>
          </div>
        ))}
    </details>
  )
}

export function Network({ r, v, select }: { r: Resident; v: View; select: (id: string) => void }) {
  const rule = v.friendship_rule
  return (
    <div className="play-network">
      <h3>Quan hệ của {r.name}</h3>
      <small>Chỉ số theo góc nhìn của {r.name}. Chọn một người để xem chiều ngược lại.</small>
      {v.private_circle.includes(r.id) && <p>Không muốn kết bạn mới.</p>}
      {!r.connections.length && <p>Chưa có mối quan hệ nào được ghi nhận.</p>}
      {r.connections.map((t) => {
        const other = v.residents.find((p) => p.id === t.target)!
        const near =
          r.place && r.place === other.place && r.activity !== 'sleep' && other.activity !== 'sleep'
        return (
          <div key={t.target} className="play-connection">
            <div className="conn-head">
              <Avatar id={other.id} name={other.name} size="sm" />
              <div className="conn-title">
                <button onClick={() => select(t.target)}>
                  {r.name} → {other.name}
                </button>
                <p>
                  {describe(t.kind)}
                  {labels[t.friendship] ? ' · ' + labels[t.friendship] : ''}
                </p>
              </div>
            </div>
            {t.courtship && (
              <div className="play-episode">
                <b>{describe('date_' + t.courtship.status)}</b>
                <small>
                  Người ngỏ lời · {t.courtship.initiator === r.id ? r.name : other.name}
                </small>
                <small>
                  Ngày {1 + Math.floor(t.courtship.at / 1440)} · {at(t.courtship.at % 1440)}
                </small>
              </div>
            )}
            <small className="conn-terms">
              {near ? 'Trực tiếp' : 'Nhắn tin'} · Xưng “{t.self_term}”, gọi “{t.address_term}”
            </small>
            <div className="play-stats">
              <StatRow label="Gần gũi" value={t.closeness} tone="jade" />
              <StatRow label="Tin tưởng" value={t.trust} tone="calm" />
              <StatRow label="Va chạm" value={t.friction} tone="warn" />
              <StatRow label="Quý mến" value={t.affection} tone="warm" />
              <StatRow label="Thu hút" value={t.attraction} tone="warm" />
            </div>
            <small>
              {t.days_together} ngày có dịp gần nhau{t.source ? ' · ' + describe(t.source) : ''}
            </small>
            {t.initiator && t.changed_at != null && (
              <small>
                {t.friendship === 'ended' ? 'Người dừng' : 'Người ngỏ lời'} ·{' '}
                {t.initiator === r.id ? r.name : other.name} · Ngày{' '}
                {1 + Math.floor(t.changed_at / 1440)}, {at(t.changed_at % 1440)}
              </small>
            )}
          </div>
        )
      })}
      <details className="play-growth">
        <summary>Điều kiện cân nhắc kết bạn</summary>
        {(Object.keys(limits) as (keyof Rule)[]).map((k) => (
          <p key={k}>
            {limits[k]} · {rule[k]}
          </p>
        ))}
      </details>
    </div>
  )
}

export function SocialTrace({
  v,
  rows,
}: {
  v: View
  rows: {
    actor: string
    target?: string
    kind: string
    day?: number
    changes?: Record<string, number>
    deltas?: Record<string, number>
    cause?: string
  }[]
}) {
  const name = (id: string) => v.residents.find((p) => p.id === id)?.name
  return (
    <details className="play-growth">
      <summary>Đời sống và quan hệ · {rows.length}</summary>
      {rows.map((e, i) => (
        <p key={i}>
          {name(e.actor)}
          {e.target && ' → ' + name(e.target)} ·{' '}
          {e.changes ? 'Ngày ' + e.day + ' · ' + changes(e.changes) : describe(e.kind)}
          {e.deltas && (
            <small>
              {describe(e.cause ?? '')} ·{' '}
              {Object.entries(e.deltas)
                .map(
                  ([k, n]) =>
                    (k === 'affection' ? 'Quý mến' : 'Thu hút') + ' ' + (n > 0 ? '+' : '') + n,
                )
                .join(' · ')}
            </small>
          )}
        </p>
      ))}
    </details>
  )
}
