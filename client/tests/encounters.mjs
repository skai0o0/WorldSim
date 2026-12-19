import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1360, height: 950 },
  reducedMotion: 'reduce',
})
page.setDefaultTimeout(17000)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const click = (name) => button(name).click()
const label = (name) => page.getByLabel(name, { exact: true })
const panel = page.locator('.meet')
const journal = page.locator('.meet-feed')
const post = async (name, ending) => {
  const response = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith(ending),
  )
  await click(name)
  const r = await response
  assert.ok(r.ok(), String(r.status()))
  return await r.json()
}
const send = async (q) => {
  await click(q)
  const result = await post('Gửi', '/turns')
  await button('Đợi 3 giây').waitFor()
  return result
}
const capture = async (width) => {
  await page.setViewportSize({ width, height: 940 })
  await page.evaluate(() => document.fonts.ready)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.ok(await label('Lời của bạn').evaluate((field) => field.clientWidth >= 260))
  await panel.screenshot({
    path: fileURLToPath(new URL('../../.local/encounter-' + width + '.png', import.meta.url)),
  })
}

try {
  await page.goto('http://127.0.0.1:8781/')
  await click('Khu phố')
  await click('Tạo thế giới')
  await label('Số ngày chạy thêm').selectOption('1')
  await post('Chạy thêm', '/runs')
  await click('Trò chuyện với cư dân')
  await click('Đến 12:16')
  await panel.getByRole('combobox', { name: 'Bạn vào vai' }).selectOption({ label: 'Vy' })
  await panel.getByRole('combobox', { name: 'Nói với' }).selectOption({ label: 'Huy' })
  const c = await post('Bắt đầu trò chuyện', '/encounters')
  assert.equal(c.minute, 736)
  assert.equal(c.elapsed, 0)
  const address = panel.getByText(/Huy xưng “anh”, gọi bạn là “em”/)
  await address.waitFor()
  const answer = await send('Ngày mai ai trực vậy?')
  const first = answer.turns[0].steps[1]
  assert.equal(first.speech.at, 2)
  assert.match(first.speech.words, /tới lượt anh/)
  const follow = await send('Sao biết vậy?')
  const second = follow.turns[1].steps[1]
  assert.equal(second.decision, 'board_source')
  assert.equal(follow.elapsed, 6)
  for (const step of [first, second]) {
    assert.ok(['local_model', 'approved_line'].includes(step.writer.source))
    assert.equal(step.writer.packet.evidence.minute, 736)
    console.log(
      step.speech.words,
      step.writer.source,
      step.writer.reported_model ?? step.writer.model,
      step.writer.duration_ms + ' ms',
    )
  }
  await journal.getByText(second.speech.words, { exact: true }).waitFor()
  await capture(1360)
  await capture(390)
  await click('Luồng dữ liệu')
  await label('Góc nghe').selectOption({ label: 'Cô Sáu' })
  await panel.getByText('Chưa nghe câu nào.').waitFor()
  await label('Góc nghe').selectOption({ label: 'Mai' })
  await panel.locator('.meet-inspect > p').filter({ hasText: second.speech.words }).waitFor()
  await click('Luồng dữ liệu')
  await label('Lời của bạn').fill('"Đang làm gì vậy?"')
  const cue = await post('Gửi', '/turns')
  assert.equal(cue.due, 8)
  await page.reload()
  await address.waitFor()
  await panel.getByText(/Còn 2 giây tới lượt đáp/).waitFor()
  await label('Lời của bạn').fill('"Đừng trả lời nha." *Tôi đợi 3 giây.*')
  const stop = await post('Gửi', '/turns')
  assert.equal(stop.turns.at(-1).steps[0].superseded, true)
  assert.equal(stop.due, null)
  assert.equal(stop.elapsed, 9)
  await label('Lời của bạn').fill('"Chị Mai ơi, nghe em nói nè."')
  const blocked = await post('Gửi', '/turns')
  assert.equal(blocked.turns.at(-1).reason, 'check_listener')
  assert.equal(blocked.revision, stop.revision)
  assert.doesNotMatch(await journal.innerText(), /Chị Mai ơi/)
  await click('Các cuộc trò chuyện')
  await panel.getByRole('button', { name: /Vy → Huy/ }).click()
  await panel.getByText(/Lời gọi chưa khớp/).waitFor()
  assert.equal(await journal.locator('.meet-other').count(), 2)
  const openAt = async (minute) => {
    await click('Các cuộc trò chuyện')
    const slider = page.getByRole('slider', { name: 'Phút trong ngày' })
    const loaded = page.waitForResponse(
      (r) => r.url().includes('minute=' + minute) && r.request().method() === 'GET',
    )
    await slider.fill(String(minute))
    await slider.press('Enter')
    assert.ok((await loaded).ok())
    await panel.getByRole('combobox', { name: 'Bạn vào vai' }).selectOption({ label: 'Vy' })
    await panel.getByRole('combobox', { name: 'Nói với' }).selectOption({ label: 'Huy' })
    const view = await post('Bắt đầu trò chuyện', '/encounters')
    assert.equal(view.minute, minute)
    await address.waitFor()
  }
  await openAt(719)
  await label('Lời của bạn').fill('*Tôi đợi 58 giây.* "Ngày mai ai trực vậy?"')
  await post('Gửi', '/turns')
  const arrival = await post('Đợi 1 phút', '/turns')
  const early = arrival.turns[1].steps[0]
  assert.equal(early.speech.at, 60)
  assert.match(early.speech.words, /tới lượt Mai/)
  assert.equal(early.writer.packet.evidence.minute, 480)
  await journal.getByText(/12:00:00 · Mai đến/).waitFor()
  await panel.getByText('Trạng thái tại 12:00:58').click()
  await panel
    .locator('.meet-people')
    .getByText(/Đang làm việc/, { exact: false })
    .first()
    .waitFor()
  await click('Luồng dữ liệu')
  await label('Góc nghe').selectOption({ label: 'Mai' })
  const observations = panel.locator('.meet-inspect > p')
  await observations.filter({ hasText: early.speech.words }).waitFor()
  assert.equal(await observations.count(), 1)
  await click('Luồng dữ liệu')
  await label('Lời của bạn').fill(
    '*Tôi đợi 15 phút.* *Tôi đợi 1 giây.* "Ngày mai ai trực vậy?" *Tôi đợi 3 giây.*',
  )
  const corrected = await post('Gửi', '/turns')
  const later = corrected.turns.at(-1).steps.at(-1)
  assert.equal(later.writer.packet.evidence.minute, 736)
  assert.equal(later.writer.packet.time.slice(11, 19), '12:16:01')
  assert.match(later.speech.words, /tới lượt anh/)
  assert.equal(corrected.clock.slice(11, 19), '12:16:02')
  assert.equal(corrected.cards[corrected.listener].outfit, later.writer.packet.state.outfit)
  await journal.getByText(/Huy · 12:16:01/).waitFor()
  for (const reply of [early, later])
    console.log(
      reply.writer.packet.time,
      reply.speech.words,
      reply.writer.source,
      reply.writer.duration_ms + ' ms',
    )
  await page.reload()
  await journal.getByText(/Huy · 12:16:01/).waitFor()
  await journal.getByText(/12:00:00 · Mai đến/).waitFor()
  await capture(390)
  await label('Lời của bạn').fill('*Đợi 59 giây.* "Sao biết vậy?" *Đợi 1 giây.* *Đợi 1 giây.*')
  const split = await post('Gửi', '/turns')
  const source = split.turns.at(-1).steps.at(-1)
  assert.equal(source.status, 'spoken')
  assert.equal(source.decision, 'board_source')
  assert.equal(source.writer.packet.time.slice(11, 19), '12:17:03')
  assert.equal(source.writer.packet.evidence.minute, 736)
  console.log(
    'Split wait',
    source.speech.words,
    source.writer.source,
    source.writer.duration_ms + ' ms',
  )
  await openAt(899)
  await label('Lời của bạn').fill('*Đợi 58 giây.* "Chào anh." *Đợi 1 phút.* "Chưa nói."')
  const departure = await post('Gửi', '/turns')
  assert.equal(departure.ended, 'listener_left')
  await journal.getByText(/15:00:00 · Huy rời đi/).waitFor()
  await panel.getByText(/Còn 58 giây chưa đợi/).waitFor()
  assert.equal(await label('Lời của bạn').count(), 0)
  assert.doesNotMatch(await journal.innerText(), /Chưa nói/)
  assert.equal(await journal.locator('.meet-other').count(), 0)
  console.log('Arrival, scoped observations, board correction, reload and departure passed')
  assert.deepEqual(errors, [])
  console.log(
    'Pinned meeting, audience, interruption, blocked vocative, reload and desktop/mobile checks passed',
  )
} finally {
  await browser.close()
}
