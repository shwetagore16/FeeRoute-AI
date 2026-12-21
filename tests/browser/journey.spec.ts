import { test, expect, type Page } from '@playwright/test'
async function choose(page: Page, name: string) {
  await page.getByRole('button', { name: 'Try another scenario' }).click()
  await page
    .getByRole('dialog')
    .getByRole('button', { name: new RegExp(name) })
    .click()
}
async function recommend(page: Page) {
  await page.getByRole('button', { name: /Analyse (sample|letter)/ }).click()
  await expect(
    page.getByRole('button', { name: 'Compare offers' }),
  ).toBeDisabled()
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Compare offers' }).click()
}
async function fits(page: Page) {
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy()
}
test.beforeEach(async ({ page }) => {
  await page.goto('/#/guest')
})
test('three decisions, Hindi family summary and handoff', async ({ page }) => {
  await fits(page)
  await recommend(page)
  await expect(
    page.getByRole('heading', { name: 'Offer C · ₹5,83,000' }),
  ).toBeVisible()
  await expect(page.getByText('£25 short', { exact: true })).toBeVisible()
  await expect(page.getByText('3 days late', { exact: true })).toBeVisible()
  await expect(page.getByText(/₹6,000 below/)).toBeVisible()
  await fits(page)
  await page.getByRole('button', { name: 'Family summary' }).click()
  await expect(page.getByText('FR-••19')).toBeVisible()
  await page.getByRole('button', { name: 'हिन्दी', exact: true }).click()
  await expect(page.getByText(/यूनिवर्सिटी को £25 कम मिलेंगे/)).toBeVisible()
  await page.getByRole('button', { name: 'Preview bank handoff' }).click()
  await expect(page.getByText('Demo complete — no payment made.')).toBeVisible()
  await fits(page)
})
test('Thursday then Wednesday clears previous recommendation', async ({
  page,
}) => {
  await choose(page, 'Thursday')
  await recommend(page)
  await expect(
    page.getByRole('heading', { name: 'Offer D · ₹5,89,000' }),
  ).toBeVisible()
  await expect(page.getByText(/below the next eligible/)).toHaveCount(0)
  await choose(page, 'Wednesday')
  await recommend(page)
  await expect(
    page.getByText(
      'No offer meets this deadline. Request updated terms from the bank.',
    ),
  ).toBeVisible()
  await expect(
    page.getByRole('button', { name: 'Family summary' }),
  ).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Summary$/ })).toBeDisabled()
})
test('conflict correction, evidence, edit and reset', async ({ page }) => {
  await choose(page, 'Conflicting deadlines')
  await page.getByRole('button', { name: 'Analyse letter' }).click()
  await expect(page.getByText('Correction required')).toBeVisible()
  await expect(page.getByRole('checkbox')).toBeDisabled()
  await page.getByRole('button', { name: 'Correct letter' }).click()
  const editor = page.getByRole('textbox')
  await editor.fill(
    (await editor.inputValue()).split('\n').slice(0, -1).join('\n'),
  )
  await page.getByRole('button', { name: 'Analyse letter' }).click()
  await page.getByRole('button', { name: /Instalment due now/ }).click()
  await expect(page.locator('li.highlight')).toContainText('£5,000')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Compare offers' }).click()
  await page.getByRole('button', { name: /Review$/ }).click()
  await page.getByRole('button', { name: 'Edit text' }).click()
  await editor.fill('Updated letter')
  await expect(page.getByRole('button', { name: /Compare$/ })).toBeDisabled()
  await expect(
    page.getByRole('heading', { name: 'What does your fee letter require?' }),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Reset', exact: true }).click()
  await expect(
    page.getByRole('button', { name: 'Analyse sample' }),
  ).toBeVisible()
})
test('API failure and private-mode isolation', async ({ page }) => {
  await page.route('**/api/analyse', (route) => route.abort())
  await page.getByRole('button', { name: 'Analyse sample' }).click()
  await expect(page.getByRole('alert')).toContainText('Disconnected preview')
  await expect(page.getByRole('button', { name: /Review$/ })).toBeDisabled()
  let calls = 0
  await page.route('**/api/compare', (route) => {
    calls++
    return route.abort()
  })
  await page.getByRole('button', { name: 'Private comparison' }).click()
  await expect(page.getByText('Unavailable in this browser demo')).toBeVisible()
  await expect(page.getByRole('table')).toHaveCount(0)
  expect(calls).toBe(0)
})
test('selectable PDF, malformed upload and paste recovery', async ({
  page,
}) => {
  await page.getByRole('button', { name: 'Upload demo PDF' }).click()
  await page
    .locator('input[type=file]')
    .setInputFiles({
      name: 'bad.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('invalid'),
    })
  await expect(page.getByRole('alert')).toContainText('readable PDF')
  await page.locator('input[type=file]').setInputFiles('samples/Fee_Letter.pdf')
  await expect(page.getByRole('textbox')).toHaveValue(/Dear student/)
  await recommend(page)
  await expect(
    page.getByRole('heading', { name: 'Offer C · ₹5,83,000' }),
  ).toBeVisible()
})
