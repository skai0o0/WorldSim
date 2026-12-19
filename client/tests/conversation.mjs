import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1410, height: 910 } })
page.setDefaultTimeout(16000)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push([r.url(), r.status()])
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/turn-' + name + '.png', import.meta.url)),
  })
const huy = 'resident_03',
  mai = 'resident_01'
async function send(raw, action = 'Thực hiện lượt') {
  if (raw) await field('Lượt nhập vai').fill(raw)
  const response = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 100000 },
  )
  await button(action).click()
  const v = await (await response).json()
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  const t = v.trace.at(-1)
  console.log(raw || action, t?.speaker || v.reason, t?.addressing?.basis, v.feed.at(-1)?.text)
  return v
}
async function ask(text, speaker, answer, basis) {
  const v = await send('"' + text + '"')
  assert.equal(v.status, 'done', v.reason)
  const t = v.trace[0]
  assert.equal(t.speaker, speaker)
  assert.equal(t.addressing.basis, basis)
  assert.equal(v.feed.at(-2).text, text)
  assert.equal(v.feed.at(-1).source, speaker)
  assert.equal(t.decision, 'reply')
  if (answer) {
    assert.equal(t.considered[0].resolution, 'schedule')
    assert.match(v.feed.at(-1).text, answer)
  }
  return v
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await button('Vào vai Vy').click()
  await ask('Anh Huy ơi, bữa nay anh mấy giờ tan ca?', huy, /3 giờ chiều/, 'name')
  await page.reload()
  const next = await ask('Còn chị Mai thì sao?', mai, /7 giờ tối/, 'name')
  assert.equal(next.trace[0].addressing.question, 1)
  await ask('Vậy mấy giờ vô ca?', mai, /12 giờ trưa/, 'recent')
  const again = await ask('Còn anh Huy?', huy, /8 giờ sáng/, 'name')
  assert.equal(again.trace[0].addressing.question, 3)
  await button('Luồng xử lý').click()
  await page.getByText(/Đã nghe câu hỏi lúc/).waitFor()
  await shot('shared')
  await ask('Anh ơi, hôm nay anh làm tới mấy giờ?', huy, /3 giờ chiều/, 'address')
  const pause = await send(
    '*Tôi đứng lên.* "Chị ơi, hôm nay chị làm tới mấy giờ?" *Tôi ngồi xuống.*',
  )
  assert.equal(pause.reason, 'listener_needed')
  assert.equal(pause.revision, 6)
  assert.equal(pause.listener_choices.length, 2)
  assert.equal(pause.remaining.length, 2)
  assert.equal(pause.trace[0].calls.length, 0)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await button('Tiếp tục với Mai').waitFor()
  await button('Tiếp tục với Chị Lan').waitFor()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await shot('choices')
  const resumed = await send(null, 'Tiếp tục với Chị Lan')
  assert.deepEqual(
    resumed.trace.map((t) => t.step),
    ['room', 'sit'],
  )
  assert.equal(resumed.trace[0].addressing.basis, 'confirmed')
  assert.equal(resumed.revision, 8)
  assert.equal(resumed.elapsed, pause.elapsed + 1)
  assert.match(resumed.feed.at(-2).text, /8 giờ tối/)
  assert.equal(
    resumed.feed.filter((e) => e.text === 'Chị ơi, hôm nay chị làm tới mấy giờ?').length,
    1,
  )
  await shot('resumed')
  await page.setViewportSize({ width: 1410, height: 910 })
  await page.reload()
  await ask('Anh Huy ơi, dạo này anh đang tính làm gì?', huy, null, 'name')
  const topics = await ask('Còn chị Mai thì sao?', mai, null, 'name')
  assert.equal(topics.trace[0].addressing.question, 9)
  assert.doesNotMatch(topics.feed.at(-1).text, /kệ gỗ/i)
  await shot('topics')
  await field('Người nghe').selectOption(huy)
  await field('Kênh').selectOption('whisper')
  const privateTurn = await send('"Anh còn giữ tấm vé màu tím đó không?"')
  await page.reload()
  const unknown = await send('"Còn chị Mai thì sao?"')
  assert.equal(unknown.status, 'done', unknown.reason)
  assert.equal(unknown.trace[0].speaker, mai)
  assert.equal(unknown.trace[0].addressing.heard_at, undefined)
  assert.ok(['quiet', 'clarify', 'decline'].includes(unknown.trace[0].considered[0].move))
  assert.doesNotMatch(unknown.feed.at(-1).text, /tấm vé|màu tím/)
  const memories = await page.request.get(
    new URL('/api/play/' + privateTurn.id + '/memories/' + mai, page.url()).href,
  )
  assert.doesNotMatch(JSON.stringify(await memories.json()), /tấm vé|màu tím/)
  assert.deepEqual(errors, [])
  console.log('Room questions, separate goals, limited hearing and resumed audience passed.')
} catch (e) {
  await shot('error')
  throw e
} finally {
  await browser.close()
}
