import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1340, height: 820 } })
const errors = []
page.setDefaultTimeout(14000)
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const shot = async (name) => {
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({
    path: fileURLToPath(new URL('../../.local/play-' + name + '.png', import.meta.url)),
  })
}
const response = (part) =>
  page.waitForResponse((r) => r.request().method() === 'POST' && r.url().endsWith(part), {
    timeout: 85000,
  })
async function act(raw, buttonToClick) {
  const ready = response('/commands')
  if (raw) await page.getByLabel('Lượt nhập vai').fill(raw)
  await (buttonToClick ?? button('Thực hiện lượt')).click()
  const result = await (await ready).json()
  assert.equal(result.status, 'done', JSON.stringify([result.reason, result.remaining]))
  await page
    .getByText('Đã lưu · ' + result.revision, { exact: false })
    .first()
    .waitFor({ state: 'attached' })
  const last = result.trace.at(-1)
  console.log(
    result.revision,
    result.elapsed,
    last.step,
    last.decision ?? '',
    last.calls[0]?.reported_model ?? '',
    last.calls[0]?.elapsed_ms ?? '',
  )
  return result
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await button('Vào vai Vy').waitFor()
  await shot('start')
  await page.getByRole('link', { name: 'Tạo thế giới' }).click()
  await page.getByLabel('Tên thế giới', { exact: true }).fill('Hẻm bán hoa')
  await button('Tạo thế giới').click()
  await page.getByRole('heading', { name: 'Hẻm bán hoa' }).waitFor()
  await page.getByText('Bối cảnh và giọng nói').click()
  await page.getByLabel('Điều mọi người đều biết').fill('Chợ đầu hẻm đang có hội hoa.')
  await page.getByLabel(/Ghi chú riêng/).fill('Bản ghi riêng của người tạo')
  const ready = response('/api/play')
  await button('Vào vai Vy').click()
  const start = await (await ready).json()
  assert.equal(start.name, 'Hẻm bán hoa')
  const first = await act(
    '"Chị Mai ơi, chiều nay chị có ghé hội hoa không? Em đang kiếm một chậu húng quế."',
  )
  assert.equal(first.trace[0].decision, 'reply')
  assert.equal(first.trace[0].audience.length, 4)
  assert.ok(first.trace[0].calls[0].reported_model)
  const second = await act(
    '*Tôi rút điện thoại ra nhắn cho chị Mai.* "Em đặt chậu cây ở sạp số 37, chị đừng nói với ai nha."',
  )
  assert.equal(second.trace.at(-1).audience.length, 2)
  const third = await act('*Tôi mời chị Mai ăn cơm.*')
  assert.equal(third.residents[0].relationship.trust, 61)
  assert.equal(third.meals.rice_shop, 1)
  await shot('shop')
  await button('Ký ức').click()
  const read = page.waitForResponse((r) => r.url().endsWith('/memories/resident_03'))
  await page.getByLabel('Xem cư dân').selectOption('resident_03')
  const seen = await (await read).json()
  assert.ok(seen.some((e) => e.text.includes('húng quế')))
  assert.ok(!seen.some((e) => e.text.includes('37')))
  const trip = await act('', page.getByRole('button', { name: /Chợ đầu hẻm.*9 phút/ }))
  assert.equal(trip.elapsed, third.elapsed + 9)
  await page.getByLabel('Kênh').selectOption('message')
  await page.getByLabel('Người nghe').selectOption('resident_01')
  const remote = await act('"Em quên mất rồi, hồi nãy em nhắn chị đặt cây ở sạp số mấy vậy?"')
  assert.ok(remote.trace[0].memories >= 2)
  console.log('recall', remote.feed.at(-1).text)
  assert.equal(remote.trace[0].decision, 'reply')
  assert.match(remote.feed.at(-1).text, /37|ba mươi bảy/i)
  await button('Luồng xử lý').click()
  await shot('trace')
  await page.reload()
  await page.getByText('Đã lưu · ' + remote.revision, { exact: false }).waitFor()
  await page.getByRole('log').getByText(remote.feed.at(-1).text, { exact: true }).last().waitFor()
  const day = await act('*Tôi chờ 24 giờ.*')
  assert.equal(day.elapsed, remote.elapsed + 1440)
  await page.setViewportSize({ width: 390, height: 844 })
  await shot('mobile')
  await button('Mở bản đồ').click()
  await button('Đóng bản đồ').click()
  await button('Mở thẻ cư dân').click()
  await button('Đóng thẻ').click()
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth))
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await page.getByRole('link', { name: /Hẻm bán hoa/ }).click()
  await page.getByText('Đã lưu · ' + day.revision, { exact: false }).waitFor({ state: 'attached' })
  await page.setViewportSize({ width: 1340, height: 820 })
  await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  await page.getByRole('link', { name: 'Tạo thế giới' }).click()
  await button('Sửa JSON').click()
  const data = page.getByLabel(/Dữ liệu đầy đủ/)
  const pkg = JSON.parse(await data.inputValue())
  pkg.name = 'Bến Gió'
  pkg.people = [
    {
      ...pkg.people[0],
      id: 'potter',
      name: 'Trâm',
      work: 'studio',
      home: 'loft',
      job: 'Nặn gốm',
      goal: 'Làm một bộ ấm trà',
    },
    {
      ...pkg.people[1],
      id: 'painter',
      name: 'Linh',
      work: 'studio',
      home: 'loft',
      job: 'Vẽ men',
      goal: 'Thử men màu xanh ngọc',
    },
  ]
  pkg.places = [
    { id: 'studio', name: 'Xưởng gốm', walk: 2, meals: 3 },
    { id: 'loft', name: 'Gác nhỏ', walk: 3, meals: 1 },
  ]
  pkg.bonds = [
    { actor: 'painter', target: 'potter', kind: 'colleague', own: 'em', other: 'chị' },
    { actor: 'potter', target: 'painter', kind: 'colleague', own: 'chị', other: 'em' },
  ]
  pkg.boards = []
  pkg.exchange = null
  pkg.report = null
  await data.fill(JSON.stringify(pkg))
  await button('Tạo thế giới').click()
  await page.getByRole('button', { name: /^Trâm/ }).click()
  await page.getByText('Ly nước có sẵn trên bàn').click()
  await page.getByRole('spinbutton', { name: 'Xưởng gốm' }).fill('1')
  await button('Vào vai Trâm').click()
  const glass = await act('*Tôi cầm ly nước trên bàn lên uống.*')
  assert.equal(glass.glass, 'empty')
  assert.equal(glass.water.studio, 0)
  const chat = await act('*Tôi đặt ly xuống.* "Linh ơi, bộ ấm này em định vẽ màu gì?"')
  assert.equal(chat.actor, 'potter')
  assert.equal(chat.trace.at(-1).speaker, 'painter')
  assert.equal(chat.trace.at(-1).decision, 'reply')
  console.log('custom world', chat.feed.at(-1).text)
  await shot('studio')
  const loft = await act('', page.getByRole('button', { name: /Gác nhỏ.*5 phút/ }))
  assert.equal(loft.elapsed, chat.elapsed + 5)
  assert.equal(loft.residents[0].place, 'loft')
  assert.deepEqual(errors, [])
  console.log('Live play, creator, local model, privacy, memory, travel, day, reload, mobile OK')
} finally {
  await browser.close()
}
