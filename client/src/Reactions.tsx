import type { components } from './schema'

type Reaction = components['schemas']['Reaction']
type Person = Reaction['actor']

const choices: Record<string, string> = {
  pick_up: 'Bắt máy',
  miss: 'Không bắt máy',
  check_audio: 'Báo nghe rõ',
  ask_when: 'Hỏi lúc nào Vy cần tiền',
  offer_today: 'Đề nghị cho mượn hai triệu hôm nay',
  handoff: 'Gửi cà mèn cho Huy',
  pause_handoff: 'Tạm hoãn gửi cà mèn',
  call_back: 'Gọi Vy lại',
  ask_again: 'Hỏi lại cách gửi cà mèn',
  confirm_shift: 'Xác nhận ca chiều mai',
  ask_shift_detail: 'Hỏi lại Vy muốn biết mốc nào',
  defer_shift_date: 'Để lại chuyện ngày nhận ca',
  resume_packing: 'Quay lại xếp hộp cơm',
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
  occupied: 'Mai đang bận việc.',
  available: 'Mai có thể nghe điện thoại.',
  audio_check: 'Vy vừa hỏi Mai có nghe rõ không.',
  space_lifted: 'Vy cho biết có thể liên lạc lại.',
  already_asked: 'Mai đã phản hồi về chuyện này.',
  reported_promise: 'Mai nghe lời kể của Vy và muốn hỏi rõ nhu cầu hiện tại.',
  available_today: 'Mai có thể giúp một phần hôm nay.',
  no_new_offer: 'Mai chưa đưa ra đề nghị mới.',
  not_addressed: 'Câu này dành cho người khác.',
  privacy: 'Đang có khách ở quầy, Huy muốn giữ kín chuyện riêng.',
  working: 'Huy đang xếp hộp cơm và có thể tự làm tiếp.',
  own_shift: 'Huy biết ca mình đã nhận.',
  swap_question: 'Huy biết ca trực. Anh hỏi lại xem Vy có muốn biết lúc nhận đổi ca không.',
  which_time: 'Vy có thể đang hỏi lúc nhận ca hoặc lúc vào làm.',
  swap_date_open: 'Chưa có căn cứ để xác định lúc nhận đổi ca.',
  busy_packing: 'Huy còn đang xếp hộp và vừa nói cần coi lại ngày nhận ca.',
  date_unverified: 'Huy chưa có thêm thông tin về ngày nhận ca.',
  swap_dropped: 'Vy nói không cần xem lại ngày nhận ca.',
  shift_only: 'Vy chỉ hỏi ca trực.',
  shift_already_stated: 'Huy vừa xác nhận ca trực và chưa có gì nói thêm.',
  help_already_declined: 'Huy vừa từ chối lời đề nghị này.',
  repeat_requested: 'Vy muốn nghe lại thông tin về ca trực.',
  handoff_accepted: 'Cô Sáu vừa nhắc đến việc nhờ Huy trả hộ.',
  handoff_unclear: 'Cô Sáu vẫn chưa biết nên gửi cà mèn cho ai.',
  handoff_permitted: 'Vy trả lời câu cô Sáu vừa hỏi về việc gửi Huy.',
  handoff_refused: 'Vy vừa đề nghị cô Sáu khoan gửi Huy.',
  handoff_withdrawn: 'Vy đề nghị khoan gửi sau khi cô Sáu đã nói sẽ gửi Huy.',
  handoff_on_hold: 'Cô Sáu vẫn giữ lời dặn khoan gửi Huy.',
  handoff_pending: 'Cô Sáu mới nghe tin về Mai, chưa nghe Vy nói có thể gửi Huy.',
  container_return: 'Huy đã nhận trả hộ. Cô Sáu vừa nghe Vy nói về Mai.',
  leaving_soon: 'Vy vừa chào đi. Cô Sáu còn chuyện muốn hỏi.',
  space_requested: 'Vy đã đề nghị đừng trả lời hoặc hỏi thêm.',
  deposit_open: 'Mai chưa thấy Vy xác nhận sẽ hoãn chuyển cọc.',
  payment_reported: 'Vy nói đã chuyển tiền.',
  no_reminder_needed: 'Chưa cần nhắc lại chuyện tiền cọc.',
  callback_offered: 'Vy đề nghị gọi lại sau.',
  callback_changed: 'Vy vừa đề nghị đổi thời điểm gọi lại.',
  greeting: 'Đáp lại lời chào hoặc cảm ơn.',
  no_clear_answer: 'Chưa có câu trả lời phù hợp.',
}

const outcomes: Record<string, string> = {
  disconnected: 'Cuộc gọi đã kết thúc trước khi kịp trả lời.',
  speaker_privacy: 'Chặn lời riêng vì có người khác trong tầm loa ngoài.',
  on_call: 'Đang nghe điện thoại nên chưa nhắn lại.',
  masked: 'Tiếng máy xay át lời cô Sáu. Vy không nghe thấy.',
  expired: 'Đã quá lúc thích hợp để đáp.',
  out_of_range: 'Người nghe đã rời quầy.',
  newer_cue: 'Đã có lời mới từ cùng người nói.',
  activity_changed: 'Huy đã chuyển sang việc khác.',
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

const questionStages = {
  open: 'Chưa trả lời',
  clarifying: 'Đang hỏi lại Vy',
  deferred: 'Chưa xác định',
  closed: 'Vy không hỏi thêm',
}

function EarlierCue({ item, clock }: { item?: Reaction; clock: (elapsed: number) => string }) {
  if (!item) return null
  return (
    <details className="earlier-cue">
      <summary>Lượt liên quan lúc {clock(item.cue.elapsed)}</summary>
      <p>“{item.cue.words}”</p>
      {item.words && <p>“{item.words}”</p>}
    </details>
  )
}

function wordingLabel(writer: Reaction['writer']) {
  if (writer?.source === 'approved_line') {
    switch (writer.rejection_reason) {
      case 'format':
        return 'Dùng câu dự phòng vì sai định dạng'
      case 'punctuation':
        return 'Dùng câu dự phòng vì sai dấu câu'
      case 'wording':
        return 'Dùng câu dự phòng vì lời viết khác mẫu đã duyệt'
      default:
        return 'Dùng câu có sẵn vì bản viết sai mẫu'
    }
  }
  if (writer?.selected === true) return 'Model chọn câu · Đã kiểm tra'
  return 'Đã kiểm tra lời thoại'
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
  const byId = new Map(items.map((item) => [item.id, item]))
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
            {r.cue.kind === 'ring'
              ? 'Cuộc gọi từ '
              : r.cue.kind === 'read'
                ? 'Đọc tin của '
                : 'Nghe '}
            {r.cue.actor && names[r.cue.actor]}
            {r.cue.words && <p>“{r.cue.words}”</p>}
          </div>
          <strong>{choices[r.choice]}</strong>
          <p>{reasons[r.reason]}</p>
          {r.question_stage && (
            <p className="question-stage">Ngày nhận ca · {questionStages[r.question_stage]}</p>
          )}
          {r.follows != null && <EarlierCue item={byId.get(r.follows)} clock={clock} />}
          {r.words && <p className="reaction-line">“{r.words}”</p>}
          {r.outcome && (outcomes[r.outcome] || r.status === 'failed') && (
            <p>{outcomes[r.outcome] ?? 'Không nhận được lời thoại hợp lệ.'}</p>
          )}
          {r.due != null && (
            <small>
              {r.status === 'scheduled' ? 'Dự kiến ' : ''}
              {clock(r.resolved_at ?? r.due)}
              {r.status === 'done' && r.words ? ' · ' + wordingLabel(r.writer) : ''}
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
