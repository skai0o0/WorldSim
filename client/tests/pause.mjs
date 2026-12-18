// Real wall time is intentional. Never replace this check with browser clock emulation.
import assert from 'node:assert/strict'
import { setTimeout as sleep } from 'node:timers/promises'
import { chromium } from 'playwright-core'

const origin = 'http://127.0.0.1:8781'
const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})

try {
  const owner = await browser.newContext()
  const commands = []
  owner.on('request', (request) => {
    if (request.method() === 'POST' && request.url().endsWith('/turns')) {
      commands.push(request.postDataJSON().id)
    }
  })
  const open = async () => {
    const page = await owner.newPage()
    await page.goto(origin + '/#counter')
    await page.getByLabel('Lượt của Vy').waitFor()
    return page
  }
  const click = (page, name) => page.getByRole('button', { name, exact: true }).click()
  const play = async (page, action) => {
    const result = page.waitForResponse((r) => r.url().endsWith('/turns'))
    await click(page, action)
    const response = await result
    assert.equal(response.status(), 200)
    return response.json()
  }
  const page = await open()
  await click(page, 'Lượt mẫu')
  const paused = await play(page, 'Thực hiện')
  assert.equal(paused.elapsed, 24)
  const read = async () => {
    const result = await owner.request.get(origin + '/api/scenes/' + paused.id)
    assert.equal(result.status(), 200)
    return result.json()
  }
  const start = performance.now()
  console.log('Paused at +24. Starting five real minutes of idle time.')
  while (performance.now() - start < 300000)
    await sleep(Math.max(1, 300000 - (performance.now() - start)))
  assert.deepEqual(await read(), paused)
  await page.close()
  const reopened = await open()
  assert.deepEqual(await read(), paused)
  assert.equal(commands.length, 1)
  assert.match(await reopened.locator('.world-clock').innerText(), /16:06:24/)
  const resumed = await play(reopened, 'Đợi 30 giây')
  assert.equal(resumed.id, paused.id)
  assert.equal(resumed.elapsed, 54)
  assert.equal(resumed.timeline.filter((e) => e.kind === 'sent').length, 1)
  assert.equal(resumed.reactions.at(-1).choice, 'remind')
  assert.equal(resumed.reactions.at(-1).status, 'done')
  assert.equal(commands.length, 2)
  console.log(
    'Unchanged at +24 after five minutes and reopening. One send and +54 after explicit wait.',
  )
} finally {
  await browser.close()
}
