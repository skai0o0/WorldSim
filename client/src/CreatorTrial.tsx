import { useEffect, useState } from 'react'
import type { components } from './schema'
import { downloadJson } from './worldDraft'

type Schema = components['schemas']
export default function CreatorTrial({
  start,
  begin,
  view,
  receipt,
  pending,
}: {
  start?: number
  begin: () => void
  view?: Schema['WorldView']
  receipt?: Schema['Verification']
  pending: boolean
}) {
  const [role, setRole] = useState('')
  const [help, setHelp] = useState('')
  const [note, setNote] = useState('')
  const [exported, setExported] = useState<string>()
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
    if (start == null || saved) return
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = true
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [start, saved])
  function save() {
    if (start == null) return
    const data = {
      protocol: 'creator_v1',
      elapsed_seconds: Math.round((performance.now() - start) / 1000),
      ...response,
    }
    downloadJson('creator-review.json', data)
    setExported(snapshot)
  }
  if (start == null)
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
          Hãy làm trong một lần mở trang. Thời gian tính từ lúc bắt đầu đến lúc tải phiếu. Nếu gặp
          khó, bạn vẫn có thể nộp phiếu dở dang.
        </p>
        <p>
          Thế giới được lưu trên máy này. Phiếu tải về có thời gian, các mốc kỹ thuật và nhận xét
          của bạn. Không có tên hay lời thoại của cư dân. Phiếu không tự gửi đi.
        </p>
        <button className="life-primary" onClick={begin}>
          Bắt đầu buổi thử
        </button>
      </section>
    )
  return (
    <section className="life-trial">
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
          disabled={!role || !help || (help === 'engineering' && !note.trim())}
          onClick={save}
        >
          {checked ? 'Tải phiếu nhận xét' : 'Tải phiếu dở dang'}
        </button>
        {exported && (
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
