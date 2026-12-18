import { useState } from 'react'
import type { EditorProps, Package } from './worldDraft'

export function Options({
  items,
  label,
}: {
  items: { id: string; name: string }[]
  label: string
}) {
  return (
    <>
      {items.map((p, i) => (
        <option key={p.id} value={p.id}>
          {p.name || label + ' ' + (i + 1)}
        </option>
      ))}
    </>
  )
}

function Person({
  draft,
  label,
  value,
  set,
}: {
  draft: Package
  label: string
  value: string
  set: (id: string) => void
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => set(e.target.value)}>
        <Options items={draft.people} label="Cư dân" />
      </select>
    </label>
  )
}

export function Addresses({ draft, change }: EditorProps) {
  const { people, bonds } = draft
  const [left, setLeft] = useState('')
  const [right, setRight] = useState('')
  const a = people.find((p) => p.id === left) ?? people[0]
  const b = people.find((p) => p.id === right && p !== a) ?? people.find((p) => p !== a)!
  const title = (id: string) => {
    const i = people.findIndex((p) => p.id === id)
    return people[i].name || 'Cư dân ' + (i + 1)
  }
  return (
    <details>
      <summary>Quan hệ và xưng hô · {bonds.length} chiều</summary>
      <p>
        Chọn hai người rồi đặt cách nói cho từng chiều. Một người có thể gọi người kia là chị dù
        người kia vẫn xưng tôi.
      </p>
      <div className="life-fields">
        <Person
          draft={draft}
          label="Người thứ nhất"
          value={a.id}
          set={(id) => {
            if (id === b.id) setRight(a.id)
            setLeft(id)
          }}
        />
        <label>
          Người thứ hai
          <select value={b.id} onChange={(e) => setRight(e.target.value)}>
            {people
              .filter((p) => p !== a)
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {title(p.id)}
                </option>
              ))}
          </select>
        </label>
        {[a, b].map((p) => {
          const target = p === a ? b : a
          const bond = bonds.find((r) => r.actor === p.id && r.target === target.id)
          const update = (patch: Partial<Package['bonds'][number]>) =>
            change({ ...draft, bonds: bonds.map((r) => (r === bond ? { ...r, ...patch } : r)) })
          return (
            <section key={p.id} className="life-direction">
              <h3>
                {title(p.id)} nói với {title(target.id)}
              </h3>
              {bond ? (
                <>
                  <label>
                    Mối quan hệ
                    <select
                      value={bond.kind}
                      onChange={(e) => update({ kind: e.target.value as typeof bond.kind })}
                    >
                      <option value="colleague">Đồng nghiệp</option>
                      <option value="friend">Bạn bè</option>
                      <option value="neighbor">Hàng xóm</option>
                      <option value="family">Người nhà</option>
                    </select>
                  </label>
                  <label>
                    Xưng
                    <input
                      value={bond.own}
                      maxLength={80}
                      onChange={(e) => update({ own: e.target.value })}
                    />
                  </label>
                  <label>
                    Gọi
                    <input
                      value={bond.other}
                      maxLength={80}
                      onChange={(e) => update({ other: e.target.value })}
                    />
                  </label>
                  <button
                    onClick={() => change({ ...draft, bonds: bonds.filter((r) => r !== bond) })}
                  >
                    Bỏ chiều này
                  </button>
                </>
              ) : (
                <button
                  disabled={bonds.length >= 256}
                  onClick={() =>
                    change({
                      ...draft,
                      bonds: [
                        ...bonds,
                        { actor: p.id, target: target.id, kind: 'colleague', own: '', other: '' },
                      ],
                    })
                  }
                >
                  Đặt xưng hô
                </button>
              )}
            </section>
          )
        })}
      </div>
      {bonds.length > 0 && (
        <label>
          Xem nhanh quan hệ đã đặt
          <select
            value=""
            onChange={(e) => {
              const selected = bonds[Number(e.target.value)]
              setLeft(selected.actor)
              setRight(selected.target)
            }}
          >
            <option value="" disabled>
              Chọn một chiều
            </option>
            {bonds.map((r, i) => (
              <option value={i} key={i}>
                {title(r.actor)} → {title(r.target)} · {r.own} / {r.other}
              </option>
            ))}
          </select>
        </label>
      )}
    </details>
  )
}

export function Rules({ draft, change }: EditorProps) {
  const { people, places, exchange: x, report: r, prior_message: m, boards } = draft
  const manager = people.find((p) => p.manager) ?? people[2]
  const team = people
    .filter((p) => p !== manager)
    .sort((a, b) => Number(b.work === manager?.work) - Number(a.work === manager?.work))
  const pair = draft.bonds[0]
  const [workplace, setWorkplace] = useState('')
  const site = places.find((p) => p.id === workplace)?.id ?? places[1].id
  const existing = boards.filter((b) => b.site === site)
  const priority = Array.from({ length: 101 }, (_, i) => i).find(
    (i) => !existing.some((b) => b.priority === i),
  )!
  return (
    <>
      <details>
        <summary>Đổi ca và quyền xem bảng</summary>
        {x ? (
          <div className="life-fields">
            {(['worker', 'cover', 'manager'] as const).map((key, i) => (
              <Person
                key={key}
                draft={draft}
                label={['Người nhờ đổi', 'Người được nhờ', 'Người duyệt ca'][i]}
                value={x[key]}
                set={(id) => change({ ...draft, exchange: { ...x, [key]: id } })}
              />
            ))}
            <label>
              Lý do riêng
              <input
                value={x.reason}
                onChange={(e) => change({ ...draft, exchange: { ...x, reason: e.target.value } })}
              />
            </label>
            <button onClick={() => change({ ...draft, exchange: null })}>Bỏ đề nghị đổi ca</button>
          </div>
        ) : (
          <button
            disabled={people.length < 3}
            onClick={() =>
              change({
                ...draft,
                exchange: {
                  worker: team[0].id,
                  cover: team[1].id,
                  manager: manager.id,
                  day: 2,
                  reason: '',
                },
              })
            }
          >
            Thêm đề nghị đổi ca
          </button>
        )}
        <p>
          Ba người cần làm cùng nơi, có một quản lý duyệt ca. Đặt xưng hô hai chiều cho hai người
          đổi ca. Họ vẫn có thể từ chối.
        </p>
        <div className="life-fields">
          <label>
            Nơi đặt bảng
            <select value={site} onChange={(e) => setWorkplace(e.target.value)}>
              <Options items={places} label="Địa điểm" />
            </select>
          </label>
          <button
            disabled={boards.length >= 48}
            onClick={() =>
              change({ ...draft, boards: [...boards, { site, priority, audience: 'staff' }] })
            }
          >
            Thêm luật bảng ca
          </button>
        </div>
        <p>
          Mỗi nơi dùng luật có mức ưu tiên cao nhất. Khi chưa có luật, bảng sẽ để trống. Đặt quyền
          xem ở đầu biểu mẫu.
        </p>
        {boards.map((rule, i) => (
          <div key={i} className="life-fields">
            <label>
              Ưu tiên · {places.find((p) => p.id === rule.site)?.name || 'Địa điểm chưa đặt tên'} ·
              luật {i + 1}
              <input
                type="number"
                min={0}
                max={100}
                value={rule.priority}
                onChange={(e) =>
                  change({
                    ...draft,
                    boards: boards.map((b) =>
                      b === rule ? { ...b, priority: +e.target.value } : b,
                    ),
                  })
                }
              />
            </label>
            <button onClick={() => change({ ...draft, boards: boards.filter((b) => b !== rule) })}>
              Bỏ luật {i + 1}
            </button>
          </div>
        ))}
      </details>
      <details>
        <summary>Lời kể về khoản vay</summary>
        <p>
          Lời kể và tin nhắn cũ là hai nguồn riêng. Chỉ thay đổi số tiền trong lời kể sẽ không sửa
          tin cũ. Không có giao dịch nào tự phát sinh.
        </p>
        {r ? (
          <div className="life-fields">
            <Person
              draft={draft}
              label="Người nhắc lời hứa"
              value={r.speaker}
              set={(id) => change({ ...draft, report: { ...r, speaker: id } })}
            />
            <Person
              draft={draft}
              label="Người nghe"
              value={r.listener}
              set={(id) => change({ ...draft, report: { ...r, listener: id } })}
            />
            <label>
              Số tiền được nhắc (đ)
              <input
                type="number"
                min={1}
                max={100000000}
                value={r.amount}
                onChange={(e) => change({ ...draft, report: { ...r, amount: +e.target.value } })}
              />
            </label>
            <button onClick={() => change({ ...draft, report: null })}>Bỏ lời kể</button>
          </div>
        ) : (
          <button
            onClick={() =>
              change({
                ...draft,
                report: {
                  speaker: pair?.actor ?? people[0].id,
                  listener: pair?.target ?? people[1].id,
                  amount: 5000000,
                },
              })
            }
          >
            Thêm lời kể
          </button>
        )}
        {m && (
          <div className="life-fields">
            <Person
              draft={draft}
              label="Người gửi tin cũ"
              value={m.author}
              set={(id) => change({ ...draft, prior_message: { ...m, author: id } })}
            />
            <Person
              draft={draft}
              label="Người nhận tin cũ"
              value={m.recipient}
              set={(id) => change({ ...draft, prior_message: { ...m, recipient: id } })}
            />
            <label>
              Số tiền trong tin cũ (đ)
              <input
                type="number"
                min={1}
                max={100000000}
                value={m.amount}
                onChange={(e) =>
                  change({ ...draft, prior_message: { ...m, amount: +e.target.value } })
                }
              />
            </label>
            <label>
              Giờ gửi hôm trước
              <input
                type="time"
                value={new Date(m.minute * 60000).toISOString().slice(11, 16)}
                onChange={(e) => {
                  if (e.target.value)
                    change({
                      ...draft,
                      prior_message: { ...m, minute: e.target.valueAsNumber / 60000 },
                    })
                }}
              />
            </label>
          </div>
        )}
        <small>Chọn nội dung tin cũ ở đầu biểu mẫu khi có lời kể.</small>
      </details>
    </>
  )
}
