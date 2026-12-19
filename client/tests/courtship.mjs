import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1380, height: 880 } })
page.setDefaultTimeout(12500)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const menu = (name) => page.getByRole('combobox', { name, exact: true })
const screenshot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/dating-' + name + '.png', import.meta.url)),
  })
const partner = (v, id = 'resident_03') =>
  v.residents.find((r) => r.id === v.actor).connections.find((t) => t.target === id)
async function run(name = 'Thực hiện lượt', text) {
  if (text) await field('Lượt nhập vai').fill(text)
  const ready = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 100000 },
  )
  await button(name).click()
  const v = await (await ready).json()
  assert.equal(v.status, 'done', JSON.stringify([v.reason, v.trace.at(-1)]))
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
async function date() {
  await button('Chơi ngay · Lời ngỏ').click()
  await button('Soạn lời rủ Huy ngồi chơi').click()
  const v = await run()
  assert.equal(v.elapsed, 1210)
  assert.equal(partner(v).courtship.status, 'invited')
  assert.equal(partner(v).attraction, null)
  assert.equal(v.trace[0].calls[0].stage, 'writer')
  assert.ok(v.trace[0].calls[0].reported_model)
  assert.equal(v.feed.at(-1).kind, 'whisper')
  assert.match(v.feed.at(-1).text, /hẹn hò/)
  console.log('Invitation', v.feed.at(-1).text)
  return v
}
try {
  await page.goto('http://127.0.0.1:8781/')
  const first = await date()
  await page.reload()
  await button('Đồng ý hẹn hò').waitFor()
  await button('Quan hệ').click()
  await field('Xem cư dân').selectOption('resident_02')
  await button('Vy → Huy').scrollIntoViewIfNeeded()
  await screenshot('invited')
  const accepted = await run('Đồng ý hẹn hò')
  assert.equal(partner(accepted).courtship.status, 'dating')
  assert.equal(accepted.hand_request, null)
  await field('Kênh').selectOption('whisper')
  await field('Người nghe').selectOption('resident_03')
  const reply = await run(undefined, '"Anh Huy ơi, mai anh có ghé quán không?"')
  assert.ok(reply.trace[0].calls[0].reported_model)
  console.log(
    'Private dialogue',
    reply.trace[0].decision,
    reply.trace[0].calls[0].reported_model,
    reply.feed.at(-1).text,
  )
  await button('Thao tác').click()
  const agreed = await run('Hỏi nắm tay')
  assert.equal(agreed.hand_request.status, 'agreed')
  assert.equal(agreed.feed.at(-1).kind, 'whisper')
  assert.match(agreed.feed.at(-1).text, /nắm tay/)
  await page.reload()
  await page.setViewportSize({ width: 390, height: 844 })
  await button('Nắm tay').waitFor()
  const held = await run('Nắm tay')
  assert.equal(held.hand_request.status, 'holding')
  assert.equal(held.residents[1].hands, 'Nắm tay Huy')
  await button('Buông tay').waitFor()
  await screenshot('mobile')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  const release = await run('Buông tay')
  assert.equal(release.hand_request, null)
  const log = await (
    await page.request.get(
      new URL('/api/play/' + first.id + '/memories/resident_01', page.url()).href,
    )
  ).json()
  assert.ok(log.some((e) => e.kind === 'contact'))
  assert.ok(log.every((e) => e.kind !== 'personal' && e.kind !== 'whisper'))
  await field('Người nghe').selectOption('resident_03')
  await button('Thao tác').click()
  await button('Soạn lời chia tay').click()
  assert.match(await field('Lượt nhập vai').inputValue(), /chia tay/)
  const ended = await run()
  assert.equal(partner(ended).courtship.status, 'ended')
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await date()
  const rejection = await run('Từ chối hẹn hò')
  assert.equal(partner(rejection).courtship.status, 'declined')
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await page.setViewportSize({ width: 1350, height: 880 })
  await page.getByText('Cảm tình và hẹn hò', { exact: true }).click()
  await menu('Người có cảm tình').selectOption('resident_03')
  await button('Thêm cảm tình một phía').click()
  await menu('Hướng về').selectOption('resident_02')
  await menu('Chuyện hẹn hò').selectOption('unavailable')
  await field('Thu hút ban đầu').fill('93')
  await menu('Nơi bắt đầu').selectOption('rooms')
  await field('Giờ vào vai').fill('20:00')
  await button('Vào vai Vy').click()
  await field('Người nghe').selectOption('resident_03')
  await button('Thao tác').click()
  const refused = await run('Ngỏ lời hẹn hò')
  assert.equal(partner(refused).courtship.status, 'declined')
  assert.equal(refused.residents[2].relationship.attraction, 93)
  assert.deepEqual(errors, [])
  console.log(
    'Date, response, contact scope, withdrawal, ending, refusal, private perception and creator controls passed',
  )
} catch (e) {
  await screenshot('error')
  throw e
} finally {
  await browser.close()
}
