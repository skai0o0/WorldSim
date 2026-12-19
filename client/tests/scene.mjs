// A fresh owner and separate counter branches on the live loopback model.
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
const origin = 'http://127.0.0.1:8781'
const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1366, height: 850 },
  reducedMotion: 'reduce',
})
page.setDefaultTimeout(15000)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const click = (name) => button(name).click()
const field = page.getByLabel('Lượt của Vy')
const panel = page.locator('.panel-data')
const shot = async (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/' + name + '.png', import.meta.url)),
  })
async function turn(action = 'Thực hiện') {
  const result = page.waitForResponse(
    (r) => r.url().includes('/api/scenes/') && r.url().endsWith('/turns'),
  )
  await click(action)
  const res = await result
  assert.equal(res.status(), 200)
  const scene = await res.json()
  for (const r of scene.reactions) {
    if (!scene.turns.at(-1).applied.some((s) => s.revision === r.resolved_revision)) continue
    if (r.writer)
      console.log(
        r.choice,
        r.outcome,
        r.writer.source,
        r.writer.reported_model,
        r.writer.duration_ms,
        r.words,
      )
    assert.notEqual(r.status, 'failed', r.choice + ' ' + r.outcome)
  }
  return scene
}
async function see(pid) {
  const wait = page.waitForResponse((r) => r.url().endsWith('/observations/' + pid))
  await page.locator('.scene-field select').selectOption(pid)
  const res = await wait
  await page.locator('.observation').first().waitFor()
  return res.json()
}
try {
  await page.goto(origin + '#chat')
  await click('Cảnh quán cơm')
  await field.waitFor()
  await page.evaluate(() => document.fonts.ready)
  await shot('counter')
  await field.fill('"Dạ được."')
  assert.equal((await turn()).turns.at(-1).status, 'clarify')
  await click('Nói với cô Sáu')
  assert.match(await field.inputValue(), /cô Sáu/)
  await click('Lượt mẫu')
  const scene = await turn()
  assert.equal(scene.elapsed, 24)
  assert.equal(scene.reactions[0].resolved_at, 1)
  assert.equal(scene.reactions[0].writer.packet.observed, scene.timeline[4].words)
  assert(scene.reactions[0].writer.reported_model)
  assert.equal(scene.reactions[1].status, 'quiet')
  assert.equal(scene.reactions[2].resolved_at, 4)
  assert(!JSON.stringify(scene.reactions).includes('đi đường'))
  await click('Kế hoạch')
  await page.locator('.plan-step.passed').first().waitFor()
  await shot('counter-plan')
  await click('Góc nhìn')
  const huy = await see('resident_03')
  assert.equal(huy.length, 7)
  assert(!JSON.stringify(huy).includes('đi đường'))
  const mai = await see('resident_01')
  assert.equal(mai.length, 1)
  const after = await turn('Đợi 30 giây')
  assert.equal(after.elapsed, 54)
  const reply = after.reactions.at(-1)
  assert.equal(reply.choice, 'remind')
  assert.equal(reply.resolved_at, 48)
  assert.equal(after.timeline.find((e) => e.words === reply.words).elapsed, 49)
  assert(reply.writer.reported_model)
  assert(!JSON.stringify(reply).includes('nhà bạn'))
  await panel.getByText(/Em đang đi đường/).waitFor()
  assert(!(await panel.innerText()).includes('nhà bạn'))
  await click('Phản ứng')
  await panel.getByText('Nhắc Vy khoan chuyển cọc', { exact: true }).waitFor()
  const writer = reply.writer
  assert(writer.packet.lines.length > 0 && writer.packet.lines.length <= 4)
  const label = panel.locator('.reaction').first().locator(':scope > small')
  if (writer.source === 'approved_line') {
    assert(['format', 'punctuation', 'wording'].includes(writer.rejection_reason))
    assert.match(await label.innerText(), /Dùng câu dự phòng/)
  } else {
    assert.equal(writer.selected, writer.packet.lines.includes(reply.words))
    assert.match(await label.innerText(), writer.selected ? /Model chọn câu/ : /Đã kiểm tra lời thoại/)
  }
  await shot('counter-reactions')
  await page.reload()
  await field.waitFor()
  assert.match(await page.locator('.world-clock').innerText(), /16:06:54/)
  await click('Lấy chìa khóa')
  const blocked = await turn()
  assert.equal(blocked.turns.at(-1).reason, 'missing_key')
  assert.equal(blocked.revision, 4)
  await click('Thử ngắt lời · phiên mới')
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
  const withStop = await field.inputValue()
  assert.match(withStop, /dừng gõ/)
  const interrupted = await turn()
  assert.equal(interrupted.elapsed, 2)
  assert.equal(interrupted.turns[0].reason, 'typing_paused')
  assert(!interrupted.timeline.some((event) => event.kind === 'sent'))
  await click('Soạn lại tin')
  assert.match(await field.inputValue(), /gọi lại cho chị/)
  await shot('counter-paused')
  await click('Phiên mới')
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
  await field.fill(withStop.split('\n').slice(0, -1).join('\n'))
  const uninterrupted = await turn()
  assert.equal(uninterrupted.elapsed, 24)
  assert.equal(uninterrupted.reactions[0].resolved_at, 2)
  assert.equal(uninterrupted.timeline.filter((event) => event.kind === 'sent').length, 1)
  await click('Phiên mới')
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
  for (const [text, choice] of [
    ['"Cô Sáu ơi, con chưa biết." *Tôi đợi 5 giây.*', 'ask_again'],
    ['"Anh Huy ơi, em phụ nha?" *Tôi đợi 5 giây.*', 'decline_help'],
    ['"Anh Huy ơi, chiều mai anh đứng thay hả?" *Tôi đợi 5 giây.*', 'confirm_shift'],
    [
      '*Tôi nhắn Mai.* "Em chưa chuyển cọc đâu. Lát em gọi chị." *Tôi đợi 30 giây.*',
      'accept_callback',
    ],
  ]) {
    await field.fill(text)
    const response = await turn()
    const r = response.reactions.find((item) => item.choice === choice)
    assert.equal(r?.status, 'done', choice)
    assert(r.writer.reported_model)
  }
  await click('Phiên mới')
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
  await click('Hỏi Huy đổi ca')
  assert.match(await field.inputValue(), /đổi ca với chị Mai hồi nào/)
  const swap = await turn()
  const start = swap.reactions.find((r) => r.reason === 'swap_question')
  assert.equal(start.question_stage, 'clarifying')
  assert.match(start.words, /nhận ca hả\?$/)
  await page.reload()
  await field.waitFor()
  await field.fill('"Dạ, em hỏi lúc anh nhận ca á." *Tôi đợi 5 giây.*')
  const continued = await turn()
  const date = continued.reactions.find((r) => r.choice === 'defer_shift_date')
  assert.equal(date.follows, start.id)
  assert.equal(date.question_stage, 'deferred')
  assert(!JSON.stringify(date.writer.packet).includes(start.cue.words))
  await click('Phản ứng')
  await panel.getByText('Ngày nhận ca · Chưa xác định', { exact: true }).waitFor()
  const earlier = panel.locator('.earlier-cue').first()
  await earlier.locator('summary').click()
  assert((await earlier.innerText()).includes(start.cue.words))
  await field.fill('"Thôi, khỏi coi lại nha anh." *Tôi đợi 5 giây.*')
  const closed = await turn()
  assert.equal(closed.reactions.find((r) => r.reason === 'swap_dropped').question_stage, 'closed')
  await panel.getByText('Ngày nhận ca · Vy không hỏi thêm', { exact: true }).waitFor()
  await page.getByLabel('Chọn phiên cảnh').selectOption(scene.id)
  await page.locator('.world-clock').getByText('16:06:54').waitFor()
  await page.setViewportSize({ width: 390, height: 844 })
  await shot('counter-mobile')
  await click('Mở bảng cảnh')
  await click('Nhân vật')
  await panel.getByRole('button', { name: /Huy/ }).click()
  await panel.getByText(/gọi Vy/).waitFor()
  await shot('counter-cast')
  await click('Phản ứng')
  await panel.getByText('Nhắc Vy khoan chuyển cọc', { exact: true }).waitFor()
  await shot('counter-reactions-mobile')
  await click('Đóng bảng cảnh')
  await page.setViewportSize({ width: 1280, height: 900 })
  for (const variant of ['entry', 'obscured_entry', 'battery', 'blender']) {
    await page.getByLabel('Thử tình huống mới').selectOption(variant)
    await page.locator('.world-clock').getByText('16:06:00').waitFor()
    const result = await turn()
    assert.equal(result.variant, variant)
    if (variant.includes('entry')) {
      assert.equal(result.turns[0].reason, variant === 'entry' ? 'speech_paused' : null)
      await click('Góc nhìn')
      const observations = await see('resident_03')
      assert(!JSON.stringify(observations).includes('chị Mai dặn'))
      assert.equal(
        observations.some((o) => o.words === 'khoan chuyển.'),
        variant === 'obscured_entry',
      )
    } else {
      assert.equal(result.turns[0].reason, variant === 'battery' ? 'power_loss' : null)
      assert.equal(
        result.timeline.some((e) => e.kind === 'sent'),
        variant === 'blender',
      )
      if (variant === 'blender') assert(result.reactions.some((r) => r.outcome === 'masked'))
    }
    await shot('counter-' + variant.replaceAll('_', '-'))
  }
  await click('Phiên mới')
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
  await field.fill('*Tôi tháo tạp dề.*')
  assert.equal((await turn()).turns.at(-1).reason, 'hands_busy')
  await field.fill(
    '*Tôi cất điện thoại.* *Tôi tháo tạp dề.* *Tôi xưng cháu với cô Sáu.* "Dạ, cháu nghe."',
  )
  const without = await turn()
  assert.equal(without.timeline.at(-1).self_term, 'cháu')
  await field.fill('*Tôi đeo lại tạp dề.*')
  const worn = await turn()
  assert.match(worn.residents.find((p) => p.id === worn.actor).outfit, /tạp dề/)
  await page.reload()
  await field.waitFor()
  await click('Góc nhìn')
  const heard = await see('customer_01')
  assert.equal(heard.find((e) => e.words === 'Dạ, cháu nghe.').outfit, 'Áo thun kem')
  assert(!heard.some((e) => e.kind === 'set_address'))
  await shot('counter-address')
  await field.fill('*Tôi nhắn chị Mai.* "Em tới rồi."')
  const privateTurn = await turn()
  await page.reload()
  await field.waitFor()
  await field.fill('*Tôi đợi 2 giây.* "Cô Sáu có hỏi chuyện đặt cọc không chị?"')
  const unclear = await turn()
  assert.equal(unclear.turns.at(-1).status, 'clarify')
  assert.equal(unclear.revision, privateTurn.revision + 1)
  assert.ok(!unclear.timeline.some((e) => e.words?.includes('chuyện đặt cọc')))
  await click('Nhắn chị Mai')
  assert.match(await field.inputValue(), /^\*Tôi nhắn cho chị Mai\.\* "Cô Sáu/)
  await field.fill('')
  await click('Phiên mới')
  await page.locator('.world-clock').getByText('16:06:00').waitFor()
  await field.fill('*Tôi gọi chị Mai.**')
  const malformed = await turn()
  assert.equal(malformed.revision, 0)
  await click('Sửa dấu')
  assert.equal(await field.inputValue(), '*Tôi gọi chị Mai.**')
  const secret = 'Em tính đổi chỗ ở, chị đừng kể ai nghe.'
  await field.fill('*Tôi soạn tin cho chị Mai.* “' + secret + '”')
  const drafted = await turn()
  assert.equal(drafted.elapsed, 24)
  assert.equal(drafted.draft_text, secret)
  assert(!JSON.stringify(drafted.timeline).includes(secret))
  await page.reload()
  await field.waitFor()
  const heldDraft = await turn('Đợi 30 giây')
  assert.equal(heldDraft.elapsed, 54)
  assert.deepEqual(heldDraft.reactions, [])
  await page.locator('.private-draft summary').click()
  assert.equal(await page.locator('.private-draft p').innerText(), secret)
  await click('Chuẩn bị gửi')
  assert.equal(await field.inputValue(), '*Tôi gửi bản nháp cho chị Mai.*')
  assert.equal(await page.locator('.scene-feed').getByText(secret).count(), 0)
  const sent = await turn()
  assert.equal(sent.elapsed, 54)
  assert.equal(sent.draft_text, null)
  assert.equal(sent.timeline.filter((e) => e.words === secret && e.kind === 'sent').length, 1)
  await page.locator('.private-draft').waitFor({ state: 'detached' })
  await field.fill('*Tôi soạn tin cho chị Mai.* "Câu này để sau."')
  await turn()
  await page.locator('.private-draft summary').click()
  await click('Bỏ bản nháp')
  const dropped = await turn()
  assert.equal(dropped.draft_text, null)
  assert.equal(dropped.timeline.at(-1).kind, 'discard_draft')
  await click('Về trò chuyện')
  await page.locator('.welcome').waitFor()
  assert.deepEqual(errors, [])
  console.log(
    'Live reactions, privacy, interruption, conditional stop, branch selection, reload, mobile and navigation passed.',
  )
} catch (e) {
  console.log(errors)
  await shot('counter-error').catch(() => {})
  throw e
} finally {
  await browser.close()
}
