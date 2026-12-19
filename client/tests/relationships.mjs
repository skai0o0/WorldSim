import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1380, height: 900 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
page.setDefaultTimeout(14000)
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/social-' + name + '.png', import.meta.url)),
  })
const relation = (v, from, to) =>
  v.residents.find((r) => r.id === from).connections.find((c) => c.target === to)
async function act(text, trigger) {
  const saved = page.waitForResponse(
    (r) => r.url().endsWith('/commands') && r.request().method() === 'POST',
    { timeout: 95000 },
  )
  if (text) await field('Lượt nhập vai').fill(text)
  await (trigger ?? button('Thực hiện lượt')).click()
  const v = await (await saved).json()
  assert.equal(v.status, 'done', JSON.stringify([v.reason, v.trace.at(-1)]))
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
async function visit() {
  await field('Người nghe').selectOption('resident_03')
  await button('Thao tác').click()
  return act('', button('Rủ Huy ngồi chơi · 10 phút'))
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await page.getByRole('combobox', { name: 'Nơi bắt đầu' }).selectOption('rooms')
  await field('Giờ vào vai').fill('20:00')
  await page.getByText('Tính cách và quan hệ', { exact: true }).click()
  await page.getByRole('combobox', { name: 'Cư dân tự quyết' }).selectOption('resident_03')
  await field('Chủ động').fill('62')
  await field('Gần gũi tối thiểu').fill('44')
  await field('Số ngày có dịp gần nhau').fill('2')
  await button('Vào vai Vy').click()
  const first = await visit()
  const a = first.actor,
    b = 'resident_03'
  assert.equal(relation(first, b, a).closeness, 42)
  assert.equal(relation(first, a, b).closeness, 40)
  assert.equal(first.elapsed, 1210)
  assert.equal(first.residents.find((r) => r.id === b).development.traits.initiative, 62)
  await act('*Tôi nghỉ 1430 phút.*')
  const second = await visit()
  assert.equal(relation(second, a, b).friendship, 'offered')
  assert.equal(second.trace[0].calls.length, 0)
  await page.reload()
  await button('Nhận lời').waitFor()
  await button('Quan hệ').click()
  await field('Xem cư dân').selectOption(b)
  await button('Huy → Vy').click()
  await button('Vy → Huy').waitFor()
  await shot('invite')
  const accepted = await act('', button('Nhận lời'))
  assert.equal(relation(accepted, a, b).friendship, 'accepted')
  assert.equal(relation(accepted, b, a).kind, 'colleague')
  assert.equal(relation(accepted, b, a).attraction, null)
  const chat = await act('*Tôi nói nhỏ với anh Huy.* "Mai anh có làm ở quán không?"')
  const trace = chat.trace.at(-1)
  assert.ok(trace.calls[0].reported_model)
  console.log('Speech after acceptance', trace.decision, trace.calls[0].reported_model)
  const later = await act('*Tôi nghỉ 24 giờ.* '.repeat(5).trim())
  assert.equal(later.residents.find((r) => r.id === b).development.history.length, 6)
  assert.ok(
    later.residents
      .filter((r) => r.id !== a)
      .some((r) => r.connections.some((t) => t.target !== a && t.friendship === 'accepted')),
  )
  assert.equal(later.residents.find((r) => r.id === a).development, null)
  await field('Xem cư dân').selectOption(b)
  await shot('network')
  await button('Thẻ').click()
  await page.getByText('Thay đổi qua từng ngày', { exact: true }).click()
  await page.getByText(/Ngày 6 · Hệ số/).waitFor()
  await shot('growth')
  await page.setViewportSize({ width: 390, height: 844 })
  await button('Mở thẻ cư dân').click()
  await button('Quan hệ').click()
  await button('Huy → Vy').waitFor()
  await shot('mobile')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await button('Đóng thẻ').click()
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await button('Chơi ngay · Sau giờ tan ca').click()
  await button('Soạn thử lời rủ Huy ngồi chơi').click()
  assert.match(await field('Lượt nhập vai').inputValue(), /rủ anh Huy/)
  const night = await act('')
  assert.equal(night.elapsed, 1210)
  await button('Soạn lượt chờ đến 20:00 mai rồi rủ Huy ngồi chơi').click()
  const next = await act('')
  assert.equal(next.elapsed, 2650)
  assert.equal(relation(next, b, a).friendship, 'offered')
  await shot('evening')
  const refused = await act('', button('Từ chối'))
  assert.equal(relation(refused, b, a).friendship, 'declined')
  assert.equal(relation(refused, b, a).closeness, 41)
  assert.deepEqual(errors, [])
  console.log(
    'Seven days, initiative, participant choice, independent friendships, growth, recovery and mobile passed.',
  )
} finally {
  await browser.close()
}
