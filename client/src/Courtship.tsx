import { useState } from 'react'
import type { components } from './schema'
import { at } from './lifeText'
type Schema = components['schemas']
type Interest = Schema['RomanticInterest']
type Rule = Schema['DatingRule']
type View = Schema['PlayView']

export const datingDefaults: Rule = {
  attraction: 55,
  closeness: 50,
  trust: 55,
  max_friction: 8,
  days_together: 4,
}
const ruleLabels: Record<keyof Rule, string> = {
  attraction: 'Thu hút tối thiểu',
  closeness: 'Gần gũi tối thiểu để hẹn hò',
  trust: 'Tin tưởng tối thiểu để hẹn hò',
  max_friction: 'Va chạm tối đa khi ngỏ lời',
  days_together: 'Số ngày gặp gỡ trước khi hẹn hò',
}
export const romanticEvents: Record<string, string> = {
  date_invited: 'Ngỏ lời hẹn hò',
  date_dating: 'Đang hẹn hò',
  date_declined: 'Đã từ chối hẹn hò',
  date_ended: 'Đã chia tay',
  date_withdrawn: 'Đã rút lời ngỏ',
  date_expired: 'Lời ngỏ đã hết hạn',
  feelings: 'Thay đổi tình cảm',
  ask_hand: 'Xin phép nắm tay',
  refused_hand: 'Từ chối nắm tay',
  agreed_hand: 'Đồng ý nắm tay',
  held_hand: 'Nắm tay',
  released: 'Buông tay',
  cancelled: 'Dừng lại',
  permission_expired: 'Hết thời gian đã đồng ý',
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
export function DatingSettings({
  pkg,
  actor,
  values,
  change,
  rule,
  setRule,
}: {
  pkg: Schema['Package']
  actor: string
  values: Interest[]
  change: (items: Interest[]) => void
  rule: Rule
  setRule: (rule: Rule) => void
}) {
  const people = pkg.people.filter((p) => p.id !== actor)
  const [selected, setSelected] = useState(people[0].id)
  const owner = selected === actor ? people[0].id : selected
  const options = pkg.people.filter(
    (p) =>
      p.id !== owner &&
      !pkg.bonds.some(
        (b) =>
          b.kind === 'family' &&
          ((b.actor === owner && b.target === p.id) || (b.actor === p.id && b.target === owner)),
      ),
  )
  const own = values.filter((i) => i.owner === owner)
  const available = options.filter((p) => !own.some((i) => i.toward === p.id))
  function update(item: Interest, patch: Partial<Interest>) {
    change(values.map((i) => (i === item ? { ...i, ...patch } : i)))
  }
  return (
    <details>
      <summary>Cảm tình và hẹn hò</summary>
      <p>Chọn người có cảm tình. Mỗi chiều được khai báo riêng. Bỏ trống nếu chưa rõ.</p>
      <label>
        Người có cảm tình
        <select value={owner} onChange={(e) => setSelected(e.target.value)}>
          {people.map((p) => (
            <option value={p.id} key={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </label>
      {own.map((item) => (
        <div className="play-episode" key={item.toward}>
          <div className="play-pair">
            <label>
              Hướng về
              <select
                value={item.toward}
                onChange={(e) => update(item, { toward: e.target.value })}
              >
                {options
                  .filter((p) => p.id === item.toward || available.includes(p))
                  .map((p) => (
                    <option value={p.id} key={p.id}>
                      {p.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Thu hút ban đầu
              <input
                type="number"
                min={0}
                max={100}
                value={item.attraction}
                onChange={(e) =>
                  update(item, {
                    attraction: Math.min(100, Math.max(0, Math.trunc(+e.target.value))),
                  })
                }
              />
            </label>
          </div>
          <label>
            Chuyện hẹn hò
            <select
              value={item.approach}
              onChange={(e) => update(item, { approach: e.target.value as Interest['approach'] })}
            >
              <option value="open">Có thể chủ động ngỏ lời</option>
              <option value="reserved">Chỉ cân nhắc khi được hỏi</option>
              <option value="unavailable">Không muốn hẹn hò</option>
            </select>
          </label>
          <label>
            Khi được hỏi nắm tay
            <select
              value={item.hand_holding}
              onChange={(e) =>
                update(item, { hand_holding: e.target.value as Interest['hand_holding'] })
              }
            >
              <option value="avoid">Không muốn</option>
              <option value="ask">Cân nhắc riêng từng lần</option>
            </select>
          </label>
          <label>
            Mức gần gũi tối đa
            <select
              value={item.intimacy_ceiling ?? 'hand'}
              onChange={(e) =>
                update(item, {
                  intimacy_ceiling: e.target.value as NonNullable<Interest['intimacy_ceiling']>,
                })
              }
            >
              <option value="hand">Chỉ nắm tay / ngồi gần</option>
              <option value="kiss">Ôm và hôn</option>
              <option value="intimate">Thân mật trọn vẹn (18+)</option>
            </select>
          </label>
          <label>
            Yêu cầu riêng tư
            <select
              value={item.privacy_preference ?? 'private_room'}
              onChange={(e) =>
                update(item, {
                  privacy_preference: e.target.value as NonNullable<
                    Interest['privacy_preference']
                  >,
                })
              }
            >
              <option value="any_quiet">Chỗ ít người</option>
              <option value="private_room">Phòng riêng không có người khác</option>
              <option value="private_locked">Phòng riêng đã khóa cửa</option>
            </select>
          </label>
          <button type="button" onClick={() => change(values.filter((i) => i !== item))}>
            Xóa cảm tình
          </button>
        </div>
      ))}
      <button
        className="play-new"
        disabled={!available.length || values.length >= 256}
        onClick={() =>
          change([
            ...values,
            {
              owner,
              toward: available[0].id,
              attraction: 55,
              approach: 'open',
              hand_holding: 'avoid',
              intimacy_ceiling: 'hand',
              privacy_preference: 'private_room',
              requires_dating: true,
            },
          ])
        }
      >
        Thêm cảm tình một phía
      </button>
      <b>Điều kiện để cân nhắc hẹn hò</b>
      <small>Áp dụng cho cả phiên. Người được hỏi có thể từ chối.</small>
      <div className="play-pair">
        {(Object.keys(ruleLabels) as (keyof Rule)[]).map((key) => {
          const day = key === 'days_together'
          return (
            <label key={key}>
              {ruleLabels[key]}
              <input
                type="number"
                min={day ? 1 : 0}
                max={day ? 30 : 100}
                value={rule[key]}
                onChange={(e) =>
                  setRule({
                    ...rule,
                    [key]: Math.min(
                      day ? 30 : 100,
                      Math.max(day ? 1 : 0, Math.trunc(+e.target.value)),
                    ),
                  })
                }
              />
            </label>
          )
        })}
      </div>
    </details>
  )
}

export function PersonalActions({ v, send }: { v: View; send: (value: string) => Promise<void> }) {
  const me = v.residents.find((p) => p.id === v.actor)!
  const hand = v.hand_request
  const p = v.residents.find((p) => p.id === hand?.target)
  const intimate = v.intimacy
  const partner = v.residents.find((x) => x.id === intimate?.partner)
  return (
    <>
      {intimate && partner && (
        <div className="play-invite">
          <span>
            {intimate.stage === 'afterglow'
              ? 'Đang ở cạnh ' + partner.name
              : 'Đang gần gũi với ' + partner.name}
          </span>
          <button onClick={() => void send('*Tôi dừng lại.*')}>Dừng lại</button>
        </div>
      )}
      {hand && p && (
        <div className="play-invite">
          <span>
            {hand.status === 'agreed' ? p.name + ' đồng ý nắm tay' : 'Đang nắm tay ' + p.name} · tới{' '}
            {at(hand.expires_at % 1440)}
          </span>
          {hand.status === 'agreed' && (
            <button onClick={() => void send('*Tôi nắm tay ' + p.name + '.*')}>Nắm tay</button>
          )}
          <button onClick={() => void send('*Tôi buông tay.*')}>
            {hand.status === 'holding' ? 'Buông tay' : 'Dừng lại'}
          </button>
        </div>
      )}
      {me.connections.map((link) => {
        const offer = link.courtship
        if (offer?.status !== 'invited') return null
        const other = v.residents.find((p) => p.id === link.target)!
        if (!me.place || other.place !== me.place || other.activity === 'sleep') return null
        if (offer.initiator === me.id) {
          return (
            <div className="play-invite" key={link.target}>
              <span>
                Chờ {other.name} trả lời
                {offer.expires_at != null ? ' · tới ' + at(offer.expires_at % 1440) : ''}
              </span>
              <button
                onClick={() => void send('*Tôi chờ ' + other.name + ' trả lời chuyện hẹn hò.*')}
              >
                Thử lại
              </button>
              <button
                onClick={() => void send('*Tôi rút lại lời ngỏ hẹn hò với ' + other.name + '.*')}
              >
                Rút lại lời ngỏ
              </button>
            </div>
          )
        }
        return (
          <div className="play-invite" key={link.target}>
            <span>
              {other.name} ngỏ lời hẹn hò
              {offer.expires_at != null ? ' · tới ' + at(offer.expires_at % 1440) : ''}
            </span>
            <button onClick={() => void send('*Tôi nhận lời hẹn hò với ' + other.name + '.*')}>
              Đồng ý hẹn hò
            </button>
            <button onClick={() => void send('*Tôi từ chối hẹn hò với ' + other.name + '.*')}>
              Từ chối hẹn hò
            </button>
          </div>
        )
      })}
    </>
  )
}
