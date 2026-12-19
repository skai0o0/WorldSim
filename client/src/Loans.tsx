import { useState } from 'react'
import { at, money } from './lifeText'
import type { components } from './schema'
import './loans.css'

type View = components['schemas']['PlayView']
type Loan = components['schemas']['Loan']
type Props = {
  v: View
  locked: boolean
  send: (text: string) => Promise<void>
  draft: (person: string, words: string, message?: boolean) => void
}

const name = (v: View, id: string) => v.residents.find((p) => p.id === id)!.name
const when = (time: number) => at(time % 1440) + ' · ngày ' + (1 + Math.floor(time / 1440))
const states = {
  offered: 'Chưa giao tiền',
  active: 'Đang vay',
  repaid: 'Đã trả hết',
  declined: 'Đã từ chối',
  expired: 'Đề nghị đã hết hạn',
}
const titles: Record<string, string> = {
  claim: 'Lời kể về hôm qua',
  cash_seen: 'Chỉ thấy đưa tiền, không rõ số tiền',
  cash_unknown: 'Chưa có quan sát để chia sẻ',
  public: 'Có người khác nghe',
  request: 'Hỏi mượn tiền',
  offer: 'Ngỏ ý cho vay',
  collect: 'Đề nghị trả nợ',
  balance: 'Đối chiếu khoản vay',
  unknown_balance: 'Chưa có khoản vay để đối chiếu',
  unclear: 'Chưa rõ đề nghị',
  funded: 'Đã giao tiền vay',
  repaid: 'Đã trả tiền',
  cancel: 'Đã khép lại đề nghị',
}
const evidence: Record<string, string> = {
  unverified: 'Chưa có bằng chứng khớp với lời kể.',
  promise: 'Tin nhắn xác nhận lời hứa. Chưa có bằng chứng đã giao tiền.',
  consider: 'Tin nhắn chỉ thể hiện ý định cân nhắc.',
}

export function LoanTrace({ v, step }: { v: View; step: View['trace'][number] }) {
  const row = step.loan as
    | {
        kind: string
        transfer: number
        amount?: number
        evidence?: string
        agreement?: string
        agreed_amount?: number
        before?: number
        outstanding?: number
        from?: string
        to?: string
        observers?: string[]
        at?: number
      }
    | undefined
  if (!row) return null
  return (
    <div className="play-episode loan-trace">
      <b>
        {titles[row.kind]}
        {row.amount != null && ' · ' + money(row.amount)}
      </b>
      {row.evidence && <p>{evidence[row.evidence]}</p>}
      {row.kind === 'public' && <p>Giữ kín nội dung riêng của hai người.</p>}
      {row.agreement && <p>Đề nghị {money(row.agreed_amount!)} · Chờ giao nhận trực tiếp.</p>}
      {row.from && row.to && (
        <p>
          {name(v, row.from)} → {name(v, row.to)}
        </p>
      )}
      <p>Tiền đã chuyển · {money(row.transfer)}</p>
      {row.outstanding != null && (
        <p>
          Còn nợ · {money(row.before!)} → {money(row.outstanding)}
        </p>
      )}
      {!!row.observers?.length && (
        <p>Chỉ thấy đưa tiền · {row.observers.map((id) => name(v, id)).join(', ')}</p>
      )}
    </div>
  )
}

const safe = (text: string) => !/[*"“”]/.test(text)

export function LoanDraft({
  v,
  contact,
  message,
  locked,
  draft,
}: Omit<Props, 'send'> & { contact: components['schemas']['Connection']; message: boolean }) {
  const [input, setInput] = useState('')
  const id = contact.target
  const remote =
    message && v.package.bonds.find((b) => b.actor === v.actor && b.target === id)?.forms?.message
  const own = remote ? remote.own : contact.self_term
  const peer = remote ? remote.other : contact.address_term
  if (
    !safe(own) ||
    !safe(peer) ||
    v.loans.some(
      (loan) =>
        (loan.status === 'active' || loan.status === 'offered') &&
        (loan.lender === id || loan.borrower === id),
    )
  )
    return null
  const amount = Number(input)
  const disabled = locked || !Number.isSafeInteger(amount) || amount < 1 || amount > 100000000
  const cash = amount.toLocaleString('vi-VN') + ' đồng'
  return (
    <div className="loan-draft">
      <input
        type="number"
        min={1}
        max={100000000}
        placeholder="Số tiền (đ)"
        aria-label="Số tiền muốn vay hoặc cho mượn"
        value={input}
        onChange={(e) => setInput(e.target.value)}
      />
      <button
        disabled={disabled}
        onClick={() =>
          draft(id, 'Giờ ' + peer + ' cho ' + own + ' mượn ' + cash + ' được không?', message)
        }
      >
        Soạn lời hỏi mượn
      </button>
      <button
        disabled={disabled}
        onClick={() =>
          draft(id, 'Giờ ' + own + ' cho ' + peer + ' mượn ' + cash + ' nha?', message)
        }
      >
        Soạn lời cho mượn
      </button>
      <small>
        {message ? 'Nhắn tin' : 'Nói nhỏ'} với {name(v, id)}
      </small>
    </div>
  )
}

function Account({ v, loan, send, draft, locked }: Props & { loan: Loan }) {
  const [input, setInput] = useState('')
  const owes = loan.borrower === v.actor
  const other = owes ? loan.lender : loan.borrower
  const person = name(v, other)
  const me = v.residents.find((p) => p.id === v.actor)!
  const contact = v.residents.find((p) => p.id === other)!
  const together = !!me.place && contact.place === me.place && contact.zone === me.zone
  const safeName = safe(person)
  const canAct = together && safeName && !locked
  const tie = me.connections.find((c) => c.target === other)
  const own = tie?.self_term ?? 'tôi'
  const peer = tie?.address_term ?? person
  const canAsk = !locked && safe(own) && safe(peer)
  const amount = Number(input)
  const valid = Number.isSafeInteger(amount) && amount > 0 && amount <= loan.outstanding
  const until = loan.expires_at ?? loan.tender_until
  const tender = loan.tender ?? 0
  const open = loan.status === 'offered' || loan.status === 'active'
  const ask = (words: string) => draft(other, words[0].toUpperCase() + words.slice(1))
  return (
    <details className="play-loan" open={open}>
      <summary>
        <span>
          {owes ? 'Mượn của ' : 'Cho mượn · '}
          {person}
        </span>
        <strong>
          {loan.status === 'active' ? 'Còn ' + money(loan.outstanding) : states[loan.status]}
        </strong>
      </summary>
      <div className="loan-facts">
        <span>
          {loan.status === 'offered' ? 'Đề nghị' : 'Số tiền'} · {money(loan.principal)}
        </span>
        {loan.status === 'active' && (
          <span>Đã trả · {money(loan.principal - loan.outstanding)}</span>
        )}
        {until != null && <span>Giao nhận trước {when(until)}</span>}
      </div>
      {open && !together && <small>Cần gặp {person} để giao tiền mặt.</small>}
      {open && !safeName && <small>Không thể ghép tên này vào thao tác.</small>}
      {loan.status === 'offered' && (
        <div className="loan-actions">
          <button
            disabled={!canAct}
            onClick={() =>
              void send(
                owes
                  ? '*Tôi nhận khoản vay ' + loan.principal + ' đồng từ ' + person + '.*'
                  : '*Tôi đưa ' + person + ' ' + loan.principal + ' đồng tiền vay.*',
              )
            }
          >
            {owes ? 'Nhận tiền vay' : 'Giao tiền vay'}
          </button>
          <button
            disabled={!canAct}
            onClick={() => void send('*Tôi từ chối khoản vay từ ' + person + '.*')}
          >
            Từ chối khoản vay
          </button>
        </div>
      )}
      {loan.status === 'active' && (
        <div className="loan-actions">
          {owes ? (
            <>
              <input
                type="number"
                aria-label={'Số tiền trả ' + person}
                min={1}
                max={loan.outstanding}
                placeholder="Số tiền (đ)"
                value={input}
                onChange={(e) => setInput(e.target.value)}
              />
              <button
                disabled={!canAct || !valid}
                onClick={() => void send('*Tôi trả ' + person + ' ' + amount + ' đồng.*')}
              >
                Trả một phần
              </button>
              <button
                disabled={!canAct}
                onClick={() => void send('*Tôi trả hết nợ cho ' + person + '.*')}
              >
                Trả hết
              </button>
            </>
          ) : tender ? (
            <button
              disabled={!canAct}
              onClick={() =>
                void send('*Tôi nhận ' + tender + ' đồng tiền trả nợ từ ' + person + '.*')
              }
            >
              Nhận lại {money(tender)}
            </button>
          ) : (
            <button
              disabled={!canAsk}
              onClick={() =>
                ask(
                  peer +
                    ' trả ' +
                    own +
                    ' ' +
                    loan.outstanding.toLocaleString('vi-VN') +
                    ' đồng được không?',
                )
              }
            >
              Soạn lời nhắc trả
            </button>
          )}
          <button
            disabled={!canAsk}
            onClick={() =>
              ask((owes ? own + ' còn nợ ' + peer : peer + ' còn nợ ' + own) + ' bao nhiêu?')
            }
          >
            Hỏi số còn nợ
          </button>
        </div>
      )}
    </details>
  )
}

export function LoanBook(props: Props) {
  return (
    <>
      {props.v.loans.map((loan) => (
        <Account
          key={[loan.lender, loan.borrower, loan.status, loan.updated_at, loan.outstanding].join(
            '-',
          )}
          loan={loan}
          {...props}
        />
      ))}
    </>
  )
}
