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
  assert.deepEqual(errors, [])
  console.log(
    'Pinned meeting, audience, interruption, blocked vocative, reload and desktop/mobile checks passed',
  )
} finally {
  await browser.close()
}
