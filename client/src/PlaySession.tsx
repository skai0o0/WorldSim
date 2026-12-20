import { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft,
  ArrowUp,
  Clock,
  LockSimple,
  MapPin,
  PersonSimpleWalk,
  UsersThree,
  X,
  BowlFood,
  Chats,
  Briefcase,
  Moon,
  Phone,
  PhoneDisconnect,
  SpeakerHigh,
  SpeakerSlash,
} from '@phosphor-icons/react'
import { api, ApiError } from './api'
import { at, money, activity } from './lifeText'
import { Avatar, StatRow } from './avatar'
import { Growth, Network, SocialTrace } from './Relationships'
import { useFeed } from './useFeed'
import { PersonalActions } from './Courtship'
import { AgeGate } from './AgeGate'
import { LoanBook, LoanDraft, LoanTrace } from './Loans'
import { AddressCard, AddressTrace, AddressDraft } from './AddressForms'
import { effectiveProfile, RuleImpact } from './RuleImpact'
import { area, LocationBar, ObjectActions, SpaceTrace } from './PlaySpaces'
import type { components } from './schema'

type Schema = components['schemas']
type View = Schema['PlayView']
type Event = Schema['PlayEvent']
type Command = Schema['PlayCommand']
const reasons: Record<string, string> = {
  day_or_person:
    'Chưa rõ bạn nói về ngày mai hay đang hỏi Mai. Hãy ghi “ngày mai” hoặc thêm cách gọi trước tên.',
  listener_needed: 'Bạn đang nói với ai? Những người ở gần vẫn nghe được.',
  unclear_cash: 'Ghi rõ tên người nhận và một số tiền bằng đồng.',
  no_loan: 'Chưa có khoản vay đang chờ giao hoặc còn nợ với người này.',
  loan_pending: 'Đã dừng để bạn xem đề nghị trước khi giao tiền.',
  no_offer: 'Không có đề nghị vay còn hiệu lực giữa hai người.',
  no_tender: 'Người vay chưa đề nghị trả số tiền này.',
  amount_mismatch: 'Số tiền khác với đề nghị trước đó.',
  wrong_party: 'Kiểm tra lại ai là người vay và ai cho vay.',
  overpayment: 'Số tiền trả lớn hơn khoản còn nợ.',
  incoming_call: 'Có cuộc gọi đến nên đã dừng chờ.',
  no_unsaid: 'Không còn câu nào đang chờ nói với người này.',
  call_ended: 'Cuộc gọi đã kết thúc.',
  unanswered: 'Không có người nghe máy. Phần sau chưa được thực hiện.',
  not_connected: 'Chưa kết nối. Lời nói chưa được gửi đi.',
  line_busy: 'Hãy kết thúc cuộc gọi trước khi làm việc này.',
  wrong_line: 'Người được gọi tên không khớp với đầu dây hiện tại.',
  no_call: 'Hiện không có cuộc gọi.',
  not_ringing: 'Không có cuộc gọi đến để nhận.',
  family: 'Hai người là người nhà.',
  no_date: 'Hai người chưa hẹn hò.',
  no_date_offer: 'Không có lời ngỏ hẹn hò còn hiệu lực từ người này.',
  no_outgoing_offer: 'Bạn không có lời ngỏ nào đang chờ người này trả lời.',
  respect_boundary: 'Người ấy đã nói không hoặc đã chủ động dừng lại.',
  no_touch: 'Hiện không nắm tay ai.',
  hand_pending: 'Hãy kết thúc lần trước rồi mới hỏi tiếp.',
  release_first: 'Cần buông tay trước khi làm việc này.',
  no_permission: 'Chưa có sự đồng ý nắm tay còn hiệu lực ở đây.',
  existing_role: 'Hai người đã là bạn hoặc người nhà.',
  already_asked: 'Hai người đã là bạn hoặc đang chờ câu trả lời.',
  give_space: 'Vừa có lời từ chối. Hãy để người ấy có thời gian riêng.',
  busy: 'Người ấy đang bận hoặc cần nghỉ.',
  no_friendship: 'Chưa có tình bạn mới để kết thúc.',
  no_invite: 'Chưa có lời mời kết bạn từ người này.',
  changed_conditions: 'Hoàn cảnh đã thay đổi. Lúc này chưa thể xác nhận lại lời mời.',
  interpretation_failed: 'Chưa hiểu rõ hành động này. Hãy tách mỗi việc thành một cặp dấu sao.',
  syntax: 'Đặt lời trong “…” và hành động trong *…*. Mỗi lượt tối đa 16 bước.',
  recipient: 'Chưa rõ người nhận. Chọn người nghe hoặc ghi rõ tên.',
  already_here: 'Bạn đang ở đây.',
  place: 'Chưa xác định được nơi đến. Chọn trên bản đồ.',
  out_of_range: 'Người ấy không ở gần hoặc đang ngủ. Có thể nhắn tin riêng.',
  sold_out: 'Ở đây đã hết phần ăn.',
  no_funds: 'Không đủ tiền mua cơm.',
  tired: 'Cần nghỉ một chút trước khi tiếp tục.',
  duration: 'Có thể chờ từ 1 phút đến 24 giờ.',
  home: 'Hãy về nhà trước khi ngủ.',
  shift: 'Bạn cần có mặt ở nơi làm trong ca của mình.',
  unsupported: 'Chưa xử lý được hành động này. Mở mục Thao tác để xem những việc đang làm được.',
  closed: 'Cửa chưa mở. Bạn đang ở ngoài cửa.',
  outside: 'Bạn đang ở ngoài cửa. Có thể chờ, nhắn tin hoặc chọn nơi đến.',
  condition: 'Đã dừng chờ theo điều kiện bạn đặt.',
  no_water: 'Trên bàn không có sẵn ly nước.',
  hands: 'Cần đặt vật đang cầm xuống trước.',
  zone_restricted: 'Không có lối đi được phép vào khu này.',
  unknown_zone: 'Không tìm thấy khu này tại đây.',
  object_missing: 'Không thấy món đó trên bàn ở đây.',
  fixed_object: 'Món này chỉ để xem, không thể cầm lên.',
  no_empty: 'Không có ly rỗng ở đây.',
  no_pitcher: 'Không còn nước trong bình tại đây.',
  need_empty: 'Cần cầm một ly rỗng trước khi rót.',
  not_held: 'Bạn không cầm món đó.',
  empty: 'Bạn cần cầm một ly còn nước.',
  no_glass: 'Bạn không cầm ly nào.',
  local_unavailable: 'Không kết nối được model tại máy. Chưa có lời đáp.',
  decision_invalid: 'Không xác nhận được lựa chọn của cư dân. Chưa phát lời nào.',
  decision_unavailable: 'Không kết nối được model quyết định. Chưa có lời đáp.',
  line_rejected: 'Lời đáp chưa qua kiểm tra. Chưa phát lời nào.',
  service_restart: 'Máy chủ khởi động lại. Đã giữ các bước trước đó.',
  no_draft: 'Chưa có tin nhắn nháp.',
  interrupted: 'Lượt bị gián đoạn. Những bước đã lưu vẫn còn.',
  zone_locked: 'Cửa phòng đang bị khóa.',
  not_lockable: 'Khu này không có khóa cửa.',
  already_locked: 'Cửa đang khóa sẵn.',
  already_unlocked: 'Cửa đang mở sẵn.',
  not_wearable: 'Món này không mặc được.',
  role_restricted: 'Bạn không có quyền dùng món này.',
  privacy_needed: 'Cần chỗ riêng tư hơn để làm việc này.',
  depleted: 'Đã dùng hết lượt.',
  dress_code: 'Quy định ở đây không cho thay đồ.',
  policy_ceiling: 'Thế giới này không bật mức thân mật đó.',
  adult_route_unavailable: 'Chưa có máy chủ tự host hỗ trợ nội dung 18+.',
  age_verification_required: 'Cần xác nhận 18+ để bật chế độ tường minh.',
  adults_only: 'Mọi cư dân phải từ đủ 18 tuổi.',
}
const moves: Record<string, string> = {
  agree_loan: 'Đồng ý về số tiền',
  counter_loan: 'Đề nghị cho mượn ít hơn',
  refill: 'Rót nước',
  reply: 'Trả lời',
  quiet: 'Im lặng',
  decline: 'Từ chối',
  clarify: 'Hỏi lại',
}
const feelings: Record<string, string> = {
  neutral: 'Bình thường',
  at_ease: 'Thoải mái hơn',
  guarded: 'Muốn giữ khoảng cách',
  upset: 'Đang khó chịu',
  settling: 'Đang nguôi giận',
}
const origins: Record<string, string> = {
  shared_question: 'Câu hỏi vừa nghe',
  experience: 'Việc mình vừa làm',
  sighting: 'Tận mắt thấy',
  enter_site: 'Đến nơi',
  enter_zone: 'Đến khu',
  leave_zone: 'Rời khu',
  depart: 'Rời đi',
  take: 'Cầm ly',
  take_empty: 'Cầm ly rỗng',
  drink: 'Uống nước',
  take_drink: 'Uống nước',
  put: 'Đặt ly',
  pour: 'Rót nước',
  refill: 'Rót thêm nước',
  pick_item: 'Cầm đồ vật',
  put_item: 'Đặt đồ vật',
  call: 'Qua điện thoại',
  phone_side: 'Nghe ở gần',
  speaker_voice: 'Nghe qua loa',
  movement: 'Cử động',
  recollection: 'Ký ức trước ngày đầu',
  prior_message: 'Tin nhắn trước ngày đầu',
  room: 'Lời nói',
  whisper: 'Lời nói nhỏ',
  read: 'Tin đã đọc',
  message: 'Tin nhắn',
  meal: 'Bữa ăn',
  offer: 'Lời mời',
  decline: 'Từ chối',
  gesture: 'Cử chỉ',
}
const channels: Record<string, string> = {
  call: 'Điện thoại',
  phone_side: 'Nghe ở gần',
  speaker_voice: 'Loa ngoài',
  room: 'Nói',
  sent: 'Tin đã gửi',
  message: 'Tin nhắn',
  whisper: 'Nói nhỏ',
  thought: 'Nghĩ thầm',
  read: 'Tin đã đọc',
}
const stepNames: Record<string, string> = {
  receive_loan: 'Nhận tiền vay',
  decline_loan: 'Từ chối khoản vay',
  fund_loan: 'Giao tiền vay',
  receive_payment: 'Nhận tiền trả nợ',
  repay: 'Trả một phần',
  repay_all: 'Trả hết nợ',
  move_zone: 'Chuyển khu',
  take_empty: 'Cầm ly rỗng',
  pour: 'Rót nước',
  pick_item: 'Cầm đồ vật',
  put_item: 'Đặt đồ vật xuống',
  examine: 'Xem kỹ',
  dial: 'Gọi điện',
  discard_unsaid: 'Bỏ câu chưa nói',
  hang_up: 'Cúp máy',
  speaker_on: 'Bật loa ngoài',
  speaker_off: 'Tắt loa ngoài',
  pick_up: 'Bắt máy',
  dismiss: 'Từ chối cuộc gọi',
  ask_date: 'Ngỏ lời hẹn hò',
  await_date: 'Chờ trả lời chuyện hẹn hò',
  withdraw_date: 'Rút lại lời ngỏ',
  accept_date: 'Nhận lời hẹn hò',
  decline_date: 'Từ chối hẹn hò',
  end_date: 'Chia tay',
  ask_hand: 'Xin phép nắm tay',
  hold_hand: 'Nắm tay',
  release: 'Buông tay',
  visit: 'Rủ ngồi chơi',
  ask_friend: 'Ngỏ lời làm bạn',
  accept_friend: 'Nhận lời làm bạn',
  decline_friend: 'Từ chối kết bạn',
  end_friend: 'Dừng tình bạn',
  interpret: 'Hiểu hành động',
  face: 'Quay sang',
  stand: 'Đứng dậy',
  sit: 'Ngồi xuống',
  smile: 'Mỉm cười',
  wave: 'Vẫy tay',
  nod: 'Gật đầu',
  shake: 'Lắc đầu',
  ...channels,
  mode: 'Chọn kênh',
  wait: 'Chờ',
  rest: 'Nghỉ',
  sleep: 'Ngủ',
  walk: 'Đi bộ',
  eat: 'Ăn cơm',
  work: 'Làm việc',
  treat: 'Mời ăn',
  draft: 'Soạn nháp',
  send: 'Gửi nháp',
  take: 'Cầm ly',
  drink: 'Uống nước',
  take_drink: 'Cầm ly và uống',
  put: 'Đặt ly',
  gesture: 'Cử chỉ',
  phone: 'Lấy điện thoại',
  look: 'Quan sát',
  use_affordance: 'Tương tác đồ vật',
  toggle_lock: 'Khóa / mở khóa cửa',
  read_object: 'Đọc ghi chú',
  wear_item: 'Thay trang phục',
  give_item: 'Đưa đồ',
  expressive_act: 'Cử chỉ tự do',
  ask_close: 'Ngồi sát / tựa vai',
  ask_embrace: 'Ôm',
  ask_kiss: 'Hôn',
  ask_intimate: 'Âu yếm',
  ask_explicit: 'Thân mật trọn vẹn',
  stop_intimacy: 'Dừng lại',
}
const addressReasons: Record<string, string> = {
  name: 'Gọi tên',
  address: 'Cách xưng hô',
  selected: 'Người nghe đã chọn',
  confirmed: 'Bạn vừa xác nhận',
  recent: 'Tiếp lời người vừa nói',
  gaze: 'Hướng nhìn',
  floor: 'Nói chung với mọi người',
  group: 'Hỏi cả nhóm',
  named_group: 'Gọi đích danh nhiều người',
  group_followup: 'Hỏi tiếp cùng nhóm',
}

const bidOutcomes: Record<string, string> = {
  silence: 'Im lặng',
  failure: 'Lỗi dịch vụ',
  answered: 'Đã có người đáp',
  expired: 'Hết lượt',
  keeping_distance: 'Giữ khoảng cách',
  occupied: 'Đang bận',
  interrupted: 'Đã dừng',
  changed: 'Người nghe đã thay đổi',
  action: 'Rót nước',
  reply: 'Lên tiếng',
}

type RoomAddress = {
  target?: string
  basis: string
  repeat?: boolean
  heard_at?: number
  members?: string[]
  mode?: string
  edge?: string
  prior_at?: number
}

const decisionIssues: Record<string, string> = {
  missing_episode: 'Ký ức ngoài danh sách',
  invalid_format: 'Sai định dạng quyết định',
  unavailable_move: 'Lựa chọn không khả dụng',
}

function RoomTrace({ v, step }: { v: View; step: View['trace'][number] }) {
  const a = step.addressing as RoomAddress | undefined
  if (!a) return null
  return (
    <div className="play-episode">
      <b>
        {addressReasons[a.basis]}
        {a.target && ' · ' + who(v, a.target)}
      </b>
      {a.members && (
        <>
          <p>
            {a.mode === 'one'
              ? 'Chỉ cần một câu trả lời'
              : 'Mỗi người tự quyết định có trả lời hay không'}
          </p>
          {a.prior_at != null && <p>Tiếp câu hỏi lúc {stamp(a.prior_at)}</p>}
          {Array.isArray(step.bids) &&
            step.bids.map((bid) => (
              <div className="play-bid" key={bid.id}>
                <time>{bid.second == null ? '—' : '+' + bid.second + ' giây'}</time>
                <span>
                  <b>{who(v, bid.id)}</b> · {bidOutcomes[bid.basis]}
                  {bid.heard > 0 && <small>Đã nghe {bid.heard} lời đáp trước đó</small>}
                </span>
              </div>
            ))}
        </>
      )}
      {a.repeat && (
        <p>
          {a.heard_at != null
            ? 'Đã nghe câu hỏi lúc ' + stamp(a.heard_at)
            : 'Chưa rõ câu hỏi trước đó.'}
        </p>
      )}
    </div>
  )
}

function who(v: View, id: unknown) {
  return v.residents.find((r) => r.id === id)?.name ?? 'Chưa rõ'
}
function asNum(value: unknown): number | null {
  return typeof value === 'number' ? value : null
}
function where(v: View, id: unknown) {
  return v.package.places.find((r) => r.id === id)?.name ?? 'Trên đường'
}
function stamp(n: number, second?: number | null) {
  return at(n % 1440) + (second == null ? '' : ':' + String(second).padStart(2, '0'))
}
function Log({ v, events, actor }: { v: View; events: Event[]; actor: string }) {
  return (
    <>
      {events.map((e, i) => {
        const own = e.source === actor
        const name = e.kind === 'speaker_voice' ? 'Giọng chưa rõ' : who(v, e.source)
        const kind = channels[e.kind]
        const day = i === 0 || Math.floor(e.at / 1440) !== Math.floor(events[i - 1].at / 1440)
        return (
          <div key={i} className="play-entry">
            {day && (
              <div className="play-date">
                <span>Ngày {Math.floor(e.at / 1440) + 1}</span>
              </div>
            )}
            {kind ? (
              <div
                className={
                  'play-line' +
                  (own ? ' own' : '') +
                  (e.kind !== 'room' ? ' private' : '') +
                  ' channel-' +
                  e.kind
                }
              >
                {!own && <Avatar id={e.source} name={name} size="md" />}
                <div className="play-bubble-col">
                  <small>
                    {name}
                    {e.addressees?.length
                      ? ' → ' + e.addressees.map((id) => who(v, id)).join(', ')
                      : e.target
                        ? ' → ' + who(v, e.target)
                        : ''}{' '}
                    · {kind} · {stamp(e.at, e.second)}
                  </small>
                  <p>{e.text}</p>
                </div>
              </div>
            ) : (
              <p className="play-event">
                {e.kind !== 'time' && <time>{stamp(e.at, e.second)} </time>}
                {[
                  'time',
                  'enter',
                  'look',
                  'examine',
                  'pick_item',
                  'put_item',
                  'take_empty',
                  'pour',
                  'pay',
                  'wait',
                  'rest',
                  'sleep',
                  'gesture',
                  'take',
                  'put',
                  'take_drink',
                  'drink',
                  'phone',
                  'closed',
                  'offer',
                ].includes(e.kind) && own
                  ? ''
                  : name + ' '}
                {e.text}
                {e.kind === 'personal' && <small>Chỉ hai người nghe</small>}
              </p>
            )}
          </div>
        )
      })}
    </>
  )
}
function Inspector({
  v,
  selected,
  select,
  nearbyIds,
}: {
  v: View
  selected: string
  select: (id: string) => void
  nearbyIds: string[]
}) {
  const [tab, setTab] = useState<'state' | 'memory' | 'trace' | 'ties'>('state')
  const [logs, setLogs] = useState<Event[]>()
  const [failure, setFailure] = useState(false)
  const r = v.residents.find((r) => r.id === selected) ?? v.residents[0]
  const profile = effectiveProfile(v.package, v.rulings, r.id)
  const tie = r.relationship
  const personal = v.memories.filter((m) => m.owner === r.id)
  const nearbyPeople = v.residents.filter((p) => nearbyIds.includes(p.id))
  useEffect(() => {
    if (tab !== 'memory') return
    let live = true
    setLogs(undefined)
    setFailure(false)
    api<Event[]>('play/' + v.id + '/memories/' + r.id)
      .then((list) => {
        if (live) setLogs(list)
      })
      .catch(() => {
        if (live) setFailure(true)
      })
    return () => {
      live = false
    }
  }, [v.id, v.revision, r.id, tab])
  return (
    <>
      <h2>
        <UsersThree /> Cư dân
      </h2>
      <div className="play-tabs">
        {(['state', 'ties', 'memory', 'trace'] as const).map((t, i) => (
          <button key={t} aria-pressed={tab === t} onClick={() => setTab(t)}>
            {['Thẻ', 'Quan hệ', 'Ký ức', 'Luồng xử lý'][i]}
          </button>
        ))}
      </div>
      {tab === 'trace' ? (
        <>
          <small>Góc nhìn quản trị · Lượt gần nhất</small>
          {!v.trace.length && <p>Chưa có bước nào được ghi.</p>}
          {v.trace.map((t, i) => (
            <div key={i} className="play-step">
              <b>
                {i + 1}. {stepNames[String(t.step)] ?? 'Hành động'} ·{' '}
                {t.started_at != null && t.started_at !== t.at
                  ? stamp(Number(t.started_at)) + ' → '
                  : ''}
                {stamp(Number(t.at))}
              </b>
              <SpaceTrace v={v} step={t} />
              <RoomTrace v={v} step={t} />
              <AddressTrace v={v} step={t} />
              <LoanTrace v={v} step={t} />
              {t.speaker && !(t.addressing as RoomAddress | undefined)?.members ? (
                <p>
                  {who(v, t.speaker)} ·{' '}
                  {t.decision === 'silence'
                    ? 'Im lặng'
                    : t.decision === 'action'
                      ? 'Rót nước vào ly trên bàn'
                      : t.decision === 'failure'
                        ? 'Lỗi sinh lời'
                        : 'Phản hồi'}{' '}
                  · {String(t.memories)} ký ức
                </p>
              ) : null}
              {Array.isArray(t.audience) && (
                <p>
                  {t.channel === 'call' ? 'Có thể nghe lời đáp' : 'Người trong cuộc'} ·{' '}
                  {t.audience.map((a) => who(v, a)).join(', ')}
                </p>
              )}
              {Array.isArray((t.surface as { witnesses?: string[] } | undefined)?.witnesses) && (
                <p>
                  Thấy hành động ·{' '}
                  {(t.surface as { witnesses: string[] }).witnesses
                    .map((id) => who(v, id))
                    .join(', ')}
                </p>
              )}
              {Array.isArray(t.hearing) &&
                t.hearing.map((h, j) => (
                  <div className="play-episode" key={j}>
                    <b>
                      {who(v, h.speaker)} → {who(v, h.listener)} ·{' '}
                      {h.speakerphone ? 'Loa ngoài' : 'Loa trong'}
                    </b>
                    <p>
                      Nghe trực tiếp ·{' '}
                      {h.nearby.map((a: string) => who(v, a)).join(', ') || 'Không có người khác'}
                    </p>
                    {h.playback.length > 0 && (
                      <p>
                        Nghe qua loa · {h.playback.map((a: string) => who(v, a)).join(', ')} · Chưa
                        rõ giọng ai
                      </p>
                    )}
                  </div>
                ))}
              {typeof t.unspent_minutes === 'number' && t.unspent_minutes > 0 && (
                <p>Còn {t.unspent_minutes} phút chờ chưa thực hiện.</p>
              )}
              {Array.isArray(t.considered) &&
                t.considered.map((a, j) => (
                  <div className="play-episode" key={j}>
                    <b>
                      {who(v, a.speaker)} → {who(v, a.listener)}
                    </b>
                    <p>
                      {moves[a.move] ?? 'Chưa quyết định'} · {a.eligible} ký ức có thể dùng
                    </p>
                    {a.resolution === 'table' && <p>Đã kiểm tra ly và bình nước ngay tại bàn.</p>}
                    {a.resolution === 'requested_pause' && (
                      <p>Người gửi đã xin tạm dừng nhắn tin.</p>
                    )}
                    {a.resolution === 'recent_trip' && !a.recalled && (
                      <p>Không kể lại hành trình.</p>
                    )}
                    {a.resolution === 'unverified' && (
                      <p>Chưa có bằng chứng để xác nhận chuyện cũ.</p>
                    )}
                    {a.resolution === 'schedule' && <p>Đã đối chiếu giờ với lịch làm hôm nay.</p>}
                    {a.resolution === 'known_reference' && (
                      <p>Đã đối chiếu con số với lời người hỏi.</p>
                    )}
                    {a.recalled && (
                      <p>
                        Gợi nhớ · {origins[a.recalled.channel]} ·{' '}
                        {a.recalled.minute < 0
                          ? Math.ceil(-a.recalled.minute / 1440) + ' ngày trước'
                          : stamp(a.recalled.minute)}
                      </p>
                    )}
                    {a.effect?.mood && (
                      <p>
                        {feelings[a.effect.mood]}
                        {Object.entries(a.effect.changes).map(
                          ([k, n]) =>
                            ' · ' +
                            (k === 'friction' ? 'Va chạm' : 'Gần gũi') +
                            ' ' +
                            (Number(n) > 0 ? '+' : '') +
                            String(n),
                        )}
                      </p>
                    )}
                  </div>
                ))}
              {Array.isArray(t.calls) &&
                t.calls.map((c, j) => (
                  <p key={j}>
                    <b>
                      {c.resident && who(v, c.resident) + ' · '}
                      {c.stage === 'decision'
                        ? 'Quyết định · ' + c.questions + ' câu'
                        : c.stage === 'interpreter'
                          ? 'Hiểu hành động'
                          : 'Viết lời'}
                    </b>{' '}
                    · {c.reported_model ?? c.requested_model}
                    {typeof c.profile_id === 'string' ? ' (' + c.profile_id + ')' : ''}
                    {typeof c.wording_mode === 'string'
                      ? ' · ' + (c.wording_mode === 'free_validated' ? 'Tự viết' : 'Mẫu chuẩn')
                      : ''}{' '}
                    · {c.elapsed_ms} ms ·{' '}
                    {c.total_tokens ??
                      (c.input_tokens != null && c.output_tokens != null
                        ? c.input_tokens + c.output_tokens
                        : '—')}{' '}
                    token{decisionIssues[c.issue] && ' · ' + decisionIssues[c.issue]}
                  </p>
                ))}
              {(() => {
                const comp = t.compiler as
                  | {
                      selected?: number
                      candidates?: number
                      long_term_hits?: number
                      compressed_rumors?: number
                      writer?: { estimated_tokens?: number }
                      decision?: { estimated_tokens?: number }
                    }
                  | undefined
                if (!comp) return null
                return (
                  <small>
                    Ngữ cảnh: {String(comp.selected ?? 0)}/{String(comp.candidates ?? 0)} ký ức ·{' '}
                    {String(comp.long_term_hits ?? 0)} dài hạn · gộp{' '}
                    {String(comp.compressed_rumors ?? 0)} tin trùng ·{' '}
                    {String(comp.writer?.estimated_tokens ?? comp.decision?.estimated_tokens ?? '—')}{' '}
                    token
                  </small>
                )
              })()}
              <small>
                {String(t.scheduled_events)} sự kiện nền · {String(t.observations)} ghi nhận
              </small>
              {Array.isArray(t.social) && <SocialTrace v={v} rows={t.social} />}
              <details>
                <summary>Dữ liệu kỹ thuật</summary>
                <pre>{JSON.stringify(t, null, 2)}</pre>
              </details>
            </div>
          ))}
        </>
      ) : (
        <>
          {nearbyPeople.length > 0 && (
            <section className="nearby-panel" aria-label="Cư dân ở gần">
              <div className="nearby-panel-head">
                <small>Ở cạnh bạn</small>
                <span className="pill-count">{nearbyPeople.length}</span>
              </div>
              <div className="nearby-cards">
                {nearbyPeople.slice(0, 4).map((p) => {
                  const pTie = p.relationship
                  const pAddr = p.address
                  return (
                    <button
                      type="button"
                      key={p.id}
                      aria-label={'Chọn thẻ ' + p.name}
                      className={'nearby-card' + (p.id === r.id ? ' active' : '')}
                      onClick={() => select(p.id)}
                    >
                      <div className="nearby-card-top">
                        <Avatar id={p.id} name={p.name} size="md" />
                        <div className="nearby-card-id">
                          <b>{p.name}</b>
                          <small>{activity[p.activity]}</small>
                        </div>
                        <span className={'mood-chip mood-' + p.disposition}>
                          {feelings[p.disposition] ?? 'Bình thường'}
                        </span>
                      </div>
                      {p.outfit && <p className="nearby-outfit">{p.outfit}</p>}
                      {pTie && (
                        <div className="nearby-mini-stats">
                          <StatRow label="Gần gũi" value={asNum(pTie.closeness)} tone="jade" />
                          <StatRow label="Tin tưởng" value={asNum(pTie.trust)} tone="calm" />
                          <StatRow label="Va chạm" value={asNum(pTie.friction)} tone="warn" />
                        </div>
                      )}
                      {pAddr && (
                        <small className="nearby-terms">
                          Xưng “{pAddr.self_term}” / gọi “{pAddr.address_term}”
                        </small>
                      )}
                    </button>
                  )
                })}
              </div>
            </section>
          )}
          <select aria-label="Xem cư dân" value={r.id} onChange={(e) => select(e.target.value)}>
            {v.residents.map((p) => (
              <option value={p.id} key={p.id}>
                {p.name} · {where(v, p.place)}
              </option>
            ))}
          </select>
          {tab === 'ties' ? (
            <Network r={r} v={v} select={select} />
          ) : tab === 'memory' ? (
            <>
              {personal.map((m, i) => (
                <div className="play-episode" key={i}>
                  <b>
                    {who(v, m.contact)} · {m.days_ago} ngày trước
                  </b>
                  <p>{m.text}</p>
                  <small>
                    {m.disclosure === 'pair' ? 'Chỉ nói riêng' : 'Có thể nhắc trước mọi người'}
                  </small>
                </div>
              ))}
              <small>Chỉ những gì {r.name} ghi nhận trong phiên</small>
              {failure ? (
                'Không tải được ký ức.'
              ) : !logs ? (
                'Đang tải…'
              ) : !logs.length ? (
                'Chưa có ghi nhận.'
              ) : (
                <Log v={v} events={logs} actor={r.id} />
              )}
            </>
          ) : (
            <div className="dossier-card">
              <div className="dossier-head">
                <Avatar id={r.id} name={r.name} size="lg" />
                <div className="dossier-title">
                  <h3>
                    {r.name} · {r.age} tuổi
                  </h3>
                  <p>
                    {r.job} · {activity[r.activity]}
                  </p>
                </div>
              </div>
              <small className="dossier-meta">
                {r.destination && !r.next_zone
                  ? 'Đang tới ' + where(v, r.destination)
                  : where(v, r.place ?? r.destination)}{' '}
                · {r.zone && area(v, r.place, r.zone) + ' · '}
                {r.next_zone &&
                  'Đang tới ' + area(v, r.place ?? r.destination, r.next_zone) + ' · '}
                {r.condition}
              </small>
              <div className="play-stats">
                <StatRow label="Sức lực" value={r.energy} tone="jade" />
                <StatRow label="Độ đói" value={r.hunger} tone="warm" />
                <StatRow label="Căng thẳng" value={r.stress ?? 20} tone="warn" />
                <StatRow label="Kết nối" value={r.social ?? 55} tone="calm" />
                {tie && (
                  <>
                    <StatRow label="Tin tưởng" value={asNum(tie.trust)} tone="calm" />
                    <StatRow label="Gần gũi" value={asNum(tie.closeness)} tone="jade" />
                    <StatRow label="Va chạm" value={asNum(tie.friction)} tone="warn" />
                    <StatRow label="Thu hút" value={asNum(tie.attraction)} tone="warm" />
                  </>
                )}
              </div>
              <AddressCard v={v} r={r} />
              <RuleImpact pkg={v.package} rulings={v.rulings} person={r.id} />
              {r.until != null && (
                <p className="play-episode">
                  {feelings[r.disposition]} khi nói chuyện với {who(v, v.actor)}
                </p>
              )}
              <Growth v={v} r={r} />
              <dl className="dossier-dl">
                {Object.entries({
                  'Trang phục': r.outfit,
                  'Tư thế': r.posture,
                  'Nét mặt': r.expression,
                  'Hướng nhìn': r.gaze,
                  Tay: r.hands,
                  'Tiền mặt': money(r.cash),
                  'Dự tính': profile.goal,
                  'Nơi ở': where(v, profile.home),
                  'Ca làm':
                    where(v, profile.work) + ' · ' + at(profile.start) + ' – ' + at(profile.finish),
                  'Cách nói': v.voices[r.id],
                  'Giới hạn': v.boundaries[r.id],
                  'Ghi chú riêng': v.notes[r.id],
                }).map(([label, value]) =>
                  value ? (
                    <div key={label}>
                      <dt>{label}</dt>
                      <dd>{value}</dd>
                    </div>
                  ) : null,
                )}
              </dl>
            </div>
          )}
        </>
      )}
    </>
  )
}

function ModeToggle({ v, onUpdate }: { v: View; onUpdate: (next: View) => void }) {
  const [askAge, setAskAge] = useState(false)
  const [busy, setBusy] = useState(false)
  const current = v.intimacy_mode ?? 'general'
  async function setMode(mode: 'romantic_fade' | 'adult_explicit') {
    setBusy(true)
    try {
      const next = await api<View>('play/' + v.id + '/intimacy-mode', { mode })
      onUpdate(next)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="play-invite">
      <span>{current === 'adult_explicit' ? 'Chế độ 18+ tường minh' : 'Chế độ lược cảnh'}</span>
      {current === 'adult_explicit' ? (
        <button type="button" disabled={busy} onClick={() => void setMode('romantic_fade')}>
          Chuyển sang lược cảnh
        </button>
      ) : (
        <button
          type="button"
          disabled={busy}
          onClick={() => (v.age_verified ? void setMode('adult_explicit') : setAskAge(true))}
        >
          Bật tường minh (18+)
        </button>
      )}
      {askAge && (
        <AgeGate
          onVerified={() => {
            setAskAge(false)
            void setMode('adult_explicit')
          }}
          onCancel={() => setAskAge(false)}
        />
      )}
    </div>
  )
}

export default function PlaySession({ id, example }: { id: string; example?: string }) {
  const path = 'play/' + id
  const [v, setView] = useState<View>()
  const [selected, setSelected] = useState('')
  const [target, setTarget] = useState('')
  const [channel, setChannel] = useState<Command['channel']>('room')
  const [panel, setPanel] = useState('')
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [pending, setPending] = useState<Command>()
  const [retry, setRetry] = useState<Command>()
  const [error, setError] = useState('')
  const [minutes, setMinutes] = useState(15)
  const input = useRef<HTMLTextAreaElement>(null)
  const log = useFeed(v?.id, v?.revision, !!pending)
  const busy = !!pending || v?.status === 'running'
  useEffect(() => {
    let live = true
    let timer: number
    async function refresh() {
      try {
        const view = await api<View>(path)
        if (!live) return
        setView(view)
        if (view.status === 'running') timer = window.setTimeout(refresh, 1100)
      } catch {
        if (live) setError('Không mở được phiên trong trình duyệt này.')
      }
    }
    void refresh()
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [path, v?.status === 'running'])
  if (!v)
    return (
      <div className="play-shell">
        <a href="#play">← WorldSim</a>
        <p>{error || 'Đang tải phiên…'}</p>
      </div>
    )
  const me = v.residents.find((p) => p.id === v.actor)!
  const here = v.package.places.find((p) => p.id === (me.place ?? me.destination))!
  const nearby = v.residents.filter(
    (p) =>
      me.place &&
      p.id !== me.id &&
      p.place === here.id &&
      p.zone === me.zone &&
      p.activity !== 'sleep',
  )
  const line = v.phone_call
  const contacts =
    channel === 'message' || channel === 'call' ? v.residents.filter((p) => p.id !== me.id) : nearby
  const recipient = contacts.some((p) => p.id === target) ? target : ''
  const link = me.connections.find((t) => t.target === recipient)
  const invitation = me.connections.find(
    (t) => t.friendship === 'offered' && nearby.some((p) => p.id === t.target),
  )
  const revision = v.revision
  const lastAddress = v.trace.at(-1)?.addressing as RoomAddress | undefined
  function draftQuestion(words: string) {
    setOpen(false)
    setText('"' + words + '"')
    focus()
  }
  function draftLoan(person: string, words: string, message = false) {
    setTarget(person)
    setChannel(!message && nearby.some((p) => p.id === person) ? 'whisper' : 'message')
    setOpen(false)
    setText('"' + words + '"')
    focus()
  }
  const watchingHuy =
    example === 'table' && me.zone === 'window' && here.zones?.some((z) => z.water_point)
  const atTable = nearby.some((r) => r.id === 'resident_03')
  const sawReturn = v.feed.some(
    (e) => e.source === 'resident_03' && e.kind === 'enter_zone' && e.zone === 'window',
  )
  function focus() {
    requestAnimationFrame(() => {
      const field = input.current
      if (field) {
        field.focus()
        field.setSelectionRange(1, 1)
      }
    })
  }
  function insert(mark: string) {
    const content = text === '""' || text === '**' ? '' : text
    setText(mark + content + mark)
    focus()
  }
  async function send(raw: string, previous?: Command) {
    if (busy || !raw.trim() || raw === '""' || raw === '**') return
    const cmd = previous ?? {
      text: raw,
      id: crypto.randomUUID(),
      channel: line ? ('call' as const) : channel,
      target: line?.target ?? (recipient || null),
      expected_revision: revision,
    }
    setPending(cmd)
    setError('')
    setOpen(false)
    setPanel('')
    try {
      const next = await api<View>(path + '/commands', cmd)
      setView(next)
      setRetry(undefined)
      if (line && !next.phone_call) {
        setChannel('room')
        setTarget('')
      }
      if (
        raw === text &&
        (next.revision > revision || next.status === 'done' || next.listener_choices.length)
      ) {
        setText('')
        focus()
      }
      const nextMe = next.residents.find((r) => r.id === next.actor)!
      if (
        !next.residents.some(
          (r) => r.id === target && r.place === nextMe.place && r.zone === nextMe.zone,
        ) &&
        channel !== 'message' &&
        channel !== 'call'
      )
        setTarget('')
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setRetry(undefined)
        setError('Phiên đã thay đổi. Kiểm tra lượt mới nhất trước khi gửi.')
        setView(await api<View>(path).catch(() => v))
      } else if (e instanceof ApiError && e.status < 500) {
        setRetry(undefined)
        setError('Chưa thể nhận lượt này. Hãy kiểm tra nội dung hoặc tải lại phiên.')
      } else {
        setError('Chưa nhận được xác nhận. Kiểm tra lại để tránh gửi trùng.')
        setRetry(cmd)
      }
    } finally {
      setPending(undefined)
    }
  }
  function inspect(actor: string) {
    setSelected(actor)
    setPanel('people')
  }
  const locked = busy || !!retry
  return (
    <div className="play-shell play-live">
      <div className="play-head">
        <a href="#play" className="play-brand" aria-label="Danh sách phiên">
          <ArrowLeft />
          <img src="/mark.svg" alt="" />
          <span className="play-brand-name">{v.name}</span>
        </a>
        <div className="play-clock-pill">
          <Clock size={16} />
          <b className="tabular">
            {stamp(v.elapsed)} · {v.clock.slice(0, 10).split('-').reverse().join('/')}
          </b>
          <span className="play-clock-place">
            {here.name}
            {me.zone ? ' · ' + (area(v, here.id, me.zone) ?? '') : ''}
          </span>
        </div>
        <div className="play-actor-pill">
          <Avatar id={me.id} name={me.name} size="sm" />
          <small>
            Vai {me.name} · {busy ? 'Đang xử lý…' : 'Đã lưu · ' + v.revision}
          </small>
        </div>
      </div>
      <div className="play-columns">
        {panel && (
          <button aria-label="Đóng bảng bên" className="play-mask" onClick={() => setPanel('')} />
        )}
        <aside className={'play-map ' + (panel === 'map' ? 'shown' : '')}>
          <button className="play-close" aria-label="Đóng bản đồ" onClick={() => setPanel('')}>
            <X />
          </button>
          <div className="map-heading">
            <h2>
              <MapPin /> Địa điểm
            </h2>
            <span className="pill-count">
              {v.package.places.length} · {v.residents.length} người
            </span>
          </div>
          {v.package.places.map((p) => {
            const occupants = v.residents.filter((r) => r.place === p.id)
            const active = p.id === here.id
            return (
              <div className="play-place-group" key={p.id}>
                <button
                  disabled={p.id === me.place || locked}
                  className={'play-place ' + (active ? 'here' : '')}
                  onClick={() => void send('*Tôi đi đến ' + p.name + '*')}
                >
                  <div className="play-place-head">
                    <b>{p.name}</b>
                    {occupants.length > 0 && <span className="pill-count">{occupants.length}</span>}
                  </div>
                  <small>
                    {active ? (
                      me.place ? (
                        'Đang ở đây'
                      ) : (
                        'Thử vào lại'
                      )
                    ) : (
                      <>
                        <PersonSimpleWalk />
                        {here.walk +
                          p.walk +
                          (me.zone && here.zones?.length
                            ? (v.paths[here.zones[0].id]?.length ?? 0)
                            : 0)}{' '}
                        phút
                      </>
                    )}{' '}
                    · {v.meals[p.id]} phần ăn
                    {p.zones?.length
                      ? ' · ' + p.zones.length + ' khu'
                      : v.water[p.id]
                        ? ' · ' + v.water[p.id] + ' ly nước'
                        : ''}
                  </small>
                  {occupants.length > 0 ? (
                    <div className="place-presence">
                      <div className="avatar-stack">
                        {occupants.slice(0, 5).map((r) => (
                          <Avatar key={r.id} id={r.id} name={r.name} size="sm" />
                        ))}
                        {occupants.length > 5 && (
                          <span className="avatar avatar-sm avatar-more" aria-hidden="true">
                            +{occupants.length - 5}
                          </span>
                        )}
                      </div>
                      {occupants.length <= 3 && (
                        <span className="presence-names">
                          {occupants.map((r) => r.name).join(', ')}
                        </span>
                      )}
                    </div>
                  ) : (
                    <span className="place-empty">Vắng người</span>
                  )}
                </button>
                {active && p.zones && p.zones.length > 0 && (
                  <div className="map-zone-tree" aria-label="Sơ đồ khu vực">
                    {p.zones.map((z) => {
                      const zOcc = occupants.filter((r) => r.zone === z.id)
                      const isHere = z.id === me.zone
                      const blocked = !isHere && !v.paths[z.id]
                      return (
                        <div
                          key={z.id}
                          className={
                            'map-zone-node' + (isHere ? ' here' : '') + (blocked ? ' blocked' : '')
                          }
                        >
                          <div className="map-zone-label">
                            {blocked && <LockSimple size={12} />}
                            <span>{z.name}</span>
                            {z.privacy === 'private' && (
                              <span className="privacy-tag">Riêng tư</span>
                            )}
                          </div>
                          {zOcc.length > 0 && (
                            <div className="avatar-stack">
                              {zOcc.slice(0, 4).map((r) => (
                                <Avatar key={r.id} id={r.id} name={r.name} size="sm" />
                              ))}
                              {zOcc.length > 4 && (
                                <span className="avatar avatar-sm avatar-more" aria-hidden="true">
                                  +{zOcc.length - 4}
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })}
          <div className="self-card">
            <div className="self-card-head">
              <Avatar id={me.id} name={me.name} size="md" />
              <div>
                <h3>Trong vai {me.name}</h3>
                <p className="tabular">
                  {money(me.cash)} · {me.condition}
                </p>
              </div>
            </div>
            <div className="self-stats">
              <StatRow label="Sức lực" value={me.energy} tone="jade" />
              <StatRow label="Độ đói" value={me.hunger} tone="warm" />
              <StatRow label="Căng thẳng" value={me.stress ?? 20} tone="warn" />
            </div>
            <button className="play-new" onClick={() => inspect(me.id)}>
              Xem thẻ của mình
            </button>
          </div>
          {v.setting && <p className="setting-callout">{v.setting}</p>}
        </aside>
        <div className="play-middle">
          <div className="play-location">
            <button className="loc-trigger" aria-label="Mở bản đồ" onClick={() => setPanel('map')}>
              <MapPin size={18} />
              <span>{me.place ? here.name : 'Trước cửa ' + here.name}</span>
              {me.zone && <em className="loc-zone">{area(v, here.id, me.zone)}</em>}
            </button>
            <div className="nearby-strip">
              {nearby.length ? (
                nearby.map((r) => (
                  <button key={r.id} className="nearby-chip" onClick={() => inspect(r.id)}>
                    <Avatar id={r.id} name={r.name} size="sm" />
                    {r.name}
                  </button>
                ))
              ) : (
                <small>Không có ai ở gần</small>
              )}
            </div>
            <button
              className="play-people"
              aria-label="Mở thẻ cư dân"
              onClick={() => setPanel('people')}
            >
              <UsersThree size={21} />
            </button>
          </div>
          <LocationBar key={here.id} v={v} site={here} locked={locked} send={send} />
          <div className="play-scroll" ref={log} role="log">
            <Log v={v} events={v.feed} actor={me.id} />
            <LoanBook v={v} locked={locked || !!line || !!text} send={send} draft={draftLoan} />
            {example === 'loan' &&
              !line &&
              nearby.some((p) => p.id === 'resident_03') &&
              v.trace.some((t) => t.step === 'receive_loan') &&
              v.loans.some((loan) => loan.status === 'active' && loan.lender === 'resident_01') && (
                <button
                  className="play-new play-example"
                  disabled={locked || !!text}
                  onClick={() =>
                    draftLoan(
                      'resident_03',
                      'Anh Huy ơi, nãy anh thấy chị Mai đưa em bao nhiêu tiền không?',
                    )
                  }
                >
                  Soạn câu hỏi anh Huy
                </button>
              )}
            {example === 'loan' && !line && revision < 2 && !v.loans.length && (
              <button
                className="play-new play-example"
                disabled={locked || !!text}
                onClick={() =>
                  draftLoan(
                    'resident_01',
                    revision === 0
                      ? 'Chị Mai ơi, hôm qua chị hứa cho em mượn năm triệu mà. Chị quên rồi hả?'
                      : 'Chị Mai ơi, giờ chị cho em mượn hai triệu trước được không?',
                  )
                }
              >
                {revision === 0
                  ? 'Soạn câu nhắc chuyện hôm qua'
                  : 'Soạn lời hỏi mượn 2 triệu hôm nay'}
              </button>
            )}
            {revision === 0 && (
              <div className="play-start">
                <div className="play-start-icon">
                  <Chats size={22} />
                </div>
                <span className="play-start-kicker tabular">
                  {stamp(v.elapsed)} · {here.name}
                  {me.zone ? ' · ' + (area(v, here.id, me.zone) ?? '') : ''}
                </span>
                <h2>
                  {me.name} đang ở {here.name}
                </h2>
                {v.setting && <p className="play-start-setting">{v.setting}</p>}
                <p>
                  {nearby.length
                    ? 'Trò chuyện tại đây, nhắn tin hoặc gọi điện cho người ở xa.'
                    : 'Bạn có thể đi nơi khác, đợi một lúc, gọi điện hoặc nhắn tin.'}
                </p>
                {nearby.length > 0 && (
                  <div className="play-start-people">
                    <div className="avatar-stack">
                      {nearby.slice(0, 6).map((p) => (
                        <Avatar key={p.id} id={p.id} name={p.name} size="sm" />
                      ))}
                    </div>
                    <span>
                      {nearby
                        .slice(0, 3)
                        .map((p) => p.name)
                        .join(', ')}
                      {nearby.length > 3 ? ` và ${nearby.length - 3} người khác` : ''} ở gần đây
                    </span>
                  </div>
                )}
              </div>
            )}
            {watchingHuy && !line && !sawReturn && (
              <button
                className="play-new play-example"
                disabled={locked || !!text}
                onClick={() => {
                  setChannel('room')
                  setTarget('')
                  setText(
                    atTable
                      ? '*Tôi chờ 15 phút, nếu anh Huy rời đi thì dừng.*'
                      : '*Tôi chờ 15 phút, nếu anh Huy quay lại thì dừng.*',
                  )
                  focus()
                }}
              >
                {atTable ? 'Soạn lượt chờ đến khi Huy rời bàn' : 'Soạn lượt chờ Huy quay lại'}
              </button>
            )}
            {watchingHuy && atTable && sawReturn && !line && v.trace.at(-1)?.cue === 'arrive' && (
              <button
                className="play-new play-example"
                disabled={locked || !!text}
                onClick={() => {
                  setChannel('room')
                  setTarget('resident_03')
                  setText('"Anh Huy ơi, nãy anh đi đâu vậy?"')
                  focus()
                }}
              >
                Soạn câu hỏi xem Huy vừa đi đâu
              </button>
            )}
            {example === 'date' && revision === 0 && (
              <button
                className="play-new play-example"
                disabled={locked || !!text}
                onClick={() => {
                  setTarget('resident_03')
                  setChannel('whisper')
                  setText('*Tôi rủ anh Huy ngồi chơi một lát.*')
                  focus()
                }}
              >
                Soạn lời rủ Huy ngồi chơi
              </button>
            )}
            {example === 'evening' &&
              (revision === 0 ||
                (revision === 1 && v.elapsed === 1210 && v.trace[0]?.step === 'visit')) && (
                <button
                  className="play-new play-example"
                  disabled={locked || !!text}
                  onClick={() => {
                    setText(
                      (revision === 0 ? '' : '*Tôi chờ 1430 phút.* ') +
                        '*Tôi rủ anh Huy ngồi chơi một lát.*',
                    )
                    focus()
                  }}
                >
                  {revision === 0
                    ? 'Soạn thử lời rủ Huy ngồi chơi'
                    : 'Soạn lượt chờ đến 20:00 mai rồi rủ Huy ngồi chơi'}
                </button>
              )}
            {!line &&
              example === 'rain' &&
              revision < 2 &&
              nearby.some((r) => r.id === 'resident_01') && (
                <button
                  className="play-new play-example"
                  disabled={locked || !!text}
                  onClick={() => {
                    setTarget('resident_01')
                    setChannel(revision === 0 ? 'room' : 'whisper')
                    setText(
                      revision === 0
                        ? '"Chị Mai ơi, chị có nhớ bữa hai chị em mình mắc mưa không?"'
                        : '"Hồi còn mặc đồng phục, tụi mình quên mang dù. Chị nhớ hai đứa lấy cái gì đội cho khỏi ướt tóc không?"',
                    )
                    focus()
                  }}
                >
                  {revision === 0
                    ? 'Soạn thử câu hỏi về bữa mắc mưa'
                    : 'Soạn thử lời nói nhỏ với Mai'}
                </button>
              )}
            {pending && (
              <p className="play-wait" role="status">
                {pending.text} · Đang xử lý…
              </p>
            )}
          </div>
          <div className="play-compose">
            {(error || v.reason) && (
              <div role="alert">
                {error || reasons[v.reason!] || v.reason}
                {retry && (
                  <button onClick={() => void send(retry.text, retry)}>Kiểm tra lại</button>
                )}
                {!error && v.remaining.length > 0 && (
                  <p>Chưa thực hiện · {v.remaining.join(' · ')}</p>
                )}
                {!error && !!v.listener_choices.length && (
                  <div className="play-recipients">
                    {v.listener_choices.map((person) => (
                      <button
                        key={person}
                        disabled={locked || !!text}
                        onClick={() => {
                          const words = '"' + v.remaining[0] + '"'
                          void send(words, {
                            id: crypto.randomUUID(),
                            text: words,
                            channel: 'room',
                            target: person,
                            expected_revision: v.revision,
                            continue_from: v.command_id,
                          })
                        }}
                      >
                        Tiếp tục với {who(v, person)}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
            {v.draft && !line && (
              <p className="play-draft">
                Nháp cho {who(v, v.draft_target)} · {v.draft}{' '}
                <button disabled={locked} onClick={() => void send('*Gửi bản nháp*')}>
                  Gửi bản nháp
                </button>
              </p>
            )}
            <fieldset disabled={locked}>
              {!line && <PersonalActions v={v} send={send} />}
              {v.package.intimacy_mode && v.package.intimacy_mode !== 'general' && (
                <ModeToggle v={v} onUpdate={setView} />
              )}
              {line && v.unspoken && (
                <div className="play-invite play-unsaid">
                  <span>
                    Chưa nói với {who(v, line.target)} · “{v.unspoken}”
                  </span>
                  <button
                    onClick={() => {
                      const words = v.unspoken!
                      void send(words.includes('"') ? '“' + words + '”' : '"' + words + '"')
                    }}
                  >
                    Nói câu này
                  </button>
                  <button onClick={() => void send('*Tôi bỏ câu chưa nói.*')}>Bỏ câu này</button>
                </div>
              )}
              {line && (
                <div className={'play-call' + (line.speaker ? ' on-speaker' : '')}>
                  <div>
                    <Phone size={20} weight="fill" />
                    <div>
                      <b>
                        {line.phase === 'ringing' ? 'Cuộc gọi đến từ ' : 'Đang gọi '}
                        {who(v, line.target)}
                      </b>
                      <small>
                        {line.phase === 'ringing'
                          ? 'Đổ chuông tới ' + stamp(line.expires_at)
                          : (line.speaker ? 'Loa ngoài' : 'Loa trong') +
                            ' · ' +
                            (v.elapsed - line.started_at) +
                            ' phút'}
                      </small>
                    </div>
                  </div>
                  <div>
                    {line.phase === 'ringing' ? (
                      <>
                        <button onClick={() => void send('*Tôi bắt máy.*')}>Bắt máy</button>
                        <button
                          className="stop"
                          onClick={() => void send('*Tôi từ chối cuộc gọi.*')}
                        >
                          Từ chối
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          aria-pressed={line.speaker}
                          onClick={() =>
                            void send(
                              line.speaker ? '*Tôi tắt loa ngoài.*' : '*Tôi bật loa ngoài.*',
                            )
                          }
                        >
                          {line.speaker ? <SpeakerSlash size={17} /> : <SpeakerHigh size={17} />}
                          {line.speaker ? 'Tắt loa ngoài' : 'Bật loa ngoài'}
                        </button>
                        <button className="stop" onClick={() => void send('*Tôi cúp máy.*')}>
                          <PhoneDisconnect size={17} />
                          Cúp máy
                        </button>
                      </>
                    )}
                  </div>
                  {line.phase === 'connected' && nearby.length > 0 && (
                    <small>
                      Người ở gần có thể nghe {line.speaker ? 'cả hai đầu dây.' : 'bạn nói.'}
                    </small>
                  )}
                </div>
              )}
              {!line && invitation && (
                <div className="play-invite">
                  <span>{who(v, invitation.target)} ngỏ ý làm bạn.</span>
                  <button
                    onClick={() =>
                      void send('*Tôi nhận lời làm bạn với ' + who(v, invitation.target) + '.*')
                    }
                  >
                    Nhận lời
                  </button>
                  <button
                    onClick={() =>
                      void send('*Tôi từ chối lời kết bạn của ' + who(v, invitation.target) + '.*')
                    }
                  >
                    Từ chối
                  </button>
                </div>
              )}
              {!line && (
                <div className="play-tools">
                  <select
                    aria-label="Kênh"
                    value={channel}
                    onChange={(e) => setChannel(e.target.value as Command['channel'])}
                  >
                    <option value="room">Nói trực tiếp</option>
                    <option value="whisper">Nói nhỏ</option>
                    <option value="message">Nhắn tin</option>
                    <option value="call">Gọi điện</option>
                  </select>
                  <select
                    aria-label="Người nghe"
                    value={recipient}
                    onChange={(e) => setTarget(e.target.value)}
                  >
                    <option value="">{channel === 'room' ? 'Mọi người' : 'Chọn người'}</option>
                    {contacts.map((p) => (
                      <option value={p.id} key={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </select>
                  {channel === 'call' ? (
                    <button
                      className="play-dial"
                      disabled={!recipient}
                      onClick={() => void send('*Tôi gọi điện cho ' + who(v, recipient) + '.*')}
                    >
                      <Phone size={15} weight="fill" /> Gọi
                    </button>
                  ) : (
                    <button aria-expanded={open} onClick={() => setOpen(!open)}>
                      {open ? 'Đóng' : 'Thao tác'}
                    </button>
                  )}
                </div>
              )}
              {open && !line && channel !== 'call' && (
                <div className="play-actions">
                  {recipient && (
                    <AddressDraft
                      key={recipient + channel}
                      v={v}
                      person={recipient}
                      channel={channel ?? 'room'}
                      locked={locked || !!text}
                      draft={draftQuestion}
                    />
                  )}
                  {channel === 'room' && !recipient && nearby.length >= 2 && (
                    <div>
                      {lastAddress?.members &&
                        lastAddress.edge === 'finish' &&
                        v.trace.at(-1)?.decision === 'reply' && (
                          <button
                            disabled={locked || !!text}
                            onClick={() => draftQuestion('Còn giờ vô ca thì sao?')}
                          >
                            Hỏi tiếp giờ vô ca
                          </button>
                        )}
                      <button
                        disabled={locked || !!text}
                        onClick={() =>
                          draftQuestion('Mọi người ơi, bữa nay mỗi người mấy giờ tan ca?')
                        }
                      >
                        Soạn câu hỏi cả nhóm
                      </button>
                      <button
                        disabled={locked || !!text}
                        onClick={() =>
                          draftQuestion('Mọi người ơi, dạo này mỗi người đang tính làm gì vậy?')
                        }
                      >
                        Hỏi về dự định
                      </button>
                    </div>
                  )}
                  {link && (
                    <LoanDraft
                      key={recipient}
                      v={v}
                      contact={link}
                      message={channel === 'message'}
                      locked={locked || !!text}
                      draft={draftLoan}
                    />
                  )}
                  <div>
                    <input
                      type="number"
                      min="1"
                      max="1440"
                      aria-label="Số phút"
                      value={minutes || ''}
                      onChange={(e) => setMinutes(+e.target.value)}
                    />{' '}
                    phút
                    {['Chờ', 'Nghỉ', 'Ngủ'].map((a) => (
                      <button
                        key={a}
                        onClick={() =>
                          void send('*Tôi ' + a.toLowerCase() + ' ' + minutes + ' phút*')
                        }
                      >
                        {a}
                      </button>
                    ))}
                  </div>
                  <div>
                    <button onClick={() => void send('*Tôi ăn cơm*')}>
                      <BowlFood />
                      Ăn cơm · {money(v.package.meal_price)}
                    </button>
                    {recipient && channel !== 'message' && (
                      <button
                        onClick={() => void send('*Tôi mời ' + who(v, recipient) + ' ăn cơm*')}
                      >
                        Mời {who(v, recipient)} ăn
                      </button>
                    )}
                    <button onClick={() => void send('*Tôi làm việc hết ca*')}>
                      <Briefcase />
                      Làm hết ca
                    </button>
                    <button onClick={() => void send('*Tôi nghỉ 30 phút*')}>
                      <Moon />
                      Nghỉ 30 phút
                    </button>
                  </div>
                  <div>
                    {me.zone ? (
                      <small>Mở mục Trên bàn để dùng đồ vật ở đây.</small>
                    ) : (
                      <ObjectActions v={v} send={send} />
                    )}
                    {recipient && channel === 'message' && (
                      <button
                        onClick={() => {
                          setText('*Tôi soạn nháp cho ' + who(v, recipient) + '* ""')
                          requestAnimationFrame(() => {
                            const field = input.current
                            if (field) {
                              field.focus()
                              field.setSelectionRange(
                                field.value.length - 1,
                                field.value.length - 1,
                              )
                            }
                          })
                        }}
                      >
                        Soạn nháp
                      </button>
                    )}
                  </div>
                  {recipient && channel !== 'message' && (
                    <div>
                      <button
                        onClick={() =>
                          void send('*Tôi rủ ' + who(v, recipient) + ' ngồi chơi một lát.*')
                        }
                      >
                        Rủ {who(v, recipient)} ngồi chơi · 10 phút
                      </button>
                      {link?.friendship === 'accepted' ? (
                        <button
                          onClick={() =>
                            setText('*Tôi dừng tình bạn với ' + who(v, recipient) + '.*')
                          }
                        >
                          Soạn lời dừng tình bạn
                        </button>
                      ) : (
                        link?.friendship !== 'offered' &&
                        !['family', 'friend'].includes(link?.kind ?? '') && (
                          <button
                            onClick={() =>
                              void send('*Tôi ngỏ ý làm bạn với ' + who(v, recipient) + '.*')
                            }
                          >
                            Ngỏ lời làm bạn
                          </button>
                        )
                      )}
                      {link?.courtship?.status === 'dating' ? (
                        <>
                          {!v.hand_request && (
                            <button
                              onClick={() =>
                                void send('*Tôi xin phép nắm tay ' + who(v, recipient) + '.*')
                              }
                            >
                              Hỏi nắm tay
                            </button>
                          )}
                          <button
                            disabled={!!text}
                            onClick={() => {
                              setText('*Tôi chia tay với ' + who(v, recipient) + '.*')
                              setOpen(false)
                              focus()
                            }}
                          >
                            Soạn lời chia tay
                          </button>
                        </>
                      ) : (
                        link?.kind !== 'family' &&
                        link?.courtship?.status !== 'invited' &&
                        (!link?.courtship ||
                          link.courtship.changed_by === me.id ||
                          link.courtship.status === 'expired') && (
                          <button
                            onClick={() =>
                              void send('*Tôi ngỏ lời hẹn hò với ' + who(v, recipient) + '.*')
                            }
                          >
                            Ngỏ lời hẹn hò
                          </button>
                        )
                      )}
                    </div>
                  )}
                  <small>Có thể ghép nhiều bước. Ví dụ *Tôi nhìn quanh* “Chào mọi người!”</small>
                </div>
              )}
              <div className="composer-dock">
                <div className="play-input">
                  <textarea
                    aria-label="Lượt nhập vai"
                    maxLength={2000}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                        e.preventDefault()
                        void send(text)
                      }
                    }}
                    placeholder={
                      line?.phase === 'connected'
                        ? '"Nói qua điện thoại" hoặc *cúp máy*'
                        : '"Lời nói" hoặc *hành động*'
                    }
                  />
                  <button
                    aria-label="Thực hiện lượt"
                    className="play-go"
                    disabled={!text.trim() || text === '""' || text === '**'}
                    onClick={() => void send(text)}
                  >
                    <ArrowUp weight="bold" size={20} />
                  </button>
                </div>
                <div className="play-mark">
                  <button onClick={() => insert('"')}>“Lời nói”</button>
                  <button onClick={() => insert('*')}>*Hành động*</button>
                  <button onClick={() => void send('*Tôi chờ 15 phút*')}>Chờ 15 phút</button>
                </div>
              </div>
            </fieldset>
          </div>
        </div>
        <aside className={'play-inspect ' + (panel === 'people' ? 'shown' : '')}>
          <button className="play-close" aria-label="Đóng thẻ" onClick={() => setPanel('')}>
            <X />
          </button>
          <Inspector
            v={v}
            selected={selected || nearby[0]?.id || me.id}
            select={setSelected}
            nearbyIds={nearby.map((p) => p.id)}
          />
        </aside>
      </div>
    </div>
  )
}
