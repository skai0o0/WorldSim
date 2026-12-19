// End-to-end profile switching against the user's loopback-only development endpoint.
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1250, height: 790 },
  reducedMotion: 'reduce',
})
const origin = 'http://127.0.0.1:8781'
const errors = []
page.on('pageerror', (err) => errors.push(err.message))
const click = async (name) => page.getByRole('button', { name, exact: true }).click()
const shot = async (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/' + name + '.png', import.meta.url)),
  })
try {
  await page.goto(origin + '#chat')
  const routes = await (await page.request.get(origin + '/api/profiles')).json()
  assert(routes.length >= 2)
  const choices = routes.filter(
    (r) => r.location === 'loopback' && r.endpoint === 'owner_inference' && r.configured,
  )
  assert.equal(choices[0].id, 'owner_chat')
  assert(choices.length >= 2)
  const checked = new Set()
  const dialog = page.getByRole('dialog')
  async function change(route, reasoning, limit) {
    await click('Cấu hình model')
    await dialog.getByRole('combobox', { name: 'Model' }).selectOption(route.id)
    await dialog.getByRole('combobox', { name: 'Suy luận' }).selectOption(reasoning)
    const count = dialog.getByRole('spinbutton')
    await count.fill('12')
    assert(await dialog.getByRole('button', { name: 'Áp dụng' }).isDisabled())
    await count.fill(String(limit))
    await shot('profiles')
    await click('Áp dụng')
  }
  async function send(route, mode, limit, text) {
    const completed = page.locator('.assistant .actions, .failure')
    const before = await completed.count()
    await page.getByRole('textbox').fill(text)
    const wait = page.waitForResponse((r) => r.url().endsWith('/turns'))
    await click('Gửi')
    const result = await wait
    assert.equal(result.status(), 202)
    const { turn_id } = await result.json()
    await completed.nth(before).waitFor({ timeout: 90000 })
    const response = await page.request.get(origin + '/api/turns/' + turn_id + '/trace')
    const trace = await response.json()
    assert.equal(trace.status, 'completed', trace.error || trace.status)
    assert.equal(trace.profile.id, route.id)
    assert.equal(trace.profile.model, route.model)
    assert.equal(trace.profile.max_tokens, limit)
    assert.equal(trace.profile.reasoning, mode)
    assert.deepEqual(
      trace.stages[2].details.request_options,
      mode === 'default' ? {} : { chat_template_kwargs: { enable_thinking: mode === 'on' } },
    )
    const generation = trace.stages[3].details
    assert.equal(generation.finish_reason, 'stop')
    assert.equal(typeof generation.reasoning_seen, 'boolean')
    assert(generation.reported_model)
    assert(!/reasoning_content|reasoning_details|<\|channel|<think>/i.test(JSON.stringify(trace)))
    checked.add(route.id + '/' + mode)
    console.log(
      JSON.stringify({
        model: trace.profile.model,
        reported: generation.reported_model,
        reasoning: mode,
        reasoning_seen: generation.reasoning_seen,
        tokens: generation.total_tokens ?? null,
        cost_usd: generation.cost_usd,
        limit,
        ms: trace.duration_ms,
      }),
    )
    return turn_id
  }
  await change(choices[1], 'off', 768)
  await page.reload()
  const first = await send(
    choices[1],
    'off',
    768,
    'Hãy trả lời ngắn gọn bằng tiếng Việt. Một tuần có mấy ngày?',
  )
  await change(choices[0], 'on', 2048)
  await send(choices[0], 'on', 2048, 'Vậy hai tuần có mấy ngày? Trả lời đúng một câu ngắn.')
  await page.reload()
  await page.locator('.assistant').nth(1).waitFor()
  const names = await page.locator('.assistant b').allTextContents()
  assert.notEqual(names[0], names[1])
  const past = await (await page.request.get(origin + '/api/turns/' + first + '/trace')).json()
  assert.equal(past.profile.max_tokens, 768)
  for (const route of choices) {
    assert.equal(route.codec, 'gemma4_template')
    for (const mode of route.modes) {
      if (checked.has(route.id + '/' + mode)) continue
      const limit = mode === 'off' ? 768 : 2048
      await change(route, mode, limit)
      await send(
        route,
        mode,
        limit,
        'Trả lời bằng một câu ngắn. ' + (checked.size + 1) + ' tuần có mấy ngày?',
      )
    }
  }
  assert.equal(
    checked.size,
    choices.reduce((n, route) => n + route.modes.length, 0),
  )
  await page.reload()
  await page
    .locator('.assistant')
    .nth(checked.size - 1)
    .waitFor()
  assert(!/<\|channel|<think>|reasoning_content/i.test(await page.locator('.messages').innerText()))
  await page.locator('.toggle').click()
  const generate = page.locator('.step.completed').nth(3)
  const button = generate.locator('button')
  if ((await button.getAttribute('aria-expanded')) !== 'true') await button.click()
  await generate.getByText('Đã nhận tín hiệu suy luận', { exact: true }).waitFor()
  await page.locator('.step.completed').nth(1).locator('button').click()
  const history = await page.locator('.evidence b').allTextContents()
  assert.deepEqual(history.slice(0, 4), ['Bạn', names[0], 'Bạn', names[1]])
  await click('Đóng luồng xử lý')
  await page.setViewportSize({ width: 390, height: 844 })
  await click('Mở lịch sử')
  await click('Cấu hình model')
  await click('Về mặc định')
  assert.equal(await dialog.getByRole('spinbutton').inputValue(), '512')
  await shot('profiles-mobile')
  await click('Áp dụng')
  assert.deepEqual(errors, [])
  console.log('Profiles, persisted controls, historical labels, inspector and mobile reset passed.')
} catch (e) {
  await shot('profiles-error').catch(() => {})
  throw e
} finally {
  await browser.close()
}
