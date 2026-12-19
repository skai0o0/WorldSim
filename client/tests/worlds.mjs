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
  await page.goto('http://127.0.0.1:8781/' + '#chat')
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
  await click('Tách nhánh')
  await page.locator('summary').filter({ hasText: 'Mở cửa trễ' }).click()
  await click('Đặt giờ mở cửa trễ')
  await page.getByLabel('Nơi mở cửa trễ').selectOption('rice_shop')
  await page.getByLabel('Cách kể lại').selectOption('named')
  await page.locator('summary').filter({ hasText: 'Quan hệ và xưng hô' }).click()
  const speaking = page.locator('.life-direction').filter({ hasText: 'Vy nói với Mai' })
  await speaking.locator('summary').click()
  await speaking.getByRole('combobox', { name: 'Hoàn cảnh', exact: true }).selectOption('company')
  await speaking.getByRole('button', { name: 'Đặt riêng cho hoàn cảnh này' }).click()
  await speaking.getByLabel('Gọi trong hoàn cảnh này').fill('chị Mai')
  await create('late opening', 1, 'Lưu nhánh mới')
  const selectPerson = (name) =>
    page.locator('.life-map button').filter({ hasText: name }).first().click()
  await selectPerson('Mai')
  await wait('2 lời kể · 1 nguồn được nêu tên')
  await wait('1 lời kể trùng nguồn')
  await page.locator('.life-private summary').filter({ hasText: 'Ký ức gần đây' }).click()
  await page.locator('.life-private').getByText('có người ở gần · “em / chị Mai”').waitFor()
  await shot('world-origins')
  await slider.fill('480')
  await slider.press('ArrowRight')
  await wait('Đang xem 08:01')
  await selectPerson('Huy')
  await wait('Trước cửa Quán cơm · Chờ mở cửa')
  await shot('world-gate')
  await slider.fill('495')
  await slider.press('ArrowRight')
  await wait('Đang xem 08:16')
  await wait('Quán cơm · Soạn cơm')
  await click('Phát lại')
  await wait('Khớp 2 mốc')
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
