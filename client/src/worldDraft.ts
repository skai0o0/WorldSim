import type { components } from './schema'

type Schema = components['schemas']
export type Package = Schema['Package']
export type EditorProps = { draft: Package; change: (next: Package) => void }

export function makePerson(id: string, home: string, work: string): Schema['LifeProfile'] {
  return {
    id,
    name: '',
    age: 25,
    home,
    work,
    job: 'Nhân viên',
    goal: 'Để dành tiền thuê nhà',
    pursuit: 'savings',
    outfit: 'Áo thun',
    uniform: 'Thẻ tên',
    start: 480,
    finish: 1020,
    day_off: 6,
    cash: 100000,
    wage: 200000,
    manager: false,
  }
}

export function emptyWorld(date: string): Package {
  return {
    name: '',
    start_date: date,
    seed: 1,
    meal_price: 25000,
    intimacy_mode: 'general',
    places: [
      { id: 'home', name: '', walk: 5, meals: 2 },
      { id: 'work', name: '', walk: 10, meals: 2 },
    ],
    people: ['resident_1', 'resident_2'].map((id) => makePerson(id, 'home', 'work')),
    boards: [],
    bonds: [],
    report: null,
    prior_message: null,
    exchange: null,
  }
}

export function newId(prefix: 'resident' | 'place' | 'rule') {
  return prefix + '_' + crypto.randomUUID().replaceAll('-', '').slice(0, 24)
}

export function placeInUse(d: Package, id: string) {
  return (
    d.gate?.site === id ||
    d.profile_rules?.some((r) => r.work === id || r.home === id) ||
    d.people.some((p) => p.work === id || p.home === id) ||
    d.boards.some((b) => b.site === id)
  )
}

export function personInUse(d: Package, id: string) {
  const { exchange: x, report: r, prior_message: m } = d
  return (
    d.places.some((p) =>
      p.zones?.some((z) => z.allowed?.includes(id) || z.stations?.includes(id)),
    ) ||
    d.profile_rules?.some((rule) => rule.resident === id) ||
    [x?.worker, x?.cover, x?.manager, r?.speaker, r?.listener, m?.author, m?.recipient].includes(
      id,
    ) ||
    d.bonds.some((b) => b.actor === id || b.target === id)
  )
}

export function downloadJson(filename: string, data: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }),
  )
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}

const messages: Record<string, string> = {
  entry_access: 'Lối vào đầu tiên phải mở cho mọi người.',
  invalid_zone: 'Đặt tên riêng cho từng khu. Tránh trùng tên địa điểm, dấu sao và dấu ngoặc kép.',
  disconnected_zones: 'Mỗi khu phải có đường nối về lối vào. Kiểm tra các lối đi hai chiều.',
  invalid_link: 'Kiểm tra lối đi bị lặp, nối vào chính nó hoặc nối tới khu không có thật.',
  invalid_station: 'Mỗi người chỉ có một vị trí thường ở trong mỗi địa điểm.',
  invalid_furnishing:
    'Đặt tên riêng cho từng đồ vật. Ly, bình nước và điện thoại đã có sẵn quy tắc riêng.',
  stale_revision: 'Nhánh gốc vừa thay đổi. Tải lại để xem phiên bản mới.',
  conflicting_board_rules: 'Hai luật bảng ca có cùng mức ưu tiên ở một nơi.',
  conflicting_profile_rules: 'Hai luật cùng mức ưu tiên đặt giá trị khác nhau cho cùng một người.',
  invalid_rule_hours:
    'Sau khi áp dụng luật, ca làm còn dưới hai tiếng. Kiểm tra giờ vào và giờ tan ca.',
  empty_profile_rule: 'Mỗi luật cần đặt ít nhất một giá trị.',
  duplicate_profile_rule: 'Mã luật áp dụng cho cư dân bị trùng.',
  unknown_rule_place: 'Một luật đang dùng địa điểm không còn trong thế giới.',
  unknown_rule_person: 'Một luật đang chọn cư dân không còn trong thế giới.',
  impossible_rule_scope: 'Một người không thể vừa ở vừa làm tại cùng địa điểm.',
  invalid_commute: 'Nơi ở và nơi làm phải khác nhau và có trong danh sách.',
  duplicate_id: 'Mã người hoặc địa điểm bị trùng.',
  invalid_hours: 'Mỗi ca cần kéo dài ít nhất hai tiếng.',
  invalid_gate_site: 'Chọn địa điểm có người làm việc để đặt giờ mở cửa.',
  no_shift_to_cover: 'Ngày đổi ca trùng với ngày nghỉ của người nhờ đổi.',
  invalid_exchange: 'Cần ba người khác nhau để nhờ đổi, nhận và duyệt ca.',
  invalid_manager_or_team: 'Người duyệt phải là quản lý và làm cùng nơi với hai người đổi ca.',
  missing_exchange_address: 'Thêm cách xưng hô cả hai chiều giữa hai người đổi ca.',
  missing_report_address: 'Thiếu cách xưng hô của người nhắc lại lời hứa với người nghe.',
  missing_message_address: 'Thiếu cách xưng hô của người gửi tin hôm trước với người nhận.',
  invalid_bond: 'Kiểm tra mã hai người và quan hệ trùng.',
  unknown_site: 'Địa điểm áp dụng luật chưa có trong danh sách.',
  extra_forbidden: 'Trường này không được phép.',
  string_pattern_mismatch: 'Kiểm tra mã định danh hoặc ký tự đặc biệt.',
  string_too_short: 'Không được để trống.',
  string_too_long: 'Tối đa 80 ký tự.',
  date_range: 'Chọn năm từ 1900 đến 9900.',
  int_type: 'Hãy nhập số nguyên.',
  key_reused: 'Mã này đã dùng cho một bản khác. Đóng trình tạo rồi mở lại.',
  trial_world_changed: 'Buổi thử đã có thế giới. Tải lại trang và chọn tiếp tục để xem bản đã lưu.',
  trial_requires_new_world: 'Buổi thử cần một thế giới được tạo từ đầu.',
  trial_missing_address:
    'Mở mục Quan hệ và xưng hô rồi đặt cách xưng hô cho ít nhất một cặp cư dân.',
  conflicting_access_rules: 'Hai luật ra vào cùng mức ưu tiên bị xung đột.',
  conflicting_norm_rules: 'Hai quy chuẩn cùng mức ưu tiên bị xung đột.',
  invalid_zone_lock: 'Khu phải bật cho phép khóa cửa trước khi đặt mặc định khóa.',
  invalid_extended_hours: 'Giờ ca mở rộng cần kéo dài ít nhất hai tiếng trong ngày.',
  age_verification_required: 'Cần xác nhận từ đủ 18 tuổi để bật chế độ tường minh.',
  policy_ceiling: 'Thế giới này không mở chế độ nội dung đó.',
  adult_route_unavailable: 'Chưa có máy chủ tự host cho phép nội dung 18+.',
  adults_only: 'Mọi cư dân trong thế giới phải từ đủ 18 tuổi.',
}

const fields: Record<string, string> = {
  profile_rules: 'Luật áp dụng cho cư dân',
  effects: 'Giá trị áp dụng',
  day_off: 'Ngày nghỉ',
  zones: 'Khu',
  objects: 'Đồ vật',
  description: 'Mô tả',
  refills: 'Lượng nước trong bình',
  water: 'Ly nước',
  people: 'Cư dân',
  places: 'Địa điểm',
  bonds: 'Quan hệ',
  forms: 'Cách xưng hô',
  company: 'Có người khác ở gần',
  message: 'Nhắn riêng',
  boards: 'Bảng ca',
  name: 'Tên',
  start_date: 'Ngày đầu',
  seed: 'Hạt giống',
  meal_price: 'Giá phần ăn',
  meals: 'Phần ăn mỗi ngày',
  walk: 'Phút đi bộ',
  age: 'Tuổi',
  job: 'Công việc',
  goal: 'Mục tiêu',
  outfit: 'Trang phục',
  uniform: 'Đồng phục',
  start: 'Vào ca từ 08:00 đến 16:00',
  finish: 'Tan ca từ 10:00 đến 20:00',
  wage: 'Tiền công',
  cash: 'Tiền ban đầu',
  exchange: 'Đổi ca',
  day: 'Ngày áp dụng',
  gate: 'Giờ mở cửa',
  opens: 'Giờ mở cửa từ 08:01 đến 09:00',
  relay: 'Cách kể lại',
  reason: 'Lý do',
  own: 'Xưng',
  other: 'Gọi',
  report: 'Lời kể',
  prior_message: 'Tin nhắn hôm trước',
  amount: 'Số tiền',
  priority: 'Mức ưu tiên',
}

type Issue = {
  loc: (number | string)[]
  type: string
  msg: string
  ctx?: { ge?: number; le?: number }
}
export function explain(detail: string | Issue[], draft?: Package, preview = false) {
  const issue = Array.isArray(detail) ? detail[0] : undefined
  const [code, id, key, first, second] =
    issue?.type === 'value_error'
      ? issue.msg.replace('Value error, ', '').split(' ')
      : [issue?.type ?? String(detail)]
  const parts = issue?.loc.slice(preview ? 1 : 2) ?? []
  const who = draft?.people.find((p) => p.id === id)?.name
  if (code === 'conflicting_profile_rules' && draft) {
    const names = [first, second].map((rule) => draft.profile_rules?.find((r) => r.id === rule))
    if (names[0] && names[1])
      return [
        who,
        fields[key],
        '“' +
          names[0].name +
          '” và “' +
          names[1].name +
          '” cùng ưu tiên ' +
          names[0].priority +
          ' nhưng khác giá trị. Đổi mức ưu tiên hoặc đặt cùng giá trị.',
      ].join(' · ')
  }
  const path = parts
    .map((k) => (typeof k === 'number' ? String(k + 1) : Object.hasOwn(fields, k) ? fields[k] : k))
    .join(' · ')
  const message =
    issue?.ctx?.ge != null
      ? 'Tối thiểu ' + issue.ctx.ge + '.'
      : issue?.ctx?.le != null
        ? 'Tối đa ' + issue.ctx.le + '.'
        : Object.hasOwn(messages, code)
          ? messages[code]
          : 'Kiểm tra lại dữ liệu và giới hạn cho phép.'
  return [who, path, message].filter(Boolean).join(' · ')
}
