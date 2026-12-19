// A scripted workstation check. Discard all trial forms and downloads.
import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1280, height: 880 },
  reducedMotion: 'reduce',
})
const errors = []
const requests = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('request', (r) => requests.push(r.method() + ' ' + new URL(r.url()).pathname))
page.setDefaultTimeout(6500)
const field = (label) =>
  page
    .getByLabel(label, { exact: true })
    .or(page.getByRole('combobox', { name: label, exact: true }))
const click = (name) => page.getByRole('button', { name, exact: true }).click()
const open = (text) => page.locator('summary').filter({ hasText: text }).first().click()
const wait = (text) => page.getByText(text, { exact: false }).first().waitFor()
const trialUrl = 'http://127.0.0.1:8781/?trial=creator'
const reloadTrial = async () => {
  const count = requests.filter((path) => path.startsWith('POST ')).length
  await page.reload()
  await click('Tiếp tục buổi thử')
  await wait('Đã tiếp tục buổi thử')
  assert.equal(requests.filter((path) => path.startsWith('POST ')).length, count)
}
async function teamFeedback() {
  await open('Ghi nhận xét')
  assert.equal(await page.locator('.life-trial textarea').inputValue(), '')
  assert.equal(await field('Bạn tham gia dự án này thế nào?').inputValue(), '')
  await field('Bạn tham gia dự án này thế nào?').selectOption('team')
  await field('Bạn có nhờ hỗ trợ kỹ thuật không?').selectOption('none')
}
page.on('dialog', (dialog) => dialog.accept())
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/' + name + '.png', import.meta.url)),
    fullPage: true,
  })
async function download(button) {
  const ready = page.waitForEvent('download')
  await click(button)
  const file = await ready
  const chunks = []
  for await (const part of await file.createReadStream()) chunks.push(part)
  return JSON.parse(Buffer.concat(chunks).toString())
}
async function create(status) {
  const ready = page.waitForResponse(
    (r) => r.url().endsWith('/api/worlds') && r.request().method() === 'POST',
  )
  await click('Tạo thế giới')
  const response = await ready
  assert.equal(response.status(), status)
  return response.json()
}
async function run() {
  await wait('Một ngày chưa bắt đầu')
  await field('Số ngày chạy thêm').selectOption('2')
  await click('Chạy thêm')
  await wait('Nhật ký ngày 2')
  await wait('Chưa xác minh')
  const verified = page.waitForResponse((r) => r.url().includes('/replay?start=0'))
  await click('Phát lại')
  await wait('Khớp 3 mốc')
  return (await verified).json()
}
try {
  await page.goto(trialUrl)
  await click('Bắt đầu buổi thử')
  await open('Ghi nhận xét')
  await field('Bạn tham gia dự án này thế nào?').selectOption('team')
  await field('Bạn có nhờ hỗ trợ kỹ thuật không?').selectOption('engineering')
  assert.ok(await page.getByRole('button', { name: 'Tải phiếu dở dang' }).isDisabled())
  await page.locator('.life-trial textarea').fill('Kiểm thử tự động')
  assert.equal((await download('Tải phiếu dở dang')).world, null)
  await wait('Bạn vừa tải phiếu dở dang')
  await open('Ghi nhận xét')
  await field('Tên thế giới').fill('Xưởng in cuối ngõ')
  await field('Ngày đầu').fill('2026-07-06')
  await field('Tên địa điểm').fill('Nhà trọ')
  await field('Địa điểm').selectOption('1')
  await field('Tên địa điểm').fill('Xưởng in')
  await click('Thêm địa điểm')
  await field('Tên địa điểm').fill('Nhà dì Tư')
  await click('Thêm địa điểm')
  await click('Bỏ địa điểm')
  assert.ok(await page.getByRole('button', { name: 'Bỏ địa điểm' }).isDisabled())
  await field('Tên gọi').fill('Hạnh')
  await field('Công việc').fill('Sắp chữ')
  await field('Tuổi').fill('17')
  await create(422)
  await wait('Cư dân · 1 · Tuổi · Tối thiểu 18')
  await field('Tuổi').fill('24')
  await field('Cư dân').selectOption('1')
  await field('Tên gọi').fill('Tâm')
  await field('Ngày nghỉ').selectOption('1')
  await field('Công việc').fill('Đóng sách')
  await click('Thêm cư dân')
  await field('Tên gọi').fill('Dì Tư')
  await field('Nơi ở').selectOption({ label: 'Nhà dì Tư' })
  await field('Vai trò').selectOption('manager')
  await field('Công việc').fill('Quản lý xưởng')
  await click('Thêm cư dân')
  await click('Bỏ cư dân')
  await open('Quan hệ và xưng hô')
  await open('Đổi ca và quyền xem bảng')
  await click('Thêm đề nghị đổi ca')
  await field('Lý do riêng').fill('Đưa ba đi khám')
  await click('Thêm luật bảng ca')
  await page.getByLabel(/Bảng ca ·/).selectOption('managers')
  await create(422)
  await wait('Thêm cách xưng hô cả hai chiều')
  for (const [index, own, other] of [
    [0, 'em', 'anh'],
    [1, 'anh', 'em'],
  ]) {
    const row = page.locator('.life-direction').nth(index)
    await row.getByRole('button', { name: 'Đặt xưng hô' }).click()
    await row.getByLabel('Xưng').fill(own)
    await row.getByLabel('Gọi').fill(other)
  }
  await open('Lời kể về khoản vay')
  await click('Thêm lời kể')
  await field('Tin nhắn từ hôm trước').selectOption('promise')
  await field('Số tiền được nhắc (đ)').fill('6000000')
  assert.equal(await field('Số tiền trong tin cũ (đ)').inputValue(), '5000000')
  for (const width of [320, 390, 820, 1280]) {
    await page.setViewportSize({ width, height: 900 })
    assert.ok(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      'overflow ' + width,
    )
  }
  await shot('creator-form')
  const world = await create(201)
  const verification = await run()
  await open('Ghi nhận xét')
  await wait('Phiếu đã thay đổi')
  const receipt = await download('Tải phiếu nhận xét')
  await wait('Kiểm tra tệp creator-review.json')
  await page.locator('.life-trial textarea').fill('Đã sửa nhận xét thử nghiệm.')
  await wait('Phiếu đã thay đổi')
  const updated = await download('Tải phiếu nhận xét')
  assert.equal(updated.note, 'Đã sửa nhận xét thử nghiệm.')
  assert.deepEqual(updated.world, receipt.world)
  await wait('Kiểm tra tệp creator-review.json')
  assert.equal(receipt.role, 'team')
  assert.equal(receipt.recoveries, 0)
  assert.equal(receipt.world.final_hash, verification.checkpoints.at(-1))
  assert.equal(receipt.world.version, world.version)
  assert.equal(receipt.world.places, 3)
  assert.equal(receipt.world.people, 3)
  assert.equal(receipt.world.bonds, 2)
  assert.doesNotMatch(JSON.stringify(receipt), /Hạnh|Tâm|Nhà trọ|khám|6000000|5000000|Xưởng/)
  const stored = await page.evaluate(() => sessionStorage.getItem('worldsim.creator.v1'))
  assert.doesNotMatch(stored, /Hạnh|Xưởng|khám|thử nghiệm|engineering|team|checkpoints/)
  await reloadTrial()
  await wait('Nhật ký ngày 2')
  await wait('Xem nhật ký rồi chọn Phát lại từ đầu ở cuối trang.')
  await teamFeedback()
  const partial = await download('Tải phiếu dở dang')
  assert.equal(partial.recoveries, 1)
  assert.ok(partial.elapsed_seconds >= updated.elapsed_seconds)
  assert.equal(partial.world.final_hash, null)
  await click('Phát lại')
  await wait('Khớp 3 mốc')
  const recovered = await download('Tải phiếu nhận xét')
  assert.deepEqual(recovered.world, updated.world)
  const extra = await page.request.post('http://127.0.0.1:8781/api/worlds/' + world.id + '/runs', {
    data: { id: crypto.randomUUID(), expected_revision: 2, days: 1 },
  })
  assert.equal(extra.status(), 200)
  const unexpected = []
  const capture = (download) => unexpected.push(download)
  page.on('download', capture)
  await click('Tải phiếu nhận xét')
  await wait('Thế giới đã thay đổi')
  await wait('Nhật ký ngày 3')
  await wait('Xem nhật ký rồi chọn Phát lại từ đầu ở cuối trang.')
  page.off('download', capture)
  assert.equal(unexpected.length, 0)
  await click('Phát lại')
  await wait('Khớp 4 mốc')
  const latest = await download('Tải phiếu nhận xét')
  assert.equal(latest.world.days, 3)
  assert.equal(latest.world.checkpoints, 4)
  assert.notEqual(latest.world.final_hash, receipt.world.final_hash)
  assert.ok(!requests.some((path) => /conversations|GET \/api\/worlds$/.test(path)))
  await page.goto('http://127.0.0.1:8781/#worlds')
  await wait('Nhật ký ngày 3')
  await open('Phiên bản và lịch sử chạy')
  const pkg = await download('Tải bối cảnh')
  assert.equal(pkg.boards[0].audience, 'managers')
  assert.equal(pkg.prior_message.amount, 5000000)
  assert.equal(pkg.report.amount, 6000000)
  assert.deepEqual(
    pkg.bonds.map((b) => [b.own, b.other]),
    [
      ['em', 'anh'],
      ['anh', 'em'],
    ],
  )
  assert.ok(!('runs' in pkg))
  await click('Tạo mới')
  await page.getByRole('button', { name: /Tự thiết kế/ }).click()
  assert.equal(await field('Tên thế giới').inputValue(), '')
  await click('Sửa JSON')
  await page.locator('.life-editor textarea').fill(JSON.stringify(pkg))
  const restored = await create(201)
  assert.equal(restored.version, world.version)
  assert.notEqual(restored.id, world.id)
  const replay = await run()
  assert.deepEqual(replay, verification)
  await page.goto(trialUrl)
  await click('Bắt đầu buổi mới')
  await field('Tên thế giới').fill('Tiệm gốm')
  await field('Tên địa điểm').fill('Nhà sau')
  await field('Địa điểm').selectOption('1')
  await field('Tên địa điểm').fill('Lò gốm')
  await field('Tên gọi').fill('Mận')
  await field('Cư dân').selectOption('1')
  await field('Tên gọi').fill('Tú')
  await field('Tuổi').fill('17')
  await create(422)
  await wait('Cư dân · 2 · Tuổi · Tối thiểu 18')
  await page.setViewportSize({ width: 320, height: 900 })
  await reloadTrial()
  assert.equal(await field('Tên thế giới').inputValue(), 'Tiệm gốm')
  assert.equal(await field('Tên địa điểm').inputValue(), 'Lò gốm')
  assert.equal(await field('Tên gọi').inputValue(), 'Tú')
  assert.equal(await field('Tuổi').inputValue(), '17')
  await field('Tuổi').fill('30')
  await create(422)
  await wait('Mở mục Quan hệ và xưng hô')
  await open('Quan hệ và xưng hô')
  const first = page.locator('.life-direction').first()
  await first.getByRole('button', { name: 'Đặt xưng hô' }).click()
  await first.getByLabel('Xưng').fill('mình')
  await first.getByLabel('Gọi').fill('bạn')
  await reloadTrial()
  await open('Quan hệ và xưng hô')
  assert.equal(await first.getByLabel('Xưng').inputValue(), 'mình')
  assert.equal(await first.getByLabel('Gọi').inputValue(), 'bạn')
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await shot('creator-recovered')
  // Lose a request first, then lose the response to an explicit retry.
  const pottery = await create(201)
  await wait('Một ngày chưa bắt đầu')
  const runPath = '**/api/worlds/' + pottery.id + '/runs'
  const worldPath = 'http://127.0.0.1:8781/api/worlds/' + pottery.id
  await field('Số ngày chạy thêm').selectOption('1')
  let command
  await page.route(
    runPath,
    async (route) => {
      command = route.request().postDataJSON()
      await route.abort()
    },
    { times: 1 },
  )
  await click('Chạy thêm')
  await wait('Chưa xác nhận được kết quả')
  await reloadTrial()
  await wait('Một ngày chưa bắt đầu')
  await wait('Đang chờ xác nhận lần chạy')
  assert.equal((await (await page.request.get(worldPath)).json()).runs.length, 0)
  assert.equal(await field('Số ngày chạy thêm').inputValue(), '1')
  await page.route(
    runPath,
    async (route) => {
      assert.deepEqual(route.request().postDataJSON(), command)
      assert.equal((await route.fetch()).status(), 200)
      await route.abort()
    },
    { times: 1 },
  )
  await click('Kiểm tra lại')
  await wait('Chưa xác nhận được kết quả')
  await reloadTrial()
  await wait('Nhật ký ngày 1')
  await click('Phát lại')
  await wait('Khớp 2 mốc')
  await teamFeedback()
  const potteryReview = await download('Tải phiếu nhận xét')
  assert.equal(potteryReview.recoveries, 4)
  assert.equal(potteryReview.world.days, 1)
  assert.equal((await (await page.request.get(worldPath)).json()).runs.length, 1)
  await page.context().clearCookies()
  await page.reload()
  await click('Tiếp tục buổi thử')
  await wait('Không thể mở buổi thử trong phiên này')
  assert.equal(await page.getByText('Tiệm gốm', { exact: true }).count(), 0)
  assert.equal(await field('Tên gọi').count(), 0)
  console.log(
    'Draft, elapsed time, cross-session isolation, lost response and stale replay checks passed',
  )
  assert.deepEqual(errors, [])
  console.log(
    'Creator checks passed',
    replay.events,
    'events, matching checkpoints',
    replay.checkpoints.length,
  )
} finally {
  if (errors.length) console.error(errors)
  await shot('creator-last')
  await browser.close()
}
