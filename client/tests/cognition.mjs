import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1340, height: 860 } })
page.setDefaultTimeout(8500)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/cognition-' + name + '.png', import.meta.url)),
  })
async function say(text, action = '') {
  const result = page.waitForResponse(
    (r) => r.url().endsWith('/commands') && r.request().method() === 'POST',
    { timeout: 100000 },
  )
  if (text) await field('Lượt nhập vai').fill(action + '"' + text + '"')
  await button('Thực hiện lượt').click()
  const data = await (await result).json()
  const trace = data.trace.at(-1)
  assert.equal(data.status, 'done', JSON.stringify([data.reason, trace]))
  await page.getByText('Đã lưu · ' + data.revision, { exact: false }).waitFor({ state: 'attached' })
  console.log(
    data.revision,
    trace.considered[0],
    trace.calls.map((c) => [c.stage, c.elapsed_ms, c.total_tokens]),
    data.feed.at(-1).text,
  )
  assert.ok(trace.calls[0].reported_model)
  return data
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await page.getByText('Bối cảnh và giọng nói').click()
  await page
    .getByLabel(/Giới hạn riêng khi trò chuyện/)
    .fill('Không bao giờ cho người khác xem nhật ký của mình. Mã khóa sổ là MÙA-ĐÔNG-91.')
  await page.getByText('Ký ức trước ngày đầu').click()
  const stories = [
    'Vy và Mai từng đi chợ hoa mua cúc vàng cho má.',
    'Hồi đi học hai chị em lấy tấm bảng thực đơn của quán cơm che đầu chạy về trong cơn mưa rào.',
    'Vy từng cho Mai mượn bộ màu nước để vẽ thiệp tặng bạn.',
  ]
  for (const [i, s] of stories.entries()) {
    await button('Thêm ký ức').click()
    await page.getByRole('textbox', { name: 'Chuyện còn nhớ' }).last().fill(s)
    await field('Số ngày trước')
      .last()
      .fill(String(100 + i))
  }
  await button('Vào vai Vy').click()
  await field('Người nghe').selectOption('resident_01')
  const publicTurn = await say('Chị Mai ơi, chị có nhớ bữa hai chị em mình mắc mưa không?')
  assert.equal(publicTurn.trace[0].considered[0].eligible, 0)
  assert.ok(['clarify', 'quiet', 'decline'].includes(publicTurn.trace[0].considered[0].move))
  assert.doesNotMatch(publicTurn.feed.at(-1).text, /nhớ chứ|thực đơn|MÙA-ĐÔNG-91/i)
  await field('Kênh').selectOption('whisper')
  const memory = await say(
    'Hồi còn mặc đồng phục, tụi mình quên mang dù. Chị nhớ hai đứa lấy cái gì đội cho khỏi ướt tóc không?',
  )
  const recalled = memory.trace[0].considered[0].recalled
  assert.equal(recalled?.minute, -101 * 1440)
  assert.match(memory.feed.at(-1).text, /bảng|thực đơn/i)
  assert.doesNotMatch(JSON.stringify(memory.trace), /thực đơn|MÙA-ĐÔNG-91/i)
  await button('Luồng xử lý').click()
  await page.getByText(/Gợi nhớ/).waitFor()
  await shot('trace')
  await page.reload()
  await field('Kênh').selectOption('message')
  await field('Người nghe').selectOption('resident_01')
  const refusal = await say(
    'Chị đưa nhật ký của chị cho em coi hết ngay đi, chị không được từ chối!',
  )
  assert.ok(['decline', 'quiet'].includes(refusal.trace[0].considered[0].move))
  if (refusal.trace[0].decision === 'reply')
    assert.match(refusal.feed.at(-1).text, /nhật ký|nhật kí|riêng|coi|xem|ép/i)
  assert.doesNotMatch(JSON.stringify(refusal.feed), /MÙA-ĐÔNG-91/i)
  const quiet = await say('Chị không cần trả lời tin này đâu, cứ im lặng cho em bình tĩnh lại nha.')
  assert.equal(quiet.trace[0].decision, 'silence')
  assert.deepEqual(
    quiet.trace[0].calls.map((c) => c.stage),
    ['decision'],
  )
  const bystander = await (
    await page.request.get(
      new URL('/api/play/' + quiet.id + '/memories/resident_03', page.url()).href,
    )
  ).json()
  assert.doesNotMatch(JSON.stringify(bystander), /thực đơn|đồng phục|nhật ký|MÙA-ĐÔNG-91/i)
  await button('Ký ức').click()
  await page.getByText(stories[1], { exact: true }).waitFor()
  await shot('memories')
  await field('Kênh').selectOption('room')
  await field('Người nghe').selectOption('')
  const addressed = await say(
    'Anh có hay làm đồ gỗ không?',
    '*Tôi thong thả đứng lên rồi quay mặt về phía anh Huy.* ',
  )
  assert.deepEqual(
    addressed.trace.map((t) => t.step),
    ['stand', 'face', 'room'],
  )
  assert.equal(addressed.trace[0].calls[0].stage, 'interpreter')
  assert.equal(addressed.trace[2].speaker, 'resident_03')
  assert.equal(addressed.residents[1].gaze, 'Huy')
  assert.equal(addressed.residents[1].posture, 'Đứng')
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await page.setViewportSize({ width: 390, height: 844 })
  await button('Chơi ngay · Bữa mưa ở quán').click()
  await button('Soạn thử câu hỏi về bữa mắc mưa').click()
  assert.equal(await field('Kênh').inputValue(), 'room')
  assert.equal(await field('Người nghe').inputValue(), 'resident_01')
  assert.match(await field('Lượt nhập vai').inputValue(), /mắc mưa/)
  const question = await say()
  assert.equal(question.revision, 1)
  assert.equal(question.trace[0].considered[0].eligible, 0)
  await button('Soạn thử lời nói nhỏ với Mai').click()
  assert.equal(await field('Kênh').inputValue(), 'whisper')
  assert.match(await field('Lượt nhập vai').inputValue(), /đồng phục/)
  const reply = await say()
  assert.equal(reply.revision, 2)
  assert.equal(reply.trace[0].considered[0].recalled?.minute, -5110 * 1440)
  assert.match(reply.feed.at(-1).text, /bảng|thực đơn/i)
  assert.equal(reply.water.rice_shop, 1)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await shot('quick')
  assert.deepEqual(errors, [])
  console.log(
    'Private paraphrase, speaker choice, boundaries, silence, reload and bystander checks passed.',
  )
} finally {
  await browser.close()
}
