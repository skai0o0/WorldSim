// Exercise the export in memory. No ratings from this test enter trial results.
import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('request', (r) => {
    if (r.url().startsWith('http')) errors.push(r.url())
  })
  const first = new Set()
  for (let reader = 1; reader <= 3; reader++) {
    await page.goto(
      new URL('../../.local/reader-review/reader-' + reader + '.html', import.meta.url).href,
    )
    first.add(await page.locator('#context').innerText())
    assert.equal(await page.locator('select').count(), 5)
    assert(!/local_model|approved_line|"answer":/.test(await page.content()))
    await page.click('#save')
    assert.match(await page.locator('#error').innerText(), /chấm đủ/)
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
      false,
    )
    await page.evaluate(() => {
      for (let i = 0; i < 84; i++) {
        for (const select of document.querySelectorAll('select')) {
          select.value = 3
          select.dispatchEvent(new Event('change'))
        }
        if (i >= 60) document.querySelector('[name=voice]').click()
        if (i < 83) document.querySelector('#next').click()
      }
    })
    const download = page.waitForEvent('download')
    await page.click('#save')
    const file = await download
    const chunks = []
    for await (const part of await file.createReadStream()) chunks.push(part)
    const data = JSON.parse(Buffer.concat(chunks).toString())
    assert.equal(data.reader, reader)
    assert.equal(Object.keys(data.answers).length, 84)
  }
  assert.equal(first.size, 3)
  assert.deepEqual(errors, [])
  console.log(
    'Three offline reader forms passed, 84 fields per form, synthetic responses discarded.',
  )
} finally {
  await browser.close()
}
