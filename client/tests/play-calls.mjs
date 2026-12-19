import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1390, height: 876 } })
page.setDefaultTimeout(14000)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const shot = (kind) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/voice-' + kind + '.png', import.meta.url)),
  })
const mai = 'resident_01',
  huy = 'resident_03'
async function open(clock, place) {
  await page.goto('http://127.0.0.1:8781/')
  await page.getByRole('combobox', { name: 'Nơi bắt đầu' }).selectOption(place)
  await field('Giờ vào vai').fill(clock)
  await button('Vào vai Vy').click()
  await field('Kênh').selectOption('call')
  await field('Người nghe').selectOption(mai)
}
async function run(name, raw, reason = null) {
  if (raw) await field('Lượt nhập vai').fill(raw)
  const ready = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 100000 },
  )
  await button(name || 'Thực hiện lượt').click()
  const v = await (await ready).json()
  assert.equal(v.reason, reason, JSON.stringify([v.reason, v.trace?.at(-1)]))
  assert.equal(v.status, reason ? 'paused' : 'done')
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
async function memories(v, person) {
  const r = await page.request.get(
    new URL('/api/play/' + v.id + '/memories/' + person, page.url()).href,
  )
  return r.json()
}

try {
  await open('11:40', 'rice_shop')
  const start = await run('Gọi')
  assert.equal(start.elapsed, 701)
  assert.equal(start.phone_call.target, mai)
  await page.reload()
  await button('Bật loa ngoài').waitFor()
  const privateTurn = await run(null, '"Chị Mai ơi, trưa nay mấy giờ chị vô ca?"')
  const privateLine = privateTurn.feed.at(-1)
  assert.equal(privateLine.kind, 'call')
  assert.equal(privateLine.source, mai)
  assert.match(privateLine.text, /12 giờ trưa/)
  assert.ok(privateTurn.trace[0].checks.includes('schedule'))
  assert.ok(privateTurn.trace[0].calls.at(-1).reported_model)
  assert.ok(!(await memories(privateTurn, huy)).some((e) => e.text === privateLine.text))
  console.log('Handset', privateTurn.trace[0].calls.at(-1).reported_model, privateLine.text)
  const speaker = await run('Bật loa ngoài')
  assert.equal(speaker.phone_call.speaker, true)
  await page.reload()
  await button('Tắt loa ngoài').waitFor()
  const publicTurn = await run(null, '"Chị nghe rõ tiếng em không?"')
  const publicLine = publicTurn.feed.at(-1)
  assert.equal(publicLine.source, mai)
  assert.equal(publicTurn.trace[0].hearing.length, 2)
  assert.ok(publicTurn.trace[0].hearing[1].playback.includes(huy))
  const heard = await memories(publicTurn, huy)
  assert.ok(
    heard.some(
      (e) =>
        e.kind === 'speaker_voice' && e.source === '' && e.text === publicLine.text && !e.target,
    ),
  )
  assert.equal(heard.filter((e) => e.kind === 'phone_side').length, 2)
  assert.ok(heard.every((e) => e.kind !== 'call'))
  console.log('Speaker', publicLine.text)
  await button('Luồng xử lý').click()
  await page
    .getByText(/Nghe qua loa ·/)
    .first()
    .waitFor()
  await shot('desktop')
  await run('Tắt loa ngoài')
  const stop = await run(null, '*Tôi chờ 10 phút.* "Chưa nói câu này."', 'call_ended')
  assert.equal(stop.elapsed, 708)
  assert.equal(stop.phone_call, null)
  assert.deepEqual(stop.remaining, ['Chưa nói câu này.'])
  await open('11:49', 'market')
  const missed = await run(null, '*Tôi gọi cho chị Mai.* “Chị có ghé chợ không?”', 'unanswered')
  assert.equal(missed.phone_call, null)
  const ringing = await run('Chờ 15 phút', undefined, 'incoming_call')
  assert.equal(ringing.elapsed, 720)
  assert.equal(ringing.phone_call.phase, 'ringing')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await button('Bắt máy').waitFor()
  await shot('incoming')
  const active = await run('Bắt máy')
  assert.equal(active.phone_call.phase, 'connected')
  assert.equal(active.phone_call.speaker, false)
  assert.equal(active.unspoken, 'Chị có ghé chợ không?')
  await page.reload()
  await button('Nói câu này').waitFor()
  assert.ok(!(await memories(active, mai)).some((e) => e.text === active.unspoken))
  const delivered = await run('Nói câu này')
  assert.equal(delivered.unspoken, null)
  assert.equal((await memories(active, mai)).filter((e) => e.text === active.unspoken).length, 1)
  await run('Bật loa ngoài')
  await button('Cúp máy').waitFor()
  await shot('mobile')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  const ended = await run('Cúp máy')
  assert.equal(ended.phone_call, null)
  await field('Kênh').waitFor()
  assert.deepEqual(errors, [])
  console.log(
    'Handset, speaker, split audiences, schedule interruption, missed call, callback and mobile resume passed',
  )
} catch (e) {
  await shot('error')
  throw e
} finally {
  await browser.close()
}
