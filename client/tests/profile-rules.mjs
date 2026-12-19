import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1410, height: 910 } })
page.setDefaultTimeout(15000)
const errors = []
let conflict = false
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (conflict && r.url().endsWith('/preview-rules') && r.status() === 422) return
  if (r.status() >= 400) errors.push([r.url(), r.status()])
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const open = () => page.getByText(/^Luật áp dụng cho cư dân/).click()
const preview = page.getByRole('region', { name: 'Xem trước tác động' })
const shot = async (name) => {
  await page.screenshot({
    path: fileURLToPath(new URL('../../.local/rules-' + name + '.png', import.meta.url)),
  })
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
}
const post = (path) =>
  page.waitForResponse((r) => r.request().method() === 'POST' && r.url().endsWith(path), {
    timeout: 95000,
  })
async function save(label) {
  const pending = post('/api/worlds')
  await button(label).click()
  const world = await (await pending).json()
  assert.ok(world.id, JSON.stringify(world.detail))
  await page.waitForURL('**/#play/world/' + world.id)
  await button('Vào vai Vy').waitFor()
  return world.id
}
try {
  await page.goto('http://127.0.0.1:8781/#create')
  await open()
  await button('Thử hai luật mẫu').click()
  await preview.getByText(/^4 người/).waitFor()
  await preview
    .getByRole('combobox', { name: 'Kết quả sau tất cả các luật' })
    .selectOption('resident_04')
  await preview.getByText('19:30', { exact: true }).waitFor()
  assert.match(await preview.innerText(), /Tạp dề màu gạch/)
  assert.match(await preview.innerText(), /Thay cho Ca chung/)
  await page.locator('.profile-rules').evaluate((node) => node.scrollIntoView())
  await shot('desktop')
  await page.getByRole('combobox', { name: 'Chọn luật' }).selectOption({ index: 1 })
  conflict = true
  await field('Mức ưu tiên').fill('10')
  await page
    .getByRole('alert')
    .filter({ hasText: /Chị Lan.*cùng ưu tiên 10/ })
    .waitFor()
  await field('Mức ưu tiên').fill('30')
  await preview.getByText(/^1 người/).waitFor()
  conflict = false
  const parent = await save('Tạo thế giới')
  await page.getByRole('link', { name: /Tạo nhánh để sửa luật/ }).click()
  await page.getByText(/^Cư dân và lịch làm/).click()
  await button('Thêm cư dân').click()
  await field('Tên gọi').fill('Duyên')
  await open()
  await preview.getByText(/^5 người/).waitFor()
  assert.match(await preview.innerText(), /17:00 → 18:00/)
  await page.setViewportSize({ width: 390, height: 844 })
  await preview.evaluate((node) => node.scrollIntoView({ block: 'center' }))
  await shot('mobile')
  await page.setViewportSize({ width: 1410, height: 910 })
  const child = await save('Lưu nhánh mới')
  assert.notEqual(parent, child)
  const original = await (
    await page.request.get(new URL('/api/worlds/' + parent, page.url()).href)
  ).json()
  assert.equal(original.package.people.length, 6)
  const pending = post('/api/play')
  await button('Vào vai Vy').click()
  const start = await (await pending).json()
  const hire = start.package.people.find((p) => p.name === 'Duyên')
  assert.equal(hire.finish, 1020)
  assert.equal(start.rulings[hire.id].find((r) => r.field === 'finish').value, 1080)
  assert.match(start.residents.find((p) => p.id === hire.id).outfit, /Tạp dề màu gạch/)
  await field('Người nghe').selectOption(hire.id)
  await field('Lượt nhập vai').fill('"Duyên ơi, bữa nay mấy giờ tan ca?"')
  const reply = post('/commands')
  await button('Thực hiện lượt').click()
  const v = await (await reply).json()
  console.log(v.status, v.trace[0]?.speaker === hire.id, v.feed.at(-1)?.text)
  assert.equal(v.status, 'done', v.reason)
  assert.equal(v.trace[0].speaker, hire.id)
  assert.match(v.feed.at(-1).text, /6 giờ tối/)
  await page.reload()
  await field('Xem cư dân').selectOption(hire.id)
  await page.getByText(/^Luật đang áp dụng/).click()
  assert.match(await page.locator('.rule-impact').innerText(), /17:00 → 18:00/)
  await page
    .getByText(/08:00 – 18:00/)
    .first()
    .waitFor()
  await shot('card')
  assert.deepEqual(errors, [])
  console.log(
    'Checked per-field overrides, conflict, immutable parent, new hire, live shift and reload.',
  )
} finally {
  await browser.close()
}
