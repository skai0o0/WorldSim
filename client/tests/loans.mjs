import assert from 'node:assert/strict'
import { chromium } from 'playwright-core'
import { fileURLToPath } from 'node:url'

const browser = await chromium.launch({
  channel: process.env.WORLDSIM_BROWSER || 'chrome',
  headless: true,
})
const page = await browser.newPage({ viewport: { width: 1400, height: 914 } })
page.setDefaultTimeout(16000)
const errors = []
page.on('pageerror', (err) => errors.push(err.message))
page.on('response', (r) => {
  if (r.status() >= 400) errors.push(String(r.status()) + ' ' + r.url())
})
const button = (name) => page.getByRole('button', { name, exact: true })
const field = (name) => page.getByLabel(name, { exact: true })
const shot = (name) =>
  page.screenshot({
    path: fileURLToPath(new URL('../../.local/loan-' + name + '.png', import.meta.url)),
  })
const cash = (v) =>
  ['resident_02', 'resident_01'].map((id) => v.residents.find((p) => p.id === id).cash)
async function submit(name = 'Thực hiện lượt') {
  const pending = page.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/commands'),
    { timeout: 95000 },
  )
  await button(name).click()
  const v = await (await pending).json()
  assert.equal(v.status, 'done', JSON.stringify([v.reason, v.trace?.at(-1)?.calls]))
  await page.getByText('Đã lưu · ' + v.revision, { exact: false }).waitFor({ state: 'attached' })
  return v
}
const response = (v) => [v.trace[0].considered[0].move, v.feed.at(-1).text]
try {
  await page.goto('http://127.0.0.1:8781/')
  let offers = 0
  for (const history of ['open', 'consider', 'promise']) {
    await page.getByRole('combobox', { name: 'Tin nhắn hôm qua' }).selectOption(history)
    await button('Chơi ngay · Lời hứa hôm qua').click()
    await button('Soạn câu nhắc chuyện hôm qua').click()
    const claim = await submit()
    assert.equal(claim.trace[0].loan.evidence, history === 'open' ? 'unverified' : history)
    assert.deepEqual(cash(claim), [85000, 2100000])
    assert.equal(claim.loans.length, 0)
    console.log(history, ...response(claim))
    await button('Luồng xử lý').click()
    await shot('claim-' + history)
    await button('Soạn lời hỏi mượn 2 triệu hôm nay').click()
    const proposed = await submit()
    console.log('Today', ...response(proposed))
    assert.equal(proposed.trace[0].loan.option, 'lend')
    assert.deepEqual(cash(proposed), cash(claim))
    if (proposed.loans.length) {
      offers += 1
      const principal = proposed.loans[0].principal
      assert.ok([1000000, 2000000].includes(principal))
      assert.equal(principal, proposed.trace[0].loan.agreed_amount)
      assert.equal(proposed.loans[0].status, 'offered')
      assert.equal(proposed.loans[0].outstanding, 0)
      await button('Nhận tiền vay').waitFor()
      await shot('offer')
      await page.reload()
      const received = await submit('Nhận tiền vay')
      assert.deepEqual(cash(received), [85000 + principal, 2100000 - principal])
      assert.equal(received.loans[0].outstanding, principal)
      await button('Luồng xử lý').click()
      await button('Soạn câu hỏi anh Huy').click()
      const witness = await submit()
      console.log('Witness', ...response(witness))
      assert.equal(witness.trace[0].loan.kind, 'cash_seen')
      assert.equal(witness.trace[0].speaker, 'resident_03')
      assert.equal(witness.trace[0].loan.amount, undefined)
      if (
        witness.trace[0].decision === 'reply' &&
        witness.trace[0].considered[0].move === 'reply'
      ) {
        assert.match(witness.feed.at(-1).text, /thấy đưa tiền/)
        assert.doesNotMatch(witness.feed.at(-1).text, /triệu|ngàn|đồng|[0-9]|mượn|vay|nợ/)
        assert.equal(witness.trace[0].considered[0].recalled.channel, 'sighting')
      }
      await shot('witness')
      await field('Số tiền trả Mai').fill('500000')
      const partial = await submit('Trả một phần')
      assert.equal(partial.loans[0].outstanding, principal - 500000)
      assert.deepEqual(cash(partial), [85000 + principal - 500000, 2100000 - principal + 500000])
      await shot('partial')
      await button('Hỏi số còn nợ').click()
      const balance = await submit()
      console.log('Remaining', ...response(balance))
      assert.equal(balance.trace[0].loan.amount, principal - 500000)
      if (balance.trace[0].considered[0].move === 'reply')
        assert.match(balance.feed.at(-1).text, principal === 2000000 ? /1 triệu rưỡi/ : /500 ngàn/)
      const report = await page.request.get(
        new URL('/api/play/' + balance.id + '/memories/resident_03', page.url()).href,
      )
      const events = await report.json()
      assert.equal(events.filter((e) => e.kind === 'cash_seen').length, 2)
      assert.ok(!events.some((e) => /triệu|ngàn|trả nợ|khoản vay/.test(e.text)))
      await page.setViewportSize({ width: 390, height: 844 })
      await page.reload()
      await button('Trả hết').waitFor()
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      await shot('mobile')
      const repaid = await submit('Trả hết')
      assert.equal(repaid.loans[0].status, 'repaid')
      assert.deepEqual(cash(repaid), cash(claim))
      assert.equal(repaid.trace[0].calls.length, 0)
      await page.setViewportSize({ width: 1400, height: 914 })
      await shot('settled')
    } else {
      assert.notEqual(proposed.trace[0].decision, 'failure')
    }
    await page.getByRole('link', { name: 'Danh sách phiên' }).click()
  }
  await page.getByRole('link', { name: 'Tạo thế giới' }).click()
  await button('Tạo thế giới').click()
  await button('Vào vai Vy').click()
  await field('Người nghe').selectOption('resident_01')
  await field('Kênh').selectOption('message')
  await button('Thao tác').click()
  const amount = field('Số tiền muốn vay hoặc cho mượn')
  await amount.fill('0')
  assert.ok(await button('Soạn lời cho mượn').isDisabled())
  await amount.fill('50000')
  await button('Soạn lời cho mượn').click()
  assert.equal(await field('Kênh').inputValue(), 'message')
  assert.equal(await field('Lượt nhập vai').inputValue(), '"Giờ em cho chị mượn 50.000 đồng nha?"')
  await field('Lượt nhập vai').fill('')
  await field('Kênh').selectOption('room')
  await button('Thao tác').click()
  await amount.fill('50000')
  await shot('editor')
  await button('Soạn lời hỏi mượn').click()
  assert.equal(await field('Kênh').inputValue(), 'whisper')
  assert.equal(
    await field('Lượt nhập vai').inputValue(),
    '"Giờ chị cho em mượn 50.000 đồng được không?"',
  )
  const custom = await submit()
  assert.equal(custom.trace[0].loan.kind, 'request')
  assert.equal(custom.trace[0].loan.amount, 50000)
  assert.equal(custom.trace[0].loan.channel, 'whisper')
  assert.equal(custom.trace[0].loan.transfer, 0)
  console.log('Created world', ...response(custom))
  assert.deepEqual(errors, [])
  console.log('Private evidence, offers and balances checked. Live agreements:', offers)
} catch (error) {
  await shot('error')
  throw error
} finally {
  await browser.close()
}
