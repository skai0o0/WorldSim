import { useEffect, useState } from 'react'
import { api } from './api'
import type { TrialProgress, TrialTab } from './creatorSession'
import type { components } from './schema'
import { downloadJson } from './worldDraft'

type Schema = components['schemas']
export default function CreatorTrial({
  session,
  hasPrevious,
  storageIssue,
  busy,
  refresh,
  begin,
  view,
  receipt,
  pending,
}: {
  session?: TrialTab
  hasPrevious: boolean
  storageIssue: boolean
  busy: boolean
  refresh: (id: string) => void
  begin: (resume: boolean) => void
  view?: Schema['WorldView']
  receipt?: Schema['Verification']
  pending: boolean
}) {
  const [role, setRole] = useState('')
  const [help, setHelp] = useState('')
  const [note, setNote] = useState('')
  const [exported, setExported] = useState<string>()
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const checked =
    !pending &&
    view &&
    view.revision > 0 &&
    receipt?.start === 0 &&
    receipt.end === view.revision &&
    receipt.checkpoints.length === view.revision + 1
  const response = {
    role,
    assistance: help,
    note: note.trim(),
    world: view
      ? {
          version: view.version,
          engine: view.engine,
          people: view.package.people.length,
          places: view.package.places.length,
          bonds: view.package.bonds.length,
          days: view.revision,
          checkpoints: checked ? receipt.checkpoints.length : 0,
          final_hash: checked ? receipt.checkpoints.at(-1) : null,
        }
      : null,
  }
  const snapshot = JSON.stringify([view?.id, response])
  const saved = exported === snapshot
  useEffect(() => {
    if (!session || saved) return
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = true
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [session?.id, saved])
  async function save() {
    if (!session || busy || saving) return
    setSaving(true)
    setError('')
    try {
      const latest = await api<TrialProgress>('worlds/trials/' + session.id)
      if (
        latest.world_id !== (view?.id ?? null) ||
        latest.revision !== (view?.revision ?? null) ||
        latest.version !== (view?.version ?? null) ||
        (checked && latest.state_hash !== receipt.checkpoints.at(-1))
      ) {
        setExported(undefined)
        setError(
          'Thế giới đã thay đổi. Hãy kiểm tra mốc mới nhất và phát lại từ đầu trước khi tải phiếu.',
        )
        if (latest.world_id) refresh(latest.world_id)
        return
      }
      downloadJson('creator-review.json', {
        protocol: 'creator_v1',
        elapsed_seconds: Math.round(latest.elapsed_ms / 1000),
        recoveries: session.recoveries,
        ...response,
      })
      setExported(snapshot)
    } catch {
      setError(
        'Chưa xác nhận được buổi thử. Hãy kiểm tra kết nối và phiên trình duyệt rồi thử lại.',
      )
    } finally {
      setSaving(false)
    }
  }
  if (!session)
    return (
      <section className="life-editor">
        <h1>Thử tạo một thế giới</h1>
        <p>
          Hãy nghĩ ra một nơi có người ở và làm việc, chẳng hạn một xưởng may. Chỉ dùng tên và tình
          huống hư cấu.
        </p>
        <ol>
          <li>
            Đặt tên cho hai địa điểm và ít nhất hai người lớn. Chọn công việc và lịch làm cho từng
            người.
          </li>
          <li>Đặt cách họ xưng hô với nhau. Tạo thế giới rồi chạy thử ít nhất một ngày.</li>
          <li>
            Xem nhật ký và chọn <b>Phát lại</b> từ đầu. Quay lên đầu trang để tải phiếu nhận xét.
          </li>
        </ol>
        <p>
          Hãy làm trong một buổi. Nếu lỡ tải lại trang, bạn có thể tiếp tục trong thẻ này. Thời gian
          vẫn tính từ lúc bắt đầu. Bạn có thể tải phiếu dở dang bất cứ lúc nào.
        </p>
        <p>
          Thẻ này tạm giữ bản nháp bối cảnh. Thế giới sau khi tạo được lưu trên máy này. Nhận xét
          chưa tải sẽ mất nếu tải lại trang. Phiếu có thời gian, số lần tiếp tục, các mốc kỹ thuật
          và nhận xét của bạn. Phiếu không tự gửi đi.
        </p>
        <div className="life-row">
          {hasPrevious && (
            <button className="life-primary" disabled={busy} onClick={() => begin(true)}>
              Tiếp tục buổi thử
            </button>
          )}
          <button
            className={hasPrevious ? undefined : 'life-primary'}
            disabled={busy}
            onClick={() => begin(false)}
          >
            {hasPrevious ? 'Bắt đầu buổi mới' : 'Bắt đầu buổi thử'}
          </button>
        </div>
      </section>
    )
  return (
    <section className="life-trial">
      {storageIssue && (
        <p role="alert">Không thể giữ bản nháp trong thẻ này. Đừng tải lại trang khi đang làm.</p>
      )}
      {session.recoveries > 0 && (
        <p>
          Đã tiếp tục buổi thử. Thời gian vẫn tính từ lúc bắt đầu. Hãy điền lại phần nhận xét trước
          khi tải phiếu.
        </p>
      )}
      <b>
        {pending
          ? 'Đang chờ xác nhận lần chạy. Phiếu dở dang chỉ ghi nhận mốc đã xác nhận.'
          : !view
            ? 'Đặt tên hai nơi, thêm cư dân và cách xưng hô.'
            : !view.revision
              ? 'Chạy ít nhất một ngày.'
              : !checked
                ? 'Xem nhật ký rồi chọn Phát lại từ đầu ở cuối trang.'
                : 'Đã kiểm tra phát lại. Bạn có thể tải phiếu.'}
      </b>
      <details>
        <summary>Ghi nhận xét và tải phiếu</summary>
        <div className="life-fields">
          <label>
            Bạn tham gia dự án này thế nào?
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="">Chọn vai trò</option>
              <option value="independent">Tôi chỉ tham gia dùng thử</option>
              <option value="team">Tôi tham gia phát triển</option>
            </select>
          </label>
          <label>
            Bạn có nhờ hỗ trợ kỹ thuật không?
            <select value={help} onChange={(e) => setHelp(e.target.value)}>
              <option value="">Chọn câu trả lời</option>
              <option value="none">Tôi tự làm theo hướng dẫn</option>
              <option value="engineering">Tôi cần người hỗ trợ</option>
            </select>
          </label>
        </div>
        <label>
          Chỗ nào khiến bạn khựng lại? Đừng ghi tên hay thông tin cá nhân.
          <textarea
            rows={3}
            value={note}
            maxLength={1000}
            onChange={(e) => setNote(e.target.value)}
          />
        </label>
        <button
          disabled={busy || saving || !role || !help || (help === 'engineering' && !note.trim())}
          onClick={save}
        >
          {saving ? 'Đang kiểm tra…' : checked ? 'Tải phiếu nhận xét' : 'Tải phiếu dở dang'}
        </button>
        {error && <p role="alert">{error}</p>}
        {exported && !error && (
          <p role="status">
            {!saved
              ? 'Phiếu đã thay đổi. Hãy tải lại nếu muốn giữ bản mới.'
              : checked
                ? 'Kiểm tra tệp creator-review.json trong thư mục tải xuống trước khi đóng trang.'
                : 'Bạn vừa tải phiếu dở dang. Nếu làm tiếp, hãy tải lại khi hoàn tất.'}
          </p>
        )}
      </details>
    </section>
  )
}
