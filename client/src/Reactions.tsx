import type { components } from './schema'

type Reaction = components['schemas']['Reaction']
type Person = Reaction['actor']

const choices: Record<string, string> = {
  handoff: 'Gửi cà mèn cho Huy',
  call_back: 'Gọi Vy lại',
  ask_again: 'Hỏi lại cách gửi cà mèn',
  confirm_shift: 'Xác nhận ca chiều mai',
  decline_help: 'Từ chối lời đề nghị giúp',
  remind: 'Nhắc Vy khoan chuyển cọc',
  accept_callback: 'Hẹn gọi lại',
  nod: 'Gật đầu',
  withhold: 'Giữ im lặng',
  wait: 'Chờ thêm',
  continue: 'Tiếp tục việc đang làm',
  defer: 'Để sau trả lời',
  acknowledge: 'Báo đã nhận tin',
}

const reasons: Record<string, string> = {
  not_addressed: 'Câu này dành cho người khác.',
  privacy: 'Đang có khách ở quầy, Huy muốn giữ kín chuyện riêng.',
  working: 'Huy đang xếp hộp cơm và có thể tự làm tiếp.',
  own_shift: 'Huy biết ca mình đã nhận.',
  handoff_accepted: 'Cô Sáu vừa nhắc đến việc nhờ Huy trả hộ.',
  handoff_unclear: 'Cô Sáu vẫn chưa biết nên gửi cà mèn cho ai.',
  container_return: 'Huy đã nhận trả hộ. Cô Sáu vừa nghe Vy nói về Mai.',
  leaving_soon: 'Vy vừa chào đi. Cô Sáu còn chuyện muốn hỏi.',
  space_requested: 'Vy đã đề nghị đừng trả lời hoặc hỏi thêm.',
  deposit_open: 'Mai chưa thấy Vy xác nhận sẽ hoãn chuyển cọc.',
  payment_reported: 'Vy nói đã chuyển tiền.',
  no_reminder_needed: 'Chưa cần nhắc lại chuyện tiền cọc.',
  callback_offered: 'Vy đề nghị gọi lại sau.',
  greeting: 'Đáp lại lời chào hoặc cảm ơn.',
  no_clear_answer: 'Chưa có câu trả lời phù hợp.',
}

const outcomes: Record<string, string> = {
  masked:'Tiếng máy xay át lời cô Sáu. Vy không nghe thấy.',
  expired: 'Đã quá lúc thích hợp để đáp.',
  out_of_range: 'Người nghe đã rời quầy.',
  newer_cue: 'Đã có lời mới từ cùng người nói.',
  invalid_line: 'Câu chữ nằm ngoài ý đã duyệt.',
  budget_exhausted: 'Đã hết số lần gọi model cho lượt này.',
  local_unavailable: 'Model cục bộ chưa sẵn sàng.',
  timeout: 'Model phản hồi quá chậm.',
  yield: 'Chờ người đang nói dứt lời.',
}
const status = {
  done: 'Đã thực hiện',
  quiet: 'Không đáp',
  scheduled: 'Đang chờ',
  cancelled: 'Đã hủy',
  failed: 'Lỗi viết lời',
}

export default function Reactions({
  items,
  names,
  clock,
}: {
  items: Reaction[]
  names: Record<Person, string>
  clock: (elapsed: number) => string
}) {
  if (!items.length)
    return (
      <p className="muted">
        Thử gửi lượt mẫu để xem mỗi người cân nhắc điều gì sau khi nghe hoặc đọc được lời của Vy.
      </p>
    )
  return (
    <>
      <p className="reaction-note">
        Góc quản trò · Vy chỉ biết những gì xuất hiện trong cuộc trò chuyện.
      </p>
      {[...items].reverse().map((r) => (
        <section className={'reaction ' + r.status} key={r.id}>
          <div className="reaction-head">
            <b>{names[r.actor]}</b>
            <small>{clock(r.cue.elapsed)}</small>
            <span>{status[r.status]}</span>
          </div>
          <div className="reaction-cue">
            {r.cue.kind === 'read' ? 'Đọc tin của ' : 'Nghe '}
            {names[r.cue.actor]}
            <p>“{r.cue.words}”</p>
          </div>
          <strong>{choices[r.choice]}</strong>
          <p>{reasons[r.reason]}</p>
          {r.words && <p className="reaction-line">“{r.words}”</p>}
          {r.outcome && (outcomes[r.outcome] || r.status === 'failed') && (
            <p>{outcomes[r.outcome] ?? 'Không nhận được lời thoại hợp lệ.'}</p>
          )}
          {r.due != null && (
            <small>
              {r.status === 'scheduled' ? 'Dự kiến ' : ''}
              {clock(r.resolved_at ?? r.due)}
              {r.status === 'done' && r.words
                ? r.writer?.source === 'approved_line'
                  ? ' · Dùng câu có sẵn vì bản viết sai mẫu'
                  : ' · Đã kiểm tra lời thoại'
                : ''}
              {typeof r.writer?.duration_ms === 'number'
                ? ' · ' + r.writer.duration_ms + ' ms'
                : ''}
            </small>
          )}
          <details>
            <summary>Các lựa chọn và dữ liệu</summary>
            <ul>
              {r.options.map((option) => (
                <li key={option}>
                  {choices[option] ?? option}
                  {option === r.choice ? ' ✓' : ''}
                </li>
              ))}
            </ul>
            <pre>{JSON.stringify(r, null, 2)}</pre>
          </details>
        </section>
      ))}
    </>
  )
}
