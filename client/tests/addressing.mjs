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
    path: fileURLToPath(new URL('../../.local/address-' + name + '.png', import.meta.url)),
  })
const huy = 'resident_03',
  mai = 'resident_01'
const card = (v, person = huy) => v.residents.find((p) => p.id === person).address
async function send(text, channel = 'room', target = '') {
  if (text) {
    await field('Kênh').selectOption(channel)
    await field('Người nghe').selectOption(target)
    await field('Lượt nhập vai').fill(text)
  }
  const request = await field('Lượt nhập vai').inputValue()
  const pending = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 95000 },
  )
  await button('Thực hiện lượt').click()
  const v = await (await pending).json()
  const trace = v.trace.at(-1)
  console.log(
    request,
    v.reason || trace?.form?.result || trace?.decision,
    trace?.address?.address_term,
    v.feed.at(-1)?.text,
  )
  assert.equal(v.status, 'done', JSON.stringify([v.reason, trace?.calls]))
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
async function draft(label, term, scope = 'general') {
  await field('Kênh').selectOption('room')
  await field('Người nghe').selectOption(huy)
  await button('Thao tác').click()
  await page.getByText('Xưng hô với Huy', { exact: true }).click()
  await field('Từ xưng hô').fill(term)
  await field('Hoàn cảnh xưng hô').selectOption(scope)
  await button(label).click()
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await button('Vào vai Vy').click()
  await draft('Soạn lời đề nghị', 'Út')
  assert.equal(await field('Lượt nhập vai').inputValue(), '"Từ giờ cứ gọi em là Út nha."')
  let v = await send()
  assert.equal(v.trace[0].form.result, 'accepted')
  assert.equal(card(v).address_term, 'Út')
  assert.equal(card(v, mai).address_term, 'em')
  await page.reload()
  await field('Xem cư dân').selectOption(huy)
  await page.getByText('Với Vy · xưng “anh”, gọi “Út”', { exact: true }).waitFor()
  await shot('card')
  v = await send('"Anh Huy ơi, anh gọi em là gì?"')
  assert.equal(v.trace[0].form.result, 'reported')
  assert.match(v.feed.at(-1).text, /Út/)
  v = await send('"Bữa nay anh mấy giờ tan ca?"')
  assert.equal(v.trace[0].address.address_term, 'Út')
  assert.match(v.feed.at(-1).text, /3 giờ chiều/)
  assert.doesNotMatch(v.feed.at(-1).text, /em ơi/i)
  v = await send('"Chị Mai ơi, chị gọi em là gì?"')
  assert.equal(v.trace[0].address.address_term, 'em')
  assert.doesNotMatch(v.feed.at(-1).text, /Út/)
  await draft('Soạn lời ngừng dùng', 'Út')
  v = await send()
  assert.equal(v.trace[0].form.result, 'withdrawn')
  assert.equal(card(v).address_term, 'em')
  v = await send('"Từ nay cứ gọi em là Hạt Dẻ nha."', 'whisper', huy)
  assert.equal(v.trace[0].form.result, 'accepted')
  assert.equal(card(v).address_term, 'em')
  await page.reload()
  v = await send('"Anh gọi em là gì?"', 'message', huy)
  assert.equal(v.trace[0].address.address_term, 'Hạt Dẻ')
  assert.match(v.feed.at(-1).text, /Hạt Dẻ/)
  v = await send('"Anh Huy ơi, giờ anh gọi em là gì?"')
  assert.equal(v.trace[0].address.address_term, 'em')
  assert.doesNotMatch(v.feed.at(-1).text, /Hạt Dẻ/)
  await button('Luồng xử lý').click()
  await page.getByText('Xưng hô · Huy → Vy', { exact: true }).waitFor()
  await shot('trace')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await field('Lượt nhập vai').waitFor()
  await field('Người nghe').selectOption(huy)
  await button('Thao tác').click()
  await page.getByText('Xưng hô với Huy', { exact: true }).click()
  await field('Từ xưng hô').fill('Vy')
  await field('Hoàn cảnh xưng hô').selectOption('place')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await shot('phone')
  await button('Soạn lời đề nghị').click()
  v = await send()
  assert.equal(card(v).address_term, 'Vy')
  assert.ok(card(v).rules.some((r) => r.scope === 'place' && r.site === 'rice_shop'))
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
}
