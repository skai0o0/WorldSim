import type { components } from './schema'
type Schema = components['schemas']
export type View = Schema['WorldView']
export const money = (amount: number) => amount.toLocaleString('vi-VN') + ' đ'
export const at = (minute: number) =>
  [Math.floor(minute / 60), minute % 60].map((x) => String(x).padStart(2, '0')).join(':')
export const name = (v: View, id: unknown) =>
  v.package.people.find((p) => p.id === id)?.name ?? 'Chưa rõ'
export const place = (v: View, id: unknown) =>
  v.package.places.find((p) => p.id === id)?.name ?? 'Đang đi đường'
export const activity: Record<string, string> = {
  visit: 'Đang ngồi trò chuyện',
  sleep: 'Đang ngủ',
  work: 'Đang làm việc',
  study: 'Đang học',
  craft: 'Làm việc riêng',
  walk: 'Đi bộ',
  water_break: 'Nghỉ uống nước',
  waiting: 'Chờ mở cửa',
  savings: 'Ghi sổ chi tiêu',
  rest: 'Nghỉ ngơi',
  meal: 'Ăn trưa',
  appointment: 'Có hẹn riêng',
}
export const status: Record<string, string> = {
  none: 'Chưa có đề nghị',
  offered: 'Đã nhận lời',
  declined: 'Đã từ chối',
  confirmed: 'Đã duyệt',
  unconfirmed: 'Chưa được duyệt',
  working: 'Đang làm thay',
  kept: 'Đã làm xong ca thay',
  missed: 'Lỡ ca đã nhận',
}
export const basis: Record<string, string> = {
  free: 'Có thời gian',
  duty: 'Đến ngày đi làm',
  commute: 'Theo lịch làm',
  witness: 'Đã gặp cửa khóa',
  retelling: 'Nghe kể lại',
  attendance: 'Có mặt tại chỗ',
  hungry: 'Cần ăn trưa',
  sold_out: 'Đã hết phần',
  no_funds: 'Không đủ tiền',
  distance: 'Muốn giữ khoảng cách',
  spare_food: 'Có thể chia phần',
  reciprocity: 'Nhớ lần được chia cơm',
  fatigue: 'Cần nghỉ',
  reserve: 'Để dành tiền ăn',
  goal: 'Việc riêng',
  conflict: 'Vướng lịch hoặc cần nghỉ',
  eligible: 'Đủ điều kiện đổi ca',
  unavailable: 'Thiếu xác nhận',
  staff: 'Nhân viên tại chỗ',
  managers: 'Quản lý tại chỗ',
  confirmed: 'Đã nhận ca',
  loan_report: 'Nhắc lại lời hứa cho mượn tiền',
  cover_request: 'Nhờ đổi ca riêng',
  accept_cover: 'Nhận lời đổi ca',
  decline_cover: 'Từ chối đổi ca',
  accept: 'Nhận',
  decline: 'Từ chối',
  share: 'Chia phần',
  withhold: 'Giữ phần ăn',
  buy: 'Mua',
  wait: 'Đợi',
  savings: 'Để dành tiền',
  study: 'Học',
  craft: 'Làm việc riêng',
  rest: 'Nghỉ',
}
export function describe(v: View, e: Schema['Entry']) {
  const who = name(v, e.actor),
    to = name(v, e.target)
  const phrase: Record<string, string> = {
    wake: 'thức dậy',
    gate_locked: 'thử vào nhưng cửa còn khóa',
    gate_open: 'thấy cửa đã mở',
    gate_report: 'kể cho ' + to + ' nghe chuyện sáng nay mở cửa trễ',
    depart: 'đi bộ đến ' + place(v, e.changes[e.actor ?? '']?.destination),
    clock_in: 'vào ca ở ' + place(v, e.changes[e.actor ?? '']?.place),
    return_home: 'về nhà',
    wages: 'nhận ' + money(Number(e.actor && e.seen[e.actor]?.amount)) + ' tiền công',
    kept: 'làm xong ca thay ' + to,
    no_meal: e.basis === 'no_funds' ? 'chưa đủ tiền ăn' : 'đến lúc cơm đã hết',
    buy: 'mua một phần ăn',
    offer: 'ngỏ ý chia cơm cho ' + to,
    shared: 'nhận nửa phần cơm của ' + to,
    decline: 'từ chối chia phần',
    withhold: 'giữ phần ăn của mình',
    resume: 'tiếp tục công việc trước đó',
    study: 'ngồi học',
    craft: 'dành thời gian làm việc riêng',
    savings: 'để dành ' + money(20000),
    rest: 'nghỉ ngơi',
    sleep: 'đi ngủ',
    appointment: 'dành thời gian cho cuộc hẹn riêng',
    send: 'nhắn riêng cho ' + to,
    deliver: 'đã gửi tới máy của ' + to,
    alert: 'nghe báo tin nhắn',
    read: 'đọc tin của ' + to,
    accept_cover: 'quyết định nhận ca giúp ' + to,
    decline_cover: 'không nhận được ca thay ' + to,
    confirmed: 'duyệt cho ' + to + ' nhận ca',
    posted: 'đăng lịch mới lên bảng',
    roster: 'thấy tên ' + to + ' trên lịch',
    corrected: 'đọc lại bảng và thấy ' + to + ' sẽ nhận ca',
    cover_started: 'vào ca thay ' + to,
    thanks: 'cảm ơn ' + to + ' vì đã làm thay',
  }
  if (e.kind === 'open_day') return 'Bắt đầu ngày mới'
  if (e.kind === 'pause') return 'Kết thúc ngày'
  if (e.kind === 'unconfirmed') return 'Đề nghị đổi ca chưa được duyệt'
  return who + ' ' + (phrase[e.kind] ?? e.kind)
}

export function recall(v: View, r: Record<string, unknown>) {
  const source = name(v, r.source)
  const usage =
    r.usage === 'home' ? 'ở nhà' : r.usage === 'company' ? 'có người ở gần' : 'nhắn riêng'
  const address = r.usage ? ' · ' + usage + ' · “' + r.self_term + ' / ' + r.address_term + '”' : ''
  const terms: Record<string, string> = {
    gate_locked: 'Đến ' + place(v, r.site) + ' lúc cửa còn khóa',
    gate_open: 'Thấy cửa đã mở ở ' + place(v, r.site),
    gate_shared: 'Kể cho ' + name(v, r.target) + ' nghe chuyện mở cửa trễ',
    gate_report:
      source +
      ' kể chuyện mở cửa trễ · ' +
      (r.firsthand
        ? 'Tự thấy'
        : r.origin
          ? 'Nghe từ ' + name(v, r.origin)
          : 'Không rõ nguồn ban đầu'),
    consider: 'Sẽ cân nhắc cho mượn ' + money(Number(r.amount)),
    promise: 'Đã hứa cho mượn ' + money(Number(r.amount)),
    alert: 'Nghe báo tin nhắn',
    roster: 'Bảng ca ngày ' + r.due + ' ghi tên ' + name(v, r.value),
    confirmed: 'Đã duyệt đổi ca ngày ' + r.due,
    unconfirmed: 'Ca ngày ' + r.due + ' chưa được duyệt',
    loan_report: 'Lời kể về khoản vay ' + money(Number(r.amount)),
    cover_request: 'Nhờ đổi ca ngày ' + r.due + ' · ' + r.reason,
    kept: 'Đã làm xong ca thay',
    missed: 'Hết ca mà chưa vào làm thay',
    cover_present: name(v, r.target) + ' có mặt lúc bắt đầu ca',
    cover_missing: 'Chưa thấy ' + name(v, r.target) + ' lúc bắt đầu ca',
    skipped: 'Không mua cơm',
    cover_started: 'Bắt đầu ca thay',
    accept_cover: 'Nhận đổi ca',
    decline_cover: 'Từ chối đổi ca',
    thanks: source + ' nói lời cảm ơn',
    present: source + ' có mặt cuối ca',
    without_lunch: source + ' chưa có phần ăn',
    shared:
      (r.role === 'received'
        ? 'Nhận nửa phần cơm của '
        : r.role === 'gave'
          ? 'Chia nửa phần cơm cho '
          : 'Chia phần ăn với ') + source,
    offer: source + ' ngỏ ý chia cơm',
    decline: source + ' từ chối',
    wages: 'Nhận ' + money(Number(r.amount)),
    buy: 'Mua cơm ở ' + place(v, r.source),
    sold_out: 'Hết phần ăn',
    no_funds: 'Không đủ tiền ăn',
  }
  return (
    (r.channel === 'read'
      ? 'Tin của ' + source + ' · '
      : r.channel === 'sent'
        ? 'Gửi ' + name(v, r.target) + ' · '
        : '') +
    (terms[String(r.kind)] ?? String(r.kind)) +
    address
  )
}
