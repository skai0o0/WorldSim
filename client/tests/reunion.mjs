// Two unrelated sessions would hide branch mix-ups. Use the same fresh owner for both guests.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const origin = 'http://127.0.0.1:8781'
const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1366, height: 850 },
  reducedMotion: 'reduce',
})
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/' + name + '.png', import.meta.url)),
  })
const field = page.locator('textarea[aria-label^="Lượt của"]')
const response = () =>
  page.waitForResponse((r) => r.url().includes('/api/scenes/') && r.url().endsWith('/turns'))
async function submit(label, choice) {
  const result = response()
  if (label.startsWith('*') || label.startsWith('"')) await field.fill(label)
  else await button(label).click()
  await button('Thực hiện').click()
  const data = await (await result).json()
  const item = data.reactions.at(-1)
  assert.equal(item.choice, choice)
  assert.equal(item.status, 'done', item.outcome)
  console.log(
    data.variant,
    data.elapsed,
    item.choice,
    item.writer.source,
    item.writer.reported_model,
    item.words,
  )
  return data
}
try {
  await page.goto(origin + '#chat')
  await button('Gặp lại bạn cũ').click()
  await page.getByLabel('Lượt của Phúc').waitFor()
  await page.evaluate(() => document.fonts.ready)
  await shot('reunion-open')
  const first = await submit('Gợi chuyện cũ', 'ask_friend')
  await page.reload()
  await page.getByText('Có thể là Phúc', { exact: true }).waitFor()
  await submit('Tháo khẩu trang', 'recall_gloves')
  const visible = await submit('Hỏi chuyện riêng', 'defer_personal')
  assert.doesNotMatch(JSON.stringify(visible.reactions.at(-1).writer), /sang tiệm/)
  await button('Đợi 12 giây').click()
  await page.getByText('Cô Sáu rời quầy.').waitFor()
  const quiet = await submit('Hỏi chuyện riêng', 'ask_about_shop')
  assert.match(quiet.reactions.at(-1).words, /tính sang tiệm/)
  await shot('reunion-private')
  const late = await submit(
    '*Tôi đợi 9 giây.* "Còn nhớ chuyện bữa tao nhắn hông?" *Tôi đợi 3 giây.*',
    'defer_personal',
  )
  assert.equal(late.reactions.at(-1).recall.rechecked, true)
  await button('Góc nhìn').click()
  const observed = page.waitForResponse((r) => r.url().endsWith('/observations/customer_01'))
  await page.locator('.scene-field select').selectOption('customer_01')
  assert.doesNotMatch(await (await observed).text(), /sang tiệm|resident_12/)
  await button('Đổi vai · Dũng').click()
  await page.getByLabel('Lượt của Dũng').waitFor()
  const second = await submit('Gợi chuyện cũ', 'ask_friend')
  assert.deepEqual(second.reactions[0].writer.packet, first.reactions[0].writer.packet)
  await submit('Tháo khẩu trang', 'correct_guess')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await page.getByLabel('Lượt của Dũng').waitFor()
  await shot('reunion-mobile')
  await button('Mở bảng cảnh').click()
  await page.getByText('Nhận ra Dũng', { exact: true }).waitFor()
  await shot('reunion-mobile-recall')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
