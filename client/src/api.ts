import type { components } from './schema'

type Schema = components['schemas']
export type Chat = Schema['Chat']
export type History = Schema['History']
export type Message = Schema['Message']
export type Profile = Schema['Profile']
export type Snapshot = Schema['Snapshot']
export type Trace = Schema['Trace']
export type Command = Schema['Command']
export type Receipt = Schema['Receipt']

export class ApiError extends Error {
  constructor(
    public status: number,
    code: string,
  ) {
    super(code)
  }
}

export async function api<T>(path: string, payload?: object): Promise<T> {
  const response = await fetch(
    '/api/' + path,
    payload
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        }
      : {},
  )
  if (!response.ok) {
    const data = await response.json().catch(() => ({}))
    throw new ApiError(
      response.status,
      typeof data.detail === 'string' ? data.detail : 'request_error',
    )
  }
  return response.json()
}

const errors: Record<string, string> = {
  unknown_profile: 'Cấu hình này không còn khả dụng. Tải lại để chọn model.',
  unsupported_reasoning: 'Model này không hỗ trợ cấu hình suy luận đã chọn.',
  stale_revision: 'Cuộc trò chuyện vừa thay đổi. Hãy xem lại trước khi gửi.',
  turn_active: 'Một lượt khác đang chạy trong cuộc trò chuyện này.',
  user_cancelled: 'Bạn đã dừng lượt này.',
  service_restart: 'Máy chủ đã khởi động lại trong khi viết.',
  timeout: 'Model chưa trả lời kịp.',
  missing_key: 'Máy chủ chưa được cấu hình khóa inference.',
  upstream_disconnected: 'Mất kết nối với máy chủ inference.',
  empty_answer: 'Model không trả về văn bản.',
  length: 'Model đã hết giới hạn token trước khi hoàn tất.',
  inference_http_401: 'Máy chủ inference từ chối khóa truy cập.',
  inference_http_403: 'Máy chủ inference từ chối truy cập.',
  session_required: 'Phiên đã hết hạn. Tải lại trang để tạo phiên mới.',
  not_found: 'Không tìm thấy cuộc trò chuyện trong phiên này.',
}
export const issue = (code?: string | null) =>
  errors[code ?? ''] ?? 'Không thể hoàn tất yêu cầu. Vui lòng thử lại.'
export const time = (at: string) =>
  new Date(at).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' })
export const stages = [
  'Nhận tin nhắn',
  'Chuẩn bị ngữ cảnh',
  'Chọn model',
  'Sinh câu trả lời',
  'Kiểm tra',
  'Lưu lịch sử',
]
