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
  await page.goto('http://127.0.0.1:8781/' + '#chat')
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
  const openAt = async (minute, actor = 'Vy', listener = 'Huy') => {
    await click('Các cuộc trò chuyện')
    const slider = page.getByRole('slider', { name: 'Phút trong ngày' })
    const loaded = page.waitForResponse(
      (r) => r.url().includes('minute=' + minute) && r.request().method() === 'GET',
    )
    if (minute === 720 && (await button('Trước khi đọc tin · 12:00').isVisible())) {
      await click('Trước khi đọc tin · 12:00')
    } else if (minute === 759 && (await button('Trước bữa trưa · 12:39').isVisible())) {
      await click('Trước bữa trưa · 12:39')
    } else {
      await slider.fill(String(minute))
      await slider.press('Enter')
    }
    assert.ok((await loaded).ok())
    await panel.getByRole('combobox', { name: 'Bạn vào vai' }).selectOption({ label: actor })
    await panel.getByRole('combobox', { name: 'Nói với' }).selectOption({ label: listener })
    const view = await post('Bắt đầu trò chuyện', '/encounters')
    assert.equal(view.minute, minute)
    await panel.getByText(actor + ' nói với ' + listener, { exact: true }).waitFor()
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
  await openAt(759)
  await label('Lời của bạn').fill('*Đợi 2 phút.* "Đang làm gì vậy?" *Đợi 3 giây.*')
  const meal = await post('Gửi', '/turns')
  assert.equal(meal.choice.kind, 'order')
  assert.equal(meal.elapsed, 60)
  assert.equal(meal.meal_cash, 85000)
  const panelShot = async (tag) => {
    await page.evaluate(() => document.fonts.ready)
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await panel.screenshot({
      path: fileURLToPath(new URL('../../.local/meal-' + tag + '.png', import.meta.url)),
    })
  }
  await button('Mua một phần').waitFor()
  await panelShot('order')
  assert.equal(await label('Lời của bạn').count(), 0)
  assert.doesNotMatch(await journal.innerText(), /Đang làm gì vậy|hết cơm|ăn chung/)
  const invited = await post('Mua một phần', '/turns')
  assert.equal(invited.choice.kind, 'receive')
  assert.equal(invited.meal_cash, 85000)
  await journal.getByText(/Đến lượt Vy thì hết cơm/).waitFor()
  await page.reload()
  await button('Nhận phần cơm').waitFor()
  await panelShot('invited')
  const ate = await post('Nhận phần cơm', '/turns')
  assert.equal(ate.cards[ate.actor].activity, 'meal')
  assert.equal(ate.elapsed, 60)
  await panel.locator('.meal-choice').getByText('Đợi 60 giây').waitFor()
  assert.doesNotMatch(await journal.innerText(), /Đang làm gì vậy/)
  await panelShot('paused')
  await click('Luồng dữ liệu')
  const receipts = panel.locator('.meal-receipts.meals')
  await receipts.getByText(/Vy nhận phần cơm Huy chia/).waitFor()
  assert.doesNotMatch(await receipts.innerText(), /hết cơm/)
  await label('Góc nghe').selectOption({ label: 'Vy' })
  await receipts.getByText(/Đến lượt Vy thì hết cơm/).waitFor()
  await click('Luồng dữ liệu')
  const completed = await post('Làm tiếp', '/turns')
  assert.equal(completed.choice, null)
  assert.equal(completed.elapsed, 123)
  const reply = completed.turns.at(-1).steps.at(-1)
  assert.equal(reply.writer.packet.state.activity, 'meal')
  assert.equal(reply.writer.packet.time.slice(11, 19), '12:41:02')
  assert.match(reply.speech.words, /đang ăn cơm/)
  assert.doesNotMatch(JSON.stringify(reply.writer.packet), /85000|sold_out|remainder|invited/)
  console.log(
    'Accepted and resumed',
    reply.speech.words,
    reply.writer.source,
    reply.writer.duration_ms + ' ms',
  )
  await openAt(759)
  await label('Lời của bạn').fill('*Đợi 2 phút.* "Em nhận nha."')
  await post('Gửi', '/turns')
  await post('Không mua', '/turns')
  const refused = await post('Từ chối', '/turns')
  assert.equal(refused.cards[refused.actor].activity, 'work')
  await post('Bỏ phần còn lại', '/turns')
  await label('Lời của bạn').waitFor()
  await page.reload()
  await journal.getByText(/Vy từ chối phần cơm/).waitFor()
  assert.doesNotMatch(await journal.innerText(), /Em nhận nha/)
  assert.equal(await journal.locator('.meet-mine').count(), 0)
  console.log('Buy, sold-out, role receipts, decline, discard and recovery passed')
  await openAt(720, 'Huy', 'Vy')
  await label('Lời của bạn').fill('*Đợi 20 phút.* "Ngày mai ai trực vậy?" *Đợi 3 giây.*')
  const prompt = await post('Gửi', '/turns')
  assert.equal(prompt.choice.kind, 'inbox')
  assert.equal(prompt.elapsed, 300)
  await journal.getByText(/12:01:00 · Điện thoại báo có tin nhắn mới/).waitFor()
  assert.doesNotMatch(JSON.stringify(prompt), /phỏng vấn|Đà Nẵng/)
  await panelShot('inbox')
  await post('Nhắc sau 5 phút', '/turns')
  const reminder = await post('Làm tiếp', '/turns')
  assert.equal(reminder.elapsed, 600)
  await page.reload()
  await button('Đọc tin').waitFor()
  assert.doesNotMatch(await journal.innerText(), /phỏng vấn|Ngày mai ai trực/)
  const opened = await post('Đọc tin', '/turns')
  assert.equal(opened.choice.kind, 'cover_reply')
  await journal.getByText(/12:10:00 · Đã đọc tin của Mai/).waitFor()
  await panelShot('read')
  await post('Nhắn nhận ca', '/turns')
  const resumed = await post('Làm tiếp', '/turns')
  const oldBoard = resumed.turns.at(-1).steps.at(-1)
  assert.equal(oldBoard.writer.packet.evidence.minute, 540)
  assert.match(oldBoard.speech.words, /tới lượt Mai/)
  await journal.getByText(/12:18:00 · Huy làm thay Mai ngày 2 · Đã duyệt/).waitFor()
  await label('Lời của bạn').fill('*Đợi 1 phút.* "Ngày mai ai trực vậy?" *Đợi 3 giây.*')
  const updated = await post('Gửi', '/turns')
  const newBoard = updated.turns.at(-1).steps.at(-1)
  assert.equal(newBoard.writer.packet.evidence.minute, 741)
  assert.match(newBoard.speech.words, /tới lượt anh/)
  for (const item of [oldBoard, newBoard]) {
    assert.doesNotMatch(
      JSON.stringify(item.writer.packet),
      /phỏng vấn|Đà Nẵng|cover_request|accept_cover|no_reply/,
    )
    console.log(
      'Delayed shift',
      item.writer.packet.time,
      item.speech.words,
      item.writer.source,
      item.writer.duration_ms + ' ms',
    )
  }
  await click('Luồng dữ liệu')
  const shiftLog = panel.locator('.meal-receipts.shifts')
  await shiftLog.getByText(/12:21 · Bảng phân ca ngày 2 ghi tên Huy/).waitFor()
  assert.doesNotMatch(await shiftLog.innerText(), /phỏng vấn|Đà Nẵng/)
  await label('Góc nghe').selectOption({ label: 'Huy' })
  await shiftLog.getByText(/Đã đọc tin của Mai/).waitFor()
  assert.match(await shiftLog.innerText(), /phỏng vấn/)
  await label('Góc nghe').selectOption({ label: 'Chị Lan' })
  await shiftLog.getByText(/Đã duyệt/).waitFor()
  assert.doesNotMatch(await shiftLog.innerText(), /phỏng vấn|Đà Nẵng/)
  await click('Luồng dữ liệu')
  await panelShot('board')
  const chooseDay = async (name) => (await post(name, '/schedule')).schedule
  const beginDay = async () => {
    await panel.getByText('Tiếp tục sinh hoạt cùng nhân vật', { exact: true }).click()
    const start = await chooseDay('Khép lại trò chuyện và đi tiếp')
    assert.equal(start.question.kind, 'order')
    assert.equal(start.commitment, 'confirmed')
    await chooseDay('Mua một phần')
    await chooseDay('Mời ăn chung')
    await chooseDay('Về nhà')
    await chooseDay('Nghỉ ngơi')
    const morning = await chooseDay('Ngủ đến 06:30')
    assert.equal(morning.day, 2)
    assert.equal(morning.minute, 708)
    assert.equal(morning.cash, 195000)
    assert.equal(morning.question.kind, 'commute')
  }
  await beginDay()
  await page.reload()
  await button('Đi làm').waitFor()
  await panel.getByText(/Bạn có đi trực thay Mai/).waitFor()
  await panelShot('commute')
  const clockedIn = await chooseDay('Đi làm')
  assert.equal(clockedIn.commitment, 'working')
  assert.equal(clockedIn.day, 2)
  assert.deepEqual(Object.keys(clockedIn.contacts).sort(), ['resident_02', 'resident_04'])
  await click('Trò chuyện tại đây')
  const pauseTalk = async (q) => {
    await click(q)
    assert.ok(await button('Mua một phần').isDisabled())
    return (await post('Gửi lời', '/schedule/speech')).schedule
  }
  const boardToday = await pauseTalk('Bữa nay ai trực vậy?')
  const named = boardToday.turns.at(-1).steps.at(-1)
  assert.match(named.speech.words, /tới lượt anh/)
  assert.equal(named.writer.packet.evidence.minute, 741)
  assert.equal(named.writer.packet.evidence.day, 1)
  assert.equal(boardToday.question.kind, 'order')
  assert.equal(boardToday.second, 3)
  const nobody = await pauseTalk('Đầu ca em có thấy anh hông?')
  assert.equal(nobody.turns.at(-1).steps[0].decision, 'no_evidence')
  await journal.getByText('Vy im lặng.', { exact: true }).waitFor()
  await label('Người nghe tại đây').selectOption({ label: 'Chị Lan' })
  assert.match(await label('Lời nói tại đây').getAttribute('placeholder'), /Chào chị/)
  await label('Lời nói tại đây').fill('"Đầu ca chị có thấy em hông?"')
  const question = (await post('Gửi lời', '/schedule/speech')).schedule
  assert.equal(question.due, 8)
  await page.reload()
  await panel.getByText(/Còn 2 giây tới lượt đáp/).waitFor()
  assert.ok(await button('Mua một phần').isDisabled())
  assert.ok(await label('Người nghe tại đây').isDisabled())
  const witness = (await post('Đợi 3 giây', '/schedule/speech')).schedule
  const atStart = witness.turns.at(-1).steps.at(-1)
  assert.equal(atStart.writer.packet.evidence.kind, 'cover_present')
  assert.equal(atStart.writer.packet.evidence.minute, 720)
  assert.equal(atStart.speech.at, 8)
  assert.equal(witness.second, 9)
  await journal.getByText(atStart.speech.words, { exact: true }).waitFor()
  await panelShot('pause')
  await label('Người nghe tại đây').selectOption({ label: 'Vy' })
  const secondHand = await pauseTalk('Đầu ca em có thấy anh hông?')
  const heard = secondHand.turns.at(-1).steps.at(-1)
  assert.equal(heard.decision, 'arrival_report')
  assert.match(heard.speech.words, /nghe chị Lan nói đầu ca có thấy anh/)
  assert.deepEqual(heard.writer.packet.evidence, {
    source: 'Chị Lan',
    kind: 'reported_seen',
    channel: 'speech',
    day: 2,
    minute: 760,
    second: 8,
  })
  await page.reload()
  await journal.getByText(heard.speech.words, { exact: true }).waitFor()
  const checked = await pauseTalk('Sao biết vậy?')
  const attribution = checked.turns.at(-1).steps.at(-1)
  assert.equal(attribution.decision, 'arrival_report_source')
  assert.deepEqual(attribution.writer.packet.evidence, heard.writer.packet.evidence)
  assert.match(attribution.speech.words, /nghe chị Lan nói/)
  await panelShot('report')
  const ordered = await chooseDay('Mua một phần')
  assert.equal(ordered.second, 15)
  assert.equal(ordered.actions.at(-1).second, 15)
  assert.equal(ordered.cash, 170000)
  const paid = await chooseDay('Mời ăn chung')
  assert.equal(paid.commitment, 'kept')
  assert.equal(paid.body.activity, 'rest')
  assert.equal(paid.cash, 305000)
  assert.equal(paid.minute, 1140)
  await panel.getByText(/405 phút làm việc/).waitFor()
  await panelShot('paid')
  await click('Trò chuyện tại đây')
  assert.equal(await label('Người nghe tại đây').locator('option').count(), 1)
  await click('Cuối ca chị có thấy em hông?')
  const evening = (await post('Gửi lời', '/schedule/speech')).schedule
  const atEnd = evening.turns.at(-1).steps.at(-1)
  assert.equal(atEnd.writer.packet.evidence.kind, 'present')
  assert.equal(atEnd.writer.packet.evidence.minute, 1140)
  for (const entry of [named, atStart, heard, attribution, atEnd]) {
    assert.doesNotMatch(
      JSON.stringify(entry.writer.packet),
      /phỏng vấn|Đà Nẵng|cover_request|305000|meal_price/,
    )
    console.log(
      'Day two',
      entry.writer.packet.time,
      entry.speech.words,
      entry.writer.source,
      entry.writer.duration_ms + ' ms',
    )
  }
  await page.setViewportSize({ width: 1360, height: 940 })
  await panelShot('checkout')
  await page.setViewportSize({ width: 390, height: 940 })
  await chooseDay('Về nhà')
  const finished = await chooseDay('Nghỉ ngơi')
  assert.equal(finished.question, null)
  assert.equal(finished.minute, 1260)
  await click('Luồng dữ liệu')
  await label('Góc nhìn sinh hoạt').selectOption({ label: 'Chị Lan' })
  const seen = panel.locator('.day-observed')
  await seen.getByText(/Huy có mặt cuối ca/).waitFor()
  const heardDuringDay = panel.locator('.day-heard')
  await heardDuringDay.getByText(/19:00:02/).waitFor()
  const trace = panel.locator('.day-trace')
  await trace.locator('summary').first().click()
  await trace.locator(':scope > details').nth(4).locator('summary').first().click()
  await trace.getByText('Nghe kể · Chị Lan · Ngày 2 · 12:40:08', { exact: true }).first().waitFor()
  await trace.locator('summary').first().click()
  assert.doesNotMatch(await seen.innerText(), /phỏng vấn|Đà Nẵng|405 phút|305.000/)
  await label('Góc nhìn sinh hoạt').selectOption({ label: 'Vy' })
  await seen.locator('li').first().waitFor()
  await heardDuringDay.getByText(/12:40:08/).waitFor()
  assert.doesNotMatch(await heardDuringDay.innerText(), /19:00:02|Cuối ca/)
  await label('Góc nhìn sinh hoạt').selectOption({ label: 'Mai' })
  await heardDuringDay.getByText('Chưa nghe câu nào.').waitFor()
  await label('Góc nhìn sinh hoạt').selectOption({ label: 'Vy' })
  await seen.locator('li').first().waitFor()
  assert.doesNotMatch(await seen.innerText(), /Huy có mặt|phỏng vấn|Đà Nẵng|Đã làm xong ca thay/)
  await click('Xem lại lời thoại')
  await journal.getByText(/12:21:00 · Bảng phân ca ngày 2 ghi tên Huy/).waitFor()
  assert.equal(await label('Lời của bạn').count(), 0)
  await click('Trở lại sinh hoạt')
  await panel.getByText(/Đã đến 21:00 ngày 2/).waitFor()
  await openAt(739, 'Huy', 'Vy')
  await beginDay()
  const atHome = await chooseDay('Ở nhà')
  assert.equal(atHome.minute, 760)
  assert.equal(atHome.question.kind, 'order')
  assert.equal(atHome.commitment, 'confirmed')
  const absent = await chooseDay('Không mua')
  assert.equal(absent.commitment, 'missed')
  assert.equal(absent.records.find((r) => r.kind === 'missed').minute, 1140)
  assert.equal(absent.cash, 195000)
  assert.equal(
    absent.records.some((r) => r.day === 2 && r.kind === 'wages'),
    false,
  )
  await click('Luồng dữ liệu')
  await label('Góc nhìn sinh hoạt').selectOption({ label: 'Chị Lan' })
  await seen.getByText(/Chưa thấy Huy lúc bắt đầu ca/).waitFor()
  assert.doesNotMatch(await seen.innerText(), /Ở nhà|phỏng vấn|Đà Nẵng|Huy có mặt cuối ca/)
  await page.setViewportSize({ width: 1360, height: 940 })
  await panelShot('absent')
  await page.setViewportSize({ width: 390, height: 940 })
  console.log('Overnight reload, attendance, absence, private receipts and archived speech passed')
  await openAt(726, 'Mai', 'Vy')
  await label('Lời của bạn').fill('*Đợi 15 phút.*')
  await post('Gửi', '/turns')
  const submission = await post('Đọc tin', '/turns')
  assert.equal(submission.choice.kind, 'submission')
  await page.reload()
  await button('Gửi quản lý duyệt').waitFor()
  await post('Không gửi', '/turns')
  const noReview = await post('Làm tiếp', '/turns')
  assert.equal(noReview.choice, null)
  await click('Luồng dữ liệu')
  await label('Góc nghe').selectOption({ label: 'Chị Lan' })
  await shiftLog.getByText('Chưa có ghi nhận.').waitFor()
  await click('Luồng dữ liệu')
  await openAt(732, 'Chị Lan', 'Huy')
  await label('Lời của bạn').fill('*Đợi 5 phút.*')
  const manager = await post('Gửi', '/turns')
  assert.equal(manager.choice.kind, 'review')
  assert.doesNotMatch(JSON.stringify(manager), /phỏng vấn|Đà Nẵng/)
  await post('Không duyệt', '/turns')
  await post('Làm tiếp', '/turns')
  await click('Luồng dữ liệu')
  await shiftLog.getByText(/Chưa được duyệt/).waitFor()
  await label('Góc nghe').selectOption({ label: 'Vy' })
  await shiftLog.getByText('Chưa có ghi nhận.').waitFor()
  await click('Luồng dữ liệu')
  console.log('Worker withheld submission, manager refused, board unchanged')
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
