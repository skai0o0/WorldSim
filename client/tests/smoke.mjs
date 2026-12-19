// Manual opt-in only. Uses a fresh browser session and the configured local model.
import { chromium } from 'playwright-core'
import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'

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
const folder = new URL('../../.local/', import.meta.url)
await mkdir(folder, { recursive: true })
const shot = async (name) =>
  page.screenshot({
    path: (await import('node:url')).fileURLToPath(new URL(name + '.png', folder)),
  })
const input = page.getByRole('textbox')
const send = async (text) => {
  await input.fill(text)
  const response = page.waitForResponse(
    (r) => r.url().endsWith('/turns') && r.request().method() === 'POST',
  )
  await input.press('Enter')
  const receipt = await (await response).json()
  assert(receipt.turn_id)
  return receipt
}
const saved = async (n) =>
  page
    .locator('.assistant .actions')
    .nth(n - 1)
    .waitFor({ timeout: 60000 })
try {
  await page.goto(origin + '#chat')
  const profile = (await (await page.request.get(origin + '/api/profiles')).json())[0]
  assert.equal(profile.location, 'loopback')
  assert(profile.configured)
  await page.locator('.meta i.on').waitFor()
  await page.evaluate(() => document.fonts.ready)
  await shot('welcome')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.reload()
  await page.locator('.welcome').waitFor()
  await page.evaluate(() => document.fonts.ready)
  await shot('mobile')
  await page.setViewportSize({ width: 1366, height: 850 })
  await page.reload()
  await page.locator('.meta i.on').waitFor()
  if (process.argv.includes('--layout')) process.exitCode = 0
  else {
    const first = await send(
      'Mình tên là Vy. Chiều nay mình hẹn chị Mai ở quán cơm lúc 4 giờ. Nhắc lại giúp mình giờ hẹn nhé.',
    )
    await saved(1)
    const second = await send('Mình hẹn ai và ở đâu ấy nhỉ? Trả lời ngắn gọn thôi.')
    await page.locator('.draft').waitFor()
    await page.reload()
    await saved(2)
    const answer = await page.locator('.assistant .line').last().innerText()
    assert.match(answer, /Mai/i)
    assert.match(answer, /cơm/i)
    await page.locator('.toggle').click()
    await page.locator('.step.completed').nth(5).waitFor()
    await shot('chat')
    await page.locator('.step.completed').nth(1).locator('button').click()
    assert.equal(await page.locator('.evidence').count(), 3)
    await page.locator('summary').click()
    assert.match(await page.locator('.step-detail pre').innerText(), /message_ids/)
    for (const [i, reply] of [first, second].entries()) {
      const trace = await (
        await page.request.get(origin + '/api/turns/' + reply.turn_id + '/trace')
      ).json()
      assert.equal(trace.status, 'completed')
      assert.equal(trace.stages[1].details.message_ids.length, i * 2 + 1)
      assert.equal(trace.stages[3].details.finish_reason, 'stop')
      console.log(
        'Turn',
        i + 1,
        trace.status,
        trace.duration_ms,
        'ms',
        trace.stages[3].details.reported_model,
      )
    }
    await page.getByRole('button', { name: 'Đóng luồng xử lý' }).click()
    await send('Hãy liệt kê từ một đến một trăm bằng chữ tiếng Việt.')
    await page.getByRole('button', { name: 'Dừng', exact: true }).click()
    await page.locator('.failure').waitFor()
    await page.reload()
    await page.locator('.failure').waitFor()
    assert.equal(await page.locator('.assistant').count(), 2)
    await page.getByRole('button', { name: 'Trò chuyện mới', exact: true }).click()
    await page.locator('.welcome').waitFor()
    await page.locator('.library button').first().click()
    await saved(2)
    console.log('History, recovery, inspector, cancellation, navigation passed')
  }
  assert.deepEqual(errors, [])
} catch (error) {
  console.error('Browser errors', errors)
  await shot('smoke-error').catch(() => {})
  throw error
} finally {
  await browser.close()
}
