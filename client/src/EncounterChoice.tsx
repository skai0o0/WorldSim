import { useEffect, useState } from 'react'
import { DeviceMobile, ForkKnife, PauseCircle } from '@phosphor-icons/react'
import { api } from './api'
import { at, money, name, type View } from './lifeText'
import type { components } from './schema'

type Schema = components['schemas']
type Observation = Schema['MealObservation']
type Notice = Schema['ShiftObservation']
type Exchange = Schema['Encounter']

export const labels: Record<string, string> = {
  open: 'Đọc tin',
  later: 'Nhắc sau 5 phút',
  unread: 'Để nguyên chưa đọc',
  accept_cover: 'Nhắn nhận ca',
  decline_cover: 'Nhắn từ chối',
  no_reply: 'Không trả lời',
  send_request: 'Gửi tin nhắn',
  skip_request: 'Không gửi',
  submit: 'Gửi quản lý duyệt',
  withhold: 'Không gửi',
  confirm: 'Duyệt đổi ca',
  deny: 'Không duyệt',
  buy: 'Mua một phần',
  skip: 'Không mua',
  share: 'Mời ăn chung',
  keep: 'Không chia',
  accept: 'Nhận phần cơm',
  decline: 'Từ chối',
  resume: 'Làm tiếp',
  discard: 'Bỏ phần còn lại',
}

export function describeMeal(v: View, actor: string, obs: Observation) {
  const person = name(v, actor)
  const other = obs.other ? name(v, obs.other) : ''
  const descriptions: Record<string, string> = {
    buy: person + ' mua một phần cơm hết ' + money(obs.amount ?? 0) + '.',
    no_funds: person + ' không đủ tiền mua cơm.',
    sold_out: 'Đến lượt ' + person + ' thì hết cơm.',
    skipped: person + ' không mua cơm.',
    offered: person + ' mời ' + other + ' ăn chung.',
    invited: other + ' mời ' + person + ' ăn chung.',
    received: person + ' nhận phần cơm ' + other + ' chia.',
    gave: other + ' nhận phần cơm ' + person + ' chia.',
    declined: person + ' từ chối phần cơm ' + other + ' mời.',
    refused: other + ' từ chối phần cơm ' + person + ' mời.',
    kept: person + ' giữ phần cơm của mình.',
  }
  return descriptions[obs.kind]
}

export function describeNotice(v: View, row: Notice) {
  if (row.kind === 'alert') return 'Điện thoại báo có tin nhắn mới.'
  if (row.kind === 'roster')
    return 'Bảng phân ca ngày ' + row.due + ' ghi tên ' + name(v, row.value) + '.'
  if (row.channel === 'notice' || row.channel === 'review')
    return (
      name(v, row.cover) +
      ' làm thay ' +
      name(v, row.worker) +
      ' ngày ' +
      row.due +
      (row.kind === 'confirmed' ? ' · Đã duyệt.' : ' · Chưa được duyệt.')
    )
  const sent = row.channel === 'sent'
  const other = name(v, sent ? row.target : row.source)
  const prefix = sent ? 'Đã nhắn cho ' + other : 'Đã đọc tin của ' + other
  const meaning =
    row.kind === 'cover_request'
      ? 'Nhờ làm thay'
      : row.kind === 'accept_cover'
        ? 'Đồng ý làm thay'
        : 'Từ chối làm thay'
  return (
    prefix + ' · ' + meaning + ' ngày ' + row.due + '.' + (row.reason ? ' ' + row.reason + '.' : '')
  )
}

export function Receipts({
  v,
  c,
  person,
  topic,
}: {
  v: View
  c: Exchange
  person: string
  topic: 'shifts' | 'meals'
}) {
  const [items, setItems] = useState<(Observation | Notice)[]>()
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    setItems(undefined)
    setError(false)
    void api<(Observation | Notice)[]>('encounters/' + c.id + '/' + topic + '/' + person)
      .then((rows) => {
        if (active) setItems(rows)
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
    }
  }, [c.id, c.revision, person, topic])
  return (
    <section className={'meal-receipts ' + topic}>
      <b>
        {topic === 'meals' ? 'Bữa trưa' : 'Đổi ca'} theo góc nhìn của {name(v, person)}
      </b>
      {error ? (
        <p role="alert">Chưa tải được những gì người này biết.</p>
      ) : !items ? (
        <p>Đang tải…</p>
      ) : items.length === 0 ? (
        <p>Chưa có ghi nhận.</p>
      ) : (
        items.map((row) => (
          <p key={row.number}>
            <time>{at(row.minute)}</time> ·{' '}
            {'other' in row ? describeMeal(v, person, row) : describeNotice(v, row)}
            {'sent' in row && row.sent != null && <small>Gửi lúc {at(row.sent)}</small>}
            {'self_term' in row && row.self_term && (
              <small>
                Người gửi xưng “{row.self_term}”, gọi “{row.address_term}”.
              </small>
            )}
          </p>
        ))
      )}
    </section>
  )
}

function stepText(step: Exchange['remainder'][number]) {
  if (step.kind === 'wait') return 'Đợi ' + String(step.seconds) + ' giây'
  if (step.kind === 'say') return '“' + String(step.body) + '”'
  return 'Chưa thực hiện được · ' + String(step.source)
}

export function EncounterChoice({
  v,
  c,
  disabled,
  send,
}: {
  v: View
  c: Exchange
  disabled: boolean
  send: (text: string) => void
}) {
  const choice = c.choice
  if (!choice) return null
  const continuation = choice.kind === 'continuation'
  const meal = ['order', 'offer', 'receive'].includes(choice.kind)
  const other = choice.other ? name(v, choice.other) : ''
  const role = name(v, c.actor)
  const prompt = {
    inbox: 'Bạn muốn đọc tin nhắn bây giờ không?',
    cover_reply: other + ' nhờ bạn trực thay ngày mai. Bạn trả lời sao?',
    cover_busy: 'Ngày mai bạn có ca rồi. Bạn muốn trả lời ' + other + ' không?',
    request: 'Bạn muốn nhờ ' + other + ' trực thay ngày mai không?',
    submission: other + ' nhận lời rồi. Bạn muốn gửi quản lý duyệt không?',
    review:
      'Bạn có duyệt cho ' + other + ' trực thay ' + name(v, choice.worker) + ' ngày mai không?',
    order: 'Bạn có mua cơm trưa không?',
    offer: other + ' chưa có phần. Bạn có muốn chia cơm không?',
    receive: 'Bạn có nhận phần cơm ' + other + ' mời không?',
    continuation: 'Bạn có muốn làm tiếp phần còn lại?',
  }[choice.kind]
  return (
    <section className="meal-choice" aria-label="Quyết định của bạn">
      <div className="meal-head">
        {continuation ? (
          <PauseCircle size={19} />
        ) : meal ? (
          <ForkKnife size={19} />
        ) : (
          <DeviceMobile size={19} />
        )}
        {continuation
          ? 'Đang tạm dừng'
          : meal
            ? 'Bữa trưa'
            : choice.kind === 'review'
              ? 'Đổi ca'
              : 'Tin nhắn riêng'}{' '}
        · {role} · {c.clock.slice(11, 19)}
      </div>
      <h4>{prompt}</h4>
      {choice.reason && <p>Lý do · {choice.reason}</p>}
      {choice.kind === 'submission' && (
        <small>Quản lý chỉ nhận tên hai người và ca cần đổi. Lý do vẫn được giữ riêng.</small>
      )}
      {choice.kind === 'inbox' && (
        <small>
          Nếu để nguyên, tin vẫn chưa đọc và bạn sẽ không được nhắc lại trong cuộc trò chuyện này.
        </small>
      )}
      {choice.kind === 'cover_reply' && (
        <small>Chỉ khi quản lý duyệt thì lịch trực mới thay đổi.</small>
      )}
      {choice.kind === 'order' && choice.price != null && c.meal_cash != null && (
        <p>
          Một phần {money(choice.price)}. Bạn có {money(c.meal_cash)}. Chỉ trả tiền khi mua được.
        </p>
      )}
      {(choice.kind === 'order' || choice.kind === 'receive') && (
        <small>Nếu có phần, bạn ăn trong 15 phút rồi trở lại việc đang làm.</small>
      )}
      {continuation && (
        <ol>
          {c.remainder.map((step, i) => (
            <li key={i}>{stepText(step)}</li>
          ))}
        </ol>
      )}
      <div className="meal-buttons">
        {Object.entries(choice.commands).map(([key, command]) => (
          <button key={key} type="button" disabled={disabled} onClick={() => send(command)}>
            {labels[key]}
          </button>
        ))}
      </div>
      {!continuation && c.remainder.length > 0 && (
        <small>
          Còn {c.remainder.length} bước đang chờ. Bạn sẽ được chọn làm tiếp hoặc bỏ qua.
        </small>
      )}
    </section>
  )
}
