import { useEffect, useRef, useState } from 'react'
import { Cpu, SlidersHorizontal, X } from '@phosphor-icons/react'
import type { Profile } from './api'

const preferenceKey = 'worldsim.inference.v1'
const names: Record<string, string> = {
  off: 'Tắt',
  on: 'Bật',
  default: 'Theo model',
  minimal: 'Tối thiểu',
  low: 'Thấp',
  medium: 'Vừa',
  high: 'Cao',
  xhigh: 'Rất cao',
  max: 'Tối đa',
  budget: 'Theo số token',
}
export function reasoningName(mode: string) {
  return names[mode] ?? mode
}

export function modelName(model: string) {
  if (model === 'google/gemma-4-26B-A4B-it') return 'Gemma 4 · 26B'
  if (model === 'hauhaucs/gemma-4-26b-a4b-uncensored') return 'Gemma 4 · HauhauCS'
  return model.split('/').at(-1) || model
}

export function restoreProfile(list: Profile[]) {
  const first = list[0]
  try {
    const saved = JSON.parse(localStorage.getItem(preferenceKey) ?? 'null')
    const item = list.find(
      (p) =>
        p.id === saved?.id && p.model === saved.model && p.location === 'loopback' && p.configured,
    )
    if (!item || !item.modes?.includes(saved.reasoning) || !valid(saved)) return first
    return {
      ...item,
      reasoning: saved.reasoning,
      max_tokens: saved.max_tokens,
      budget: saved.budget,
    }
  } catch {
    return first
  }
}
function valid(item: Profile) {
  return (
    Number.isInteger(item.max_tokens) &&
    item.max_tokens >= 64 &&
    item.max_tokens <= 4096 &&
    (item.reasoning !== 'budget'
      ? item.budget == null
      : item.budget != null &&
        Number.isInteger(item.budget) &&
        item.budget > 0 &&
        item.budget <= item.max_tokens - 64)
  )
}

export default function ModelSettings({
  profile,
  profiles,
  disabled,
  apply,
}: {
  profile: Profile
  profiles: Profile[]
  disabled: boolean
  apply: (chosen: Profile) => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [draft, setDraft] = useState(profile)
  useEffect(() => {
    if (disabled) dialog.current?.close()
  }, [disabled])
  const options = draft.modes ?? [draft.reasoning]
  function update() {
    if (!valid(draft) || !draft.configured) return
    const { id, model, reasoning, max_tokens, budget } = draft
    if (draft.location === 'loopback')
      localStorage.setItem(
        preferenceKey,
        JSON.stringify({ id, model, reasoning, max_tokens, budget }),
      )
    else localStorage.removeItem(preferenceKey)
    apply(draft)
    dialog.current?.close()
  }
  return (
    <>
      <button
        type="button"
        className="model"
        disabled={disabled}
        aria-label="Cấu hình model"
        aria-haspopup="dialog"
        onClick={() => {
          setDraft(profile)
          dialog.current?.showModal()
        }}
      >
        <span className="cpu">
          <Cpu size={23} />
        </span>
        <span className="model-info">
          <b>{modelName(profile.model)}</b>
          <span className="meta">
            <i className={profile.configured ? 'on' : ''} />
            {!profile.configured
              ? 'Thiếu khóa API'
              : profile.location === 'loopback'
                ? 'Máy chủ cục bộ'
                : profile.endpoint}
          </span>
        </span>
        <SlidersHorizontal size={19} />
      </button>
      <dialog className="settings" ref={dialog} aria-labelledby="settings-title">
        <div className="settings-heading">
          <h2 id="settings-title">Cấu hình model</h2>
          <button
            aria-label="Đóng cấu hình"
            className="icon"
            onClick={() => dialog.current?.close()}
          >
            <X />
          </button>
        </div>
        <label>
          Model
          <select
            value={draft.id}
            onChange={(e) => setDraft(profiles.find((p) => p.id === e.target.value)!)}
          >
            {profiles.map((p) => (
              <option key={p.id} value={p.id} disabled={!p.configured}>
                {modelName(p.model)} · {p.endpoint === 'owner_inference' ? 'Self-host' : p.id}
              </option>
            ))}
          </select>
        </label>
        <p className="model-id">{draft.model}</p>
        <div className="setting-fields">
          <label>
            Suy luận
            <select
              value={draft.reasoning}
              disabled={options.length === 1}
              onChange={(e) => {
                const mode = e.target.value
                setDraft({ ...draft, reasoning: mode, budget: mode === 'budget' ? 256 : null })
              }}
            >
              {options.map((m) => (
                <option key={m} value={m}>
                  {reasoningName(m)}
                </option>
              ))}
            </select>
          </label>
          <label>
            Giới hạn token
            <input
              type="number"
              min="64"
              max="4096"
              value={draft.max_tokens || ''}
              onChange={(e) => setDraft({ ...draft, max_tokens: Number(e.target.value) })}
            />
          </label>
        </div>
        {draft.reasoning === 'budget' && (
          <label>
            Token suy luận
            <input
              type="number"
              min="1"
              max={draft.max_tokens - 64}
              value={draft.budget || ''}
              onChange={(e) => setDraft({ ...draft, budget: Number(e.target.value) })}
            />
          </label>
        )}
        {!valid(draft) ? (
          <p role="alert">Chọn từ 64 đến 4.096 token và dành ít nhất 64 token cho lời đáp.</p>
        ) : (
          <p className="muted">
            {draft.location === 'remote'
              ? 'Lượt sau sẽ gửi ngữ cảnh cuộc trò chuyện đến máy chủ từ xa.'
              : 'Áp dụng từ tin nhắn tiếp theo. Giới hạn bao gồm cả phần suy luận.'}
          </p>
        )}
        <div className="settings-actions">
          <button onClick={() => setDraft(profiles[0])}>Về mặc định</button>
          <button className="new" disabled={!valid(draft) || !draft.configured} onClick={update}>
            Áp dụng
          </button>
        </div>
      </dialog>
    </>
  )
}
