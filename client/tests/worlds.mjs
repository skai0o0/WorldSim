import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'
const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({
  viewport: { width: 1440, height: 960 },
  reducedMotion: 'reduce',
})
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(r.status() + ' ' + r.url())
})
page.setDefaultTimeout(14000)
const click = (name) => page.getByRole('button', { name, exact: true }).click()
const shot = async (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/' + name + '.png', import.meta.url)),
    fullPage: true,
  })
const wait = async (txt) => page.getByText(txt, { exact: false }).first().waitFor()
const loadDay = async (day) => {
  await page.getByLabel('Xem lại ngày').selectOption(String(day))
  await wait('Nhật ký ngày ' + day)
}
const create = async (title, count = 7, button = 'Tạo thế giới') => {
  const res = page.waitForResponse(
    (r) => r.url().endsWith('/api/worlds') && r.request().method() === 'POST',
  )
  await click(button)
  assert.equal((await res).status(), 201)
  await wait('Một ngày chưa bắt đầu')
  await page.getByLabel('Số ngày chạy thêm').selectOption(String(count))
  const run = page.waitForResponse((r) => r.url().endsWith('/runs'))
  await click('Chạy thêm')
  const response = await run
  assert.equal(response.status(), 200)
  console.log(title, await response.json())
  await wait('Nhật ký ngày ' + count)
}
const width = async (w) => {
  await page.setViewportSize({ width: w, height: 900 })
  assert.equal(
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
    false,
    'overflow ' + w,
  )
}
try {
  await page.goto('http://127.0.0.1:8781/')
  await click('Khu phố')
  await wait('Chọn một bối cảnh')
  await page.evaluate(() => document.fonts.ready)
  await shot('world-editor')
  await create('alley')
  await page.getByLabel('Mốc phát lại').selectOption('3')
  await click('Phát lại')
  await wait('Khớp 5 mốc')
  await loadDay(1)
  await wait('Trước đó thấy tên Mai')
  await wait('Chưa xác minh')
  await shot('world-day')
  await page.getByText('Ngữ cảnh của Vy').click()
  await page
    .locator('.life-private pre')
    .filter({ hasText: 'observations' })
    .or(page.locator('.life-private pre').filter({ hasText: 'resident_02' }))
    .first()
    .waitFor()
  assert.doesNotMatch(await page.locator('.life-private pre').innerText(), /phỏng vấn/)
  await page.getByText('Ngữ cảnh của Vy').click()
  const slider = page.getByRole('slider')
  await slider.press('Home')
  await wait('Đang xem 00:00 · 06/07')
  await slider.press('End')
  await wait('Trước đó thấy tên Mai')
  await page.reload()
  await wait('Nhật ký ngày 7')
  await click('Tách nhánh')
  await page.getByLabel(/Bảng ca ·/).selectOption('managers')
  await page.getByLabel('Tin nhắn từ hôm trước').selectOption('promise')
  await create('restricted', 1, 'Lưu nhánh mới')
  await wait('Nhánh này · Chưa thấy lịch')
  await wait('Có tin nhắn xác nhận')
  await shot('world-fork')
  await click('Tạo mới')
  await page.getByRole('button', { name: /Gánh hát/ }).click()
  await page.getByLabel('Tên thế giới').fill('Phòng tập bến sông')
  await create('studio', 2)
  await click('Tạo mới')
  await page.getByRole('button', { name: /Xóm Chợ Cũ/ }).click()
  await create('market', 30)
  await click('Phát lại')
  await wait('Khớp 31 mốc')
  await loadDay(1)
  for (const w of [1024, 820, 768, 390, 320]) {
    await width(w)
    if (w === 390) {
      await shot('world-mobile')
      await click('Cư dân')
      await page.locator('.life-map button').filter({ hasText: 'Huy' }).first().click()
      await wait('Góc nhìn riêng')
      await shot('world-person')
    }
  }
  await click('Tạo mới')
  await wait('Chọn một bối cảnh')
  await width(320)
  await shot('world-editor-mobile')
  assert.deepEqual(errors, [])
  console.log('Worlds passed')
} finally {
  if (errors.length) console.log(errors)
  await shot('world-final')
  await browser.close()
}
