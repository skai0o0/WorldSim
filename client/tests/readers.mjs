// Run the forms offline. Only synthetic responses cross the local test process boundary.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { chromium } from 'playwright-core'

const root = new URL('../../', import.meta.url)
const base = new URL(
  process.argv.includes('--holdout') ? '.local/reader-holdout/' : '.local/reader-review/',
  root,
)
const folder = existsSync(new URL('resumable/reader-1.html', base))
  ? new URL('resumable/', base)
  : base
const responses = []
function evaluateReturns(adjudication = null) {
  const python = fileURLToPath(
    new URL(process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python', root),
  )
  const result = spawnSync(
    python,
    [
      '-B',
      '-X',
      'utf8',
      '-c',
      String.raw`
import json, sys
from pathlib import Path
from scripts.reader_trial import archived_round, score
from scripts.reader_forms import review_form, render

responses, resolution = json.load(sys.stdin)
forms, keys, legacy = archived_round(Path(sys.argv[1]))
summary = score(keys, responses, forms=forms, legacy=legacy, adjudication=resolution)
if resolution is None:
    page, _ = review_form(forms, responses, summary["review_index"])
    print(render(page))
else:
    print(json.dumps(summary["adjudicated"]))
`,
      fileURLToPath(base),
    ],
    {
      cwd: root,
      input: JSON.stringify([responses, adjudication]),
      encoding: 'utf8',
    },
  )
  assert.equal(result.status, 0, 'The local scorer rejected a synthetic form')
  return result.stdout
}

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
try {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('request', (r) => {
    if (r.url().startsWith('http')) errors.push('Unexpected HTTP request')
  })
  async function download(selector) {
    const pending = page.waitForEvent('download')
    await page.click(selector)
    const file = await pending
    const chunks = []
    for await (const part of await file.createReadStream()) chunks.push(part)
    return JSON.parse(Buffer.concat(chunks).toString())
  }
  async function restore(draft, valid = true) {
    await page.locator('#file').setInputFiles({
      name: 'test.json',
      mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(draft)),
    })
    await page
      .locator('#status')
      .filter({ hasText: valid ? 'Đã mở' : 'không hợp lệ' })
      .waitFor({ timeout: 3000 })
  }
  const first = new Set()
  let other
  for (let reader = 1; reader <= 3; reader++) {
    await page.goto(new URL('reader-' + reader + '.html', folder).href)
    first.add(await page.locator('#context').innerText())
    assert.equal(await page.locator('select').count(), 5)
    assert(!/local_model|approved_line|"answer":|"set_id":|"usage":/.test(await page.content()))
    await page.click('#save')
    assert.match(await page.locator('#error').innerText(), /chấm đủ/)
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
      false,
    )
    await page.check('#local')
    await page.click('#next')
    await page.locator('select').first().selectOption('2')
    await page.fill('#notes', 'Đọc lại câu này.')
    if (other) await restore(other, false)
    const draft = await download('#draft')
    assert.equal(draft.protocol, 'reader_draft_v1')
    assert.equal(draft.reader, reader)
    assert.equal(draft.cursor, 1)
    assert.equal(draft.answers.item_02.natural, 2)
    await page.reload()
    await restore(draft)
    assert(await page.isChecked('#local'))
    assert.equal(await page.inputValue('#notes'), 'Đọc lại câu này.')
    assert.equal(await page.locator('select').first().inputValue(), '2')
    const invalid = structuredClone(draft)
    invalid.answers.item_02.natural = 6
    await restore(invalid, false)
    await page.fill('#notes', 'Giữ câu này.')
    const dialog = page.waitForEvent('dialog').then((event) => event.dismiss())
    await page.locator('#file').setInputFiles({
      name: 'draft.json',
      mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(draft)),
    })
    await dialog
    assert.equal(await page.inputValue('#notes'), 'Giữ câu này.')
    await page.click('#skip')
    assert.match(await page.innerText('#progress'), /Câu 1 \//)
    await page.evaluate((reader) => {
      for (let i = 0; i < 84; i++) {
        for (const select of document.querySelectorAll('select')) {
          select.value = 4
          select.dispatchEvent(new Event('change'))
        }
        if (i === 0 && reader === 1) {
          const first = document.querySelector('select')
          first.value = 1
          first.dispatchEvent(new Event('change'))
          const notes = document.querySelector('#notes')
          notes.value = 'Thử </script> <b>đọc lại</b>.'
          notes.dispatchEvent(new Event('input'))
        }
        if (i >= 60) document.querySelector('[name=voice]').click()
        if (i < 83) document.querySelector('#next').click()
      }
    }, reader)
    other = await download('#draft')
    await page.reload()
    await restore(other)
    assert.equal(await page.locator('[name=voice]:checked').count(), 1)
    assert.equal(await page.locator('#meter').evaluate((el) => el.value), 84)
    const data = await download('#save')
    assert.equal(data.protocol, 'reader_v2')
    assert.equal(data.reader, reader)
    assert.equal(Object.keys(data.answers).length, 84)
    await restore(data, false)
    responses.push(data)
  }
  assert.equal(first.size, 3)
  const html = evaluateReturns()
  await page.goto('about:blank')
  await page.setContent(html)
  assert.equal(await page.locator('#choices li').count(), 3)
  assert.equal(await page.locator('#choices b').count(), 0)
  assert.match(await page.innerText('#choices'), /<b>đọc lại<\/b>/)
  assert.equal(await page.locator('select').inputValue(), '0')
  await page.selectOption('select', '3')
  await page.click('#save')
  assert.match(await page.innerText('#error'), /lý do/)
  await page.fill('#notes', 'Lý do thử nghiệm.')
  const draft = await download('#draft')
  await page.reload()
  await page.setContent(html)
  await restore(other, false)
  await restore(draft)
  const final = await download('#save')
  assert.equal(final.protocol, 'adjudication_v1')
  const totals = JSON.parse(evaluateReturns(final))
  assert.equal(totals.fields, 1)
  assert.equal(totals.natural_and_role, 59)
  assert.equal(totals.intent, 60)
  assert.deepEqual(errors, [])
  console.log(
    'Three offline forms, draft recovery and one blinded adjudication passed. All synthetic returns discarded.',
  )
} finally {
  await browser.close()
}
