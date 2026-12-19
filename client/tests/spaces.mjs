import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1390, height: 876 } })
page.setDefaultTimeout(14000)
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const shot = (kind) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/spaces-' + kind + '.png', import.meta.url)),
  })
const mai = 'resident_01',
  huy = 'resident_03'
async function run(name, raw, reason = null) {
  if (raw) await field('Lượt nhập vai').fill(raw)
  const ready = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 100000 },
  )
  await button(name || 'Thực hiện lượt').click()
  const v = await (await ready).json()
  assert.equal(v.reason, reason, JSON.stringify([v.reason, v.trace?.at(-1)]))
  assert.equal(v.status, reason ? 'paused' : 'done')
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
async function memories(v, person) {
  const r = await page.request.get(
    new URL('/api/play/' + v.id + '/memories/' + person, page.url()).href,
  )
  return r.json()
}

try {
  await page.goto('http://127.0.0.1:8781/')
  await button('Chơi ngay · Bàn sát cửa').click()
  await button('Đang ở Cửa quán').waitFor()
  assert.ok(await button('Không thể vào Kho riêng').isDisabled())
  const missing = await run(
    null,
    '*Tôi cầm ly nước trên bàn lên uống.* "Để em mời anh."',
    'no_water',
  )
  assert.equal(missing.revision, 0)
  assert.equal(missing.table.water, 0)
  assert.equal(missing.water.rice_shop, 2)
  await field('Lượt nhập vai').fill('')
  const route = await run('Đi tới Bàn sát cửa')
  assert.deepEqual(route.trace[0].route.zones, ['entrance', 'counter', 'window'])
  assert.equal(route.elapsed, 727)
  assert.equal(route.residents.find((p) => p.id === huy).zone, 'window')
  const question = await run(null, '"Anh Huy ơi, trên bàn còn mấy ly nước?"')
  assert.match(question.feed.at(-1).text, /1 ly nước/)
  assert.equal(question.feed.at(-1).source, huy)
  assert.equal(question.trace[0].considered[0].resolution, 'table')
  assert.ok(!(await memories(question, mai)).some((e) => e.text.includes('ly nước')))
  console.log('Table', question.trace[0].calls.at(-1).reported_model, question.feed.at(-1).text)
  await button('Luồng xử lý').click()
  const tray = page.getByRole('button', { name: /^Trên bàn/ })
  await tray.click()
  await button('Cầm ly nước').waitFor()
  await shot('desktop')
  const taken = await run('Cầm ly nước')
  assert.equal(taken.glass, 'full')
  await run('Uống nước')
  const poured = await run('Rót nước')
  assert.equal(poured.table.refills, 0)
  assert.equal(poured.glass, 'full')
  await run('Uống nước')
  const empty = await run('Đặt ly xuống')
  assert.equal(empty.table.empty, 1)
  const held = await run('Cầm Thực đơn')
  assert.equal(held.table.held.id, 'menu')
  await page.reload()
  await button('Đang ở Bàn sát cửa').waitFor()
  const walk = await run('Đi tới Quầy cơm')
  assert.equal(walk.table.held.id, 'menu')
  await tray.click()
  const placed = await run('Đặt Thực đơn xuống')
  assert.equal(placed.table.objects[0].id, 'menu')
  assert.ok((await memories(placed, mai)).some((e) => e.kind === 'put_item'))
  assert.ok(!(await memories(placed, huy)).some((e) => e.kind === 'put_item'))
  await page.setViewportSize({ width: 390, height: 844 })
  const seen = await run('Xem Thực đơn')
  assert.match(seen.feed.at(-1).text, /canh chua/)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await shot('mobile')
  await page.setViewportSize({ width: 1350, height: 880 })
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await button('Chơi ngay · Bàn sát cửa').click()
  await run('Đi tới Bàn sát cửa')
  await button('Soạn lượt chờ đến khi Huy rời bàn').click()
  const left = await run(null, null, 'condition')
  assert.equal(left.elapsed, 730)
  assert.equal(left.residents.find((r) => r.id === huy).next_zone, 'counter')
  assert.equal(left.trace[0].calls.length, 0)
  await page.reload()
  await button('Soạn lượt chờ Huy quay lại').click()
  const back = await run(null, null, 'condition')
  assert.equal(back.elapsed, 735)
  assert.equal(back.residents.find((r) => r.id === huy).zone, 'window')
  const trip = back.trace[0].indoor
  const drank = trip.find((e) => e.kind === 'drink')
  assert.deepEqual(drank.witnesses, [huy])
  assert.deepEqual(drank.after, { water: 0, empty: 1, refills: 2 })
  assert.ok(!back.feed.some((e) => e.zone === 'water'))
  const seenByMai = (await memories(back, mai)).filter((e) => e.source === huy && e.at >= 730)
  assert.deepEqual(
    seenByMai.map((e) => e.zone),
    ['counter', 'counter', 'counter', 'counter'],
  )
  assert.equal(back.trace[0].calls.length, 0)
  console.log('Round trip', trip.map((e) => e.at + ' ' + e.kind + ' ' + e.zone).join(', '))
  await button('Luồng xử lý').click()
  await page.getByText('Ly đầy 1 → 0 · Ly rỗng 0 → 1').waitFor()
  await shot('trip')
  await button('Soạn câu hỏi xem Huy vừa đi đâu').click()
  const why = await run(null)
  const own = why.trace[0].considered[0]
  assert.equal(own.resolution, 'recent_trip')
  if (own.move === 'reply') {
    assert.equal(own.recalled.channel, 'experience')
    assert.match(why.feed.at(-1).text, /uống/)
  }
  console.log('Huy', own.move, why.feed.at(-1).text)
  const after = await run(null, '"Anh Huy ơi, trên bàn còn mấy ly nước?"')
  assert.equal(after.trace[0].considered[0].resolution, 'table')
  assert.match(after.feed.at(-1).text, /1 ly nước/)
  console.log('Back at the window', after.feed.at(-1).text)
  await run('Đi tới Quầy cơm')
  const witness = await run(null, '"Chị Mai ơi, nãy anh Huy đi đâu vậy?"')
  const report = witness.trace[0].considered[0]
  assert.equal(report.resolution, 'recent_trip')
  if (report.move === 'reply') {
    assert.equal(report.recalled.channel, 'sighting')
    assert.match(witness.feed.at(-1).text, /đi ngang/)
    assert.doesNotMatch(witness.feed.at(-1).text, /nước|uống/i)
  }
  console.log('Mai', report.move, witness.feed.at(-1).text)
  await shot('sighting')
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await page.getByRole('link', { name: 'Tạo thế giới' }).click()
  await page.getByText(/Địa điểm và đường đi ·/).click()
  await page.getByText(/Chia khu và đặt đồ ·/).click()
  await button('Tạo khu lối vào').click()
  await button('+ Thêm khu').click()
  await field('Tên khu').fill('Sân sau')
  await field('Ly nước trên bàn').fill('2')
  await field('Số ly còn rót được từ bình').fill('3')
  await button('Chỗ uống nước giữa ca').click()
  await page.locator('.zone-editor').getByRole('button', { name: 'Huy', exact: true }).click()
  await button('Thêm đồ vật').click()
  await field('Tên đồ vật').fill('Quạt giấy')
  await field('Khi xem kỹ').fill('Có in hình con cò.')
  await button('Chỉ để xem').click()
  await shot('editor')
  await button('Tạo thế giới').click()
  await button('Vào vai Vy').click()
  const created = await run('Đi tới Sân sau')
  assert.ok(created.package.places[0].zones[1].water_point)
  assert.equal(created.table.water, 2)
  assert.equal(created.table.refills, 3)
  assert.equal(
    created.residents.find((p) => p.id === huy).zone,
    created.residents.find((p) => p.id === created.actor).zone,
  )
  assert.equal(created.table.objects[0].name, 'Quạt giấy')
  assert.ok(created.table.objects[0].portable)
  const ready = await run(null, '*Tôi cầm ly nước lên uống.* *Tôi đặt ly xuống.*')
  assert.equal(ready.table.empty, 1)
  const request = await run(null, '"Anh Huy ơi, rót giùm em ly nước nha?"')
  const move = request.trace[0].considered[0].move
  console.log('Refill choice', move, request.feed.at(-1).text)
  if (move === 'refill') {
    assert.equal(request.table.empty, 0)
    assert.equal(request.table.water, 2)
    assert.equal(request.table.refills, 2)
    assert.equal(request.trace[0].calls.length, 1)
    assert.equal(request.feed.at(-1).source, huy)
  } else {
    assert.deepEqual(request.table, ready.table)
  }
  await button('Luồng xử lý').click()
  await shot('help')
  assert.deepEqual(errors, [])
  console.log(
    'Graph, table, service constraints, reload, private observations, mobile layout and custom creation passed',
  )
} catch (e) {
  await shot('error')
  throw e
} finally {
  await browser.close()
}
