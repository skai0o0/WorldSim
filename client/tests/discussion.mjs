import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1410, height: 910 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push([r.url(), r.status()])
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = page.getByLabel('Lượt nhập vai', { exact: true })
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/discussion-' + name + '.png', import.meta.url)),
  })
const finish = { resident_03: '3 giờ chiều', resident_01: '7 giờ tối', resident_04: '8 giờ tối' }
const start = { resident_03: '8 giờ sáng', resident_01: '12 giờ trưa', resident_04: '8 giờ sáng' }
const replies = (v) =>
  v.feed.filter((e) => e.at === v.elapsed - 1 && e.kind === 'room' && e.source !== v.actor)
async function send(raw) {
  if (raw) await field.fill(raw)
  const text = await field.inputValue()
  const next = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 140000 },
  )
  await button('Thực hiện lượt').click()
  const v = await (await next).json()
  const t = v.trace.at(-1)
  console.log(
    text,
    v.reason || t?.addressing?.basis,
    t?.calls?.length ?? 0,
    'calls',
    t ? replies(v).map((e) => [e.second, e.source, e.text]) : [],
  )
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
async function draft(name, raw) {
  await button('Thao tác').click()
  await button(name).click()
  assert.equal(await field.inputValue(), raw)
  return await send()
}
function check(v, basis, times) {
  assert.equal(v.status, 'done', v.reason)
  const t = v.trace[0]
  assert.equal(t.addressing.basis, basis)
  assert.deepEqual(t.addressing.members.toSorted(), Object.keys(times).toSorted())
  assert.equal(t.at - t.started_at, 1)
  assert.ok(t.calls.every((c) => Object.hasOwn(times, c.resident)))
  const said = replies(v)
  assert.ok(said.length > 0)
  assert.deepEqual(
    said.map((e) => e.source),
    t.bids.filter((b) => b.basis === 'reply').map((b) => b.id),
  )
  let last = 0
  for (const e of said) {
    const bid = t.bids.find((b) => b.id === e.source)
    assert.equal(bid.second, e.second)
    assert.ok(e.second > last && e.second < 60)
    last = e.second
    const decision = t.considered.find((p) => p.speaker === e.source)
    if (decision.move === 'reply') {
      assert.equal(decision.resolution, 'schedule')
      assert.ok(e.text.includes(times[e.source]))
    }
  }
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await button('Vào vai Vy').click()
  const q = await draft('Soạn câu hỏi cả nhóm', '"Mọi người ơi, bữa nay mỗi người mấy giờ tan ca?"')
  check(q, 'group', finish)
  assert.equal(q.elapsed, 726)
  await page.reload()
  await field.waitFor()
  await button('Luồng xử lý').click()
  await page.getByText('Hỏi cả nhóm', { exact: true }).waitFor()
  await shot('desktop')
  const next = await draft('Hỏi tiếp giờ vô ca', '"Còn giờ vô ca thì sao?"')
  check(next, 'group_followup', start)
  assert.equal(next.trace[0].addressing.prior_at, 725)
  const plans = await send('"Anh Huy với chị Mai ơi, dạo này hai người đang tính làm gì?"')
  assert.equal(plans.status, 'done', plans.reason)
  assert.equal(plans.trace[0].addressing.basis, 'named_group')
  assert.deepEqual(plans.trace[0].addressing.members, ['resident_03', 'resident_01'])
  assert.ok(plans.trace[0].audience.includes('resident_04'))
  assert.ok(replies(plans).every((e) => e.source !== 'resident_04'))
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await field.waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await shot('phone')
  const shared = await send('"Mọi người ơi, trên bàn còn mấy ly nước?"')
  assert.equal(shared.trace[0].addressing.mode, 'one')
  assert.ok(shared.trace[0].considered.filter((c) => c.resolution === 'table').length <= 1)
  assert.equal(shared.status, 'done', shared.reason)
  const blocked = await send('"Chị Mai với cô Sáu ơi, hai người mấy giờ tan ca?"')
  assert.equal(blocked.reason, 'out_of_range')
  assert.equal(blocked.revision, shared.revision)
  assert.deepEqual(blocked.feed, shared.feed)
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
