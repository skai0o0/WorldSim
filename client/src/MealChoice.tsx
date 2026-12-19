import { useEffect, useState } from 'react'
import { ForkKnife, PauseCircle } from '@phosphor-icons/react'
import { api } from './api'
import { at, money, name, type View } from './lifeText'
import type { components } from './schema'

type Schema = components['schemas']
type Observation = Schema['MealObservation']
type Exchange = Schema['Encounter']

const labels: Record<string, string> = {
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

export function MealReceipts({ v, c, person }: { v: View; c: Exchange; person: string }) {
  const [items, setItems] = useState<Observation[]>()
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    setItems(undefined)
    setError(false)
    void api<Observation[]>('encounters/' + c.id + '/meals/' + person)
      .then((rows) => {
        if (active) setItems(rows)
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
    }
  }, [c.id, c.revision, person])
  return (
    <section className="meal-receipts">
      <b>Bữa trưa theo góc nhìn của {name(v, person)}</b>
      {error ? (
        <p role="alert">Chưa tải được những gì người này biết.</p>
      ) : !items ? (
        <p>Đang tải…</p>
      ) : items.length === 0 ? (
        <p>Chưa có ghi nhận.</p>
      ) : (
        items.map((row) => (
          <p key={row.number}>
            <time>{at(row.minute)}</time> · {describeMeal(v, person, row)}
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

export function MealChoice({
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
  const other = choice.other ? name(v, choice.other) : ''
  const role = name(v, c.actor)
  const prompt = {
    order: 'Bạn có mua cơm trưa không?',
    offer: other + ' chưa có phần. Bạn có muốn chia cơm không?',
    receive: 'Bạn có nhận phần cơm ' + other + ' mời không?',
    continuation: 'Bạn có muốn làm tiếp phần còn lại?',
  }[choice.kind]
  return (
    <section className="meal-choice" aria-label="Quyết định của bạn">
      <div className="meal-head">
        {continuation ? <PauseCircle size={19} /> : <ForkKnife size={19} />}
        {continuation ? 'Đang tạm dừng' : 'Bữa trưa'} · {role} · {c.clock.slice(11, 19)}
      </div>
      <h4>{prompt}</h4>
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
