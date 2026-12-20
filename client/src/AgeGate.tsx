import { useState } from 'react'
import { api } from './api'

export function AgeGate({
  onVerified,
  onCancel,
}: {
  onVerified: () => void
  onCancel: () => void
}) {
  const [checked, setChecked] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function confirm() {
    if (!checked || busy) return
    setBusy(true)
    setError('')
    try {
      await api('sessions/verify-age', { confirmed_adult: true })
      onVerified()
    } catch {
      setError('Chưa xác nhận được độ tuổi. Vui lòng thử lại.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="play-invite" role="dialog" aria-modal="true" aria-label="Xác nhận 18+">
      <b>Nội dung người lớn (18+)</b>
      <p>
        Chế độ tường minh chỉ dành cho người từ đủ 18 tuổi trở lên. Mọi cư dân trong thế giới đều
        từ 18 tuổi, có quyền từ chối và dừng lại bất cứ lúc nào. Lượt chơi nhạy cảm chỉ đi qua máy
        chủ tự host riêng tư.
      </p>
      <label>
        <input
          type="checkbox"
          checked={checked}
          onChange={(e) => setChecked(e.target.checked)}
        />{' '}
        Tôi xác nhận tôi từ đủ 18 tuổi trở lên.
      </label>
      <div>
        <button type="button" disabled={!checked || busy} onClick={() => void confirm()}>
          Xác nhận và bật 18+
        </button>
        <button type="button" disabled={busy} onClick={onCancel}>
          Giữ chế độ lược cảnh
        </button>
      </div>
      {error && <small role="alert">{error}</small>}
    </div>
  )
}
