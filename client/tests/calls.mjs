// A fresh local session, fictional calls and no real phone service.
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1340, height: 880 },
  reducedMotion: 'reduce',
})
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
page.setDefaultTimeout(11000)
const field = page.getByLabel('Lượt của Vy')
const click = (name) => page.getByRole('button', { name, exact: true }).click()
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/' + name + '.png', import.meta.url)),
  })
const panel = page.locator('.panel-data')
const writerCalls = []
async function turn(text, action = 'Thực hiện') {
  if (text) await field.fill(text)
  const ready = page.waitForResponse((r) => r.url().endsWith('/turns'))
  await click(action)
  const response = await ready
  assert.equal(response.status(), 200)
  const view = await response.json()
  const changed = new Set(view.turns.at(-1).applied.map((step) => step.revision))
  for (const r of view.reactions) {
    if (!changed.has(r.resolved_revision)) continue
    assert.notEqual(r.status, 'failed')
    if (r.writer) {
      assert.ok(r.writer.reported_model)
      writerCalls.push([r.choice, r.writer.packet.channel, r.writer.source])
    }
  }
  return view
}
async function fresh(variant) {
  const ready = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().includes('/scenes?variant='),
  )
  await page.getByLabel('Thử tình huống mới').selectOption(variant)
  const result = await (await ready).json()
  assert.equal(result.variant, variant)
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
}
async function hear(actor) {
  await click('Góc nhìn')
  const ready = page.waitForResponse((r) => r.url().endsWith('/observations/' + actor))
  await page.locator('.scene-field select').selectOption(actor)
  const data = await (await ready).json()
  await page.locator('.observation').first().waitFor()
  return data
}
try {
  await page.goto('http://127.0.0.1:8781/#counter')
  await field.waitFor()
  const group = '*Tôi gọi cho chị Mai và anh Huy.* "Hai người nghe rõ không?"'
  const held = await turn(group)
  assert.equal(held.elapsed, 0)
  assert.equal(held.call_mode, 'off')
  assert.equal(held.turns.at(-1).status, 'clarify')
  await page.reload()
  await click('Sửa người nhận')
  assert.equal(await field.inputValue(), group)
  await click('Gọi Mai')
  const call = await turn()
  assert.equal(call.call_mode, 'handset')
  await turn('"A lô, chị nghe rõ không?"')
  await turn(null, 'Bật loa ngoài')
  await page.reload()
  await field.waitFor()
  await page.getByText('Mai · Loa ngoài').waitFor()
  const heard = await turn('*Tôi đợi 3 giây.*')
  assert.equal(heard.reactions.at(-1).outcome, 'call_speech')
  const atCounter = await hear('resident_03')
  assert.ok(
    atCounter.some(
      (e) => e.kind === 'speaker_audio' && e.device_owner === call.actor && !e.actor && !e.target,
    ),
  )
  await panel.getByText(/Giọng nói từ điện thoại của Vy/).waitFor()
  await shot('call-speaker')
  const confidential = await turn('"Chị ơi, em chuyển cọc nha?" *Tôi đợi 3 giây.*')
  assert.equal(confidential.reactions.at(-1).outcome, 'speaker_privacy')
  await turn(null, 'Tắt loa ngoài')
  const privateLine = await turn('"Chị ơi, em chuyển cọc nha?" *Tôi đợi 3 giây.*')
  assert.equal(privateLine.reactions.at(-1).choice, 'remind')
  assert.equal(privateLine.reactions.at(-1).outcome, 'call_speech')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.waitForFunction(() => {
    const el = document.querySelector('.scroll')
    return el && el.scrollHeight - el.scrollTop - el.clientHeight < 2
  })
  await shot('call-mobile')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  const log = page.locator('.scroll')
  await log.evaluate(
    (el) =>
      new Promise((resolve) => {
        el.addEventListener('scroll', () => resolve(true), { once: true })
        el.scrollTop = 0
      }),
  )
  await page.setViewportSize({ width: 410, height: 760 })
  await page.evaluate(
    () => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))),
  )
  assert.ok(await log.evaluate((el) => el.scrollTop < 5))
  await log.evaluate((el) => {
    el.scrollTop = el.scrollHeight
  })
  const ended = await turn(null, 'Cúp máy')
  assert.equal(ended.call_mode, 'off')
  await page.setViewportSize({ width: 1300, height: 880 })
  await fresh('noisy_counter')
  const noisy = await turn()
  assert.equal(noisy.call_mode, 'handset')
  const partial = await hear('resident_03')
  assert.deepEqual(
    partial.filter((e) => e.kind === 'overheard').map((e) => e.words),
    ['đặt cọc'],
  )
  assert.doesNotMatch(JSON.stringify(partial), /năm triệu|số 23/)
  await shot('call-noise')
  const visible = []
  for (const variant of ['sleeping', 'overtime']) {
    await fresh(variant)
    const missed = await turn()
    assert.equal(missed.turns.at(-1).reason, 'no_answer')
    visible.push(missed.timeline)
    const before = await hear('resident_01')
    assert.ok(!before.some((e) => e.kind === 'read'))
    const after = await turn('*Tôi đợi 80 giây.*')
    assert.equal(after.reactions.at(-1).choice, 'remind')
    assert.ok(!after.timeline.some((e) => e.kind === 'read'))
  }
  assert.deepEqual(visible[0], visible[1])
  await fresh('assistance')
  const loan = await turn()
  assert.deepEqual(
    loan.loan_events.map((e) => [e.kind, e.amount]),
    [
      ['reported_promise', 5000000],
      ['present_offer', 2000000],
    ],
  )
  await click('Kế hoạch')
  await panel.getByText(/Chưa xác minh/).waitFor()
  await panel.getByText(/đề nghị cho mượn hôm nay/).waitFor()
  await shot('call-loan')
  await page.reload()
  await field.waitFor()
  const observer = await hear('customer_01')
  assert.doesNotMatch(JSON.stringify(observer), /mượn|triệu/)
  assert.deepEqual(errors, [])
  console.log('Calls, boundaries, interrupted attention and loan checks passed', writerCalls)
} catch (error) {
  console.log(errors)
  await shot('call-error').catch(() => {})
  throw error
} finally {
  await browser.close()
}
