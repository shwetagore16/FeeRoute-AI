import { test, expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { readFile, readdir } from 'node:fs/promises'
import { join } from 'node:path'

async function readMailLink(email: string, kind: 'verify' | 'reset' = 'verify') {
  const inbox = join(process.env.FEEROUTE_BROWSER_STATE!, 'mail')
  const messages = await Promise.all(
    (await readdir(inbox)).map((f) => readFile(join(inbox, f), 'utf8')),
  )
  const prefix = 'http://127.0.0.1:8051/#/' + kind + '?token='
  const message = messages.find((m) => m.includes('To: ' + email) && m.includes(prefix))
  return message!.split(/\r?\n/).find((line) => line.startsWith(prefix))!
}
async function register(page: Page, email: string, role: string) {
  await page.goto('/#/register')
  await page.getByLabel('Name', { exact: true }).fill(role + ' tester')
  await page.getByLabel('Account type').selectOption(role)
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page
    .getByLabel('Password (at least 12 characters)')
    .fill('browser-suite-password-84')
  await page
    .getByRole('button', { name: 'Create an account', exact: true })
    .click()
  await expect(page.getByRole('status')).toContainText('FeeRoute saves mail on this PC')
  await page.goto(await readMailLink(email))
  await page.getByRole('button', { name: 'Verify your email' }).click()
  await expect(page).toHaveURL(/#\/login$/)
  await expect(page.getByRole('status')).toContainText('Email verified')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page
    .getByLabel('Password', { exact: true })
    .fill('browser-suite-password-84')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/dashboard/)
}

test('request a verification email from the sign-in screen', async ({ page }) => {
  await page.goto('/#/login')
  await page.getByRole('link', { name: 'Resend verification email' }).click()
  await expect(page.getByRole('heading', { name: 'Resend verification email' })).toBeVisible()
  await page.getByLabel('Email', { exact: true }).fill('missing-' + randomUUID() + '@example.test')
  await page.getByRole('button', { name: 'Resend verification email' }).click()
  await expect(page.getByRole('status')).toContainText('If this account still needs verification')
  await expect(page.getByRole('status')).toContainText('on this PC')
})
test('account, reviewed bill, bank quotes, family approval, report and revocation', async ({
  page,
  browser,
}) => {
  test.setTimeout(140000)
  const id = randomUUID(),
    parentEmail = 'sponsor-' + id + '@example.test'
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await register(page, 'learner-' + id + '@example.test', 'student')
  await page.getByLabel('Case name').fill('Autumn tuition')
  await page.getByRole('button', { name: 'Create case' }).click()
  const due = new Date(Date.now() + 21 * 86400000).toISOString().slice(0, 10)
  await page.getByRole('checkbox').check()
  await page
    .getByLabel('Or paste the letter or bank quote')
    .fill(
      [
        'University: Aster College',
        'Current instalment EUR 2,750.50',
        'Receipt deadline ' + due,
        'Payment reference AC-2288',
        'Beneficiary: ASTER-TUITION',
      ].join('\n'),
    )
  await page.getByRole('button', { name: 'Analyse document' }).click()
  await expect(
    page.getByRole('heading', { name: 'Source evidence' }),
  ).toBeVisible()
  await page.getByRole('button', { name: /reference AC-2288/i }).click()
  await page.getByLabel('Correct reference').fill('AC-2288-R')
  await page.getByRole('button', { name: 'Save correction' }).click()
  await expect(
    page.getByRole('button', { name: /reference AC-2288-R/i }),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Review and correct fields' }).click()
  await expect(
    page.getByLabel('Current instalment', { exact: true }),
  ).toHaveValue('2750.50')
  await expect(
    page.getByLabel('Payment reference', { exact: true }),
  ).toHaveValue('AC-2288-R')
  await page
    .getByLabel('Reviewed directory record')
    .selectOption({ label: 'Aster College · Ireland' })
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: 'Save reviewed bill' }).click()
  for (const [bank, total] of [
    ['Elm Bank', '265000'],
    ['Larch Bank', '269000'],
  ]) {
    await page.getByLabel('Provider name', { exact: true }).fill(bank)
    await page.getByLabel('Quoted beneficiary').fill('ASTER-TUITION')
    await page.getByLabel('Total INR debit').fill(total)
    await page.getByLabel('Net recipient credit').fill('2750.50')
    await page.getByLabel('Quoted INR exchange rate').fill('96')
    for (const k of ['transfer', 'processing', 'intermediary', 'tax'])
      await page.getByLabel(k + ' charge (INR)').fill('0')
    await page.getByLabel('Expected receipt').fill(due)
    await page.getByLabel('Valid through').fill(due)
    await page.getByRole('button', { name: 'Save bank quote' }).click()
    await expect(page.locator('.records')).toContainText(bank)
  }
  await page.getByRole('link', { name: 'recommendations', exact: true }).click()
  await page.getByRole('button', { name: 'Compare current quotes' }).click()
  await expect(page.locator('.outcome')).toContainText('Elm Bank')
  await expect(page.locator('.outcome')).toContainText('4,000')
  await page.reload()
  await expect(page.locator('.outcome')).toContainText('Elm Bank')
  await page.getByRole('link', { name: 'family', exact: true }).click()
  await page.getByLabel('Parent or sponsor email').fill(parentEmail)
  await page.getByRole('button', { name: 'Create 7-day invitation' }).click()
  const share = await page.getByLabel('Share this private link').inputValue()
  const parent = await browser.newContext({
    baseURL: 'http://127.0.0.1:8051',
    viewport: page.viewportSize()!,
  })
  const p = await parent.newPage()
  await register(p, parentEmail, 'parent')
  await p.goto(share)
  await p.getByRole('button', { name: 'Accept invitation' }).click()
  for (const choice of ['correct', 'reject']) {
    await p.getByRole('combobox', { name: /Decision/ }).selectOption(choice)
    await p.getByRole('button', { name: 'Submit family decision' }).click()
    await expect(p.getByText(choice + ' ·', { exact: false })).toBeVisible()
  }
  await p.getByRole('combobox', { name: /Decision/ }).selectOption('approve')
  await p.getByRole('button', { name: 'Submit family decision' }).click()
  await expect(p.getByRole('status')).toContainText('Family decision recorded')
  await page.reload()
  await expect(page.getByText('approve ·', { exact: false })).toBeVisible()
  const pdf = await page.request.get(
    (await page
      .getByRole('link', { name: 'PDF report', exact: true })
      .getAttribute('href'))!,
  )
  expect(pdf.headers()['content-type']).toBe('application/pdf')
  await page.getByRole('button', { name: 'Revoke access' }).click()
  await expect(page.getByText(/Revoked/)).toBeVisible()
  await p.reload()
  await expect(p.getByRole('alert')).toContainText('Case unavailable')
  await parent.close()
  await page.getByRole('link', { name: 'handoff', exact: true }).click()
  await expect(
    page.getByRole('button', { name: 'Create sandbox session' }),
  ).toBeDisabled()
  await page.getByRole('link', { name: 'quotes', exact: true }).click()
  page.once('dialog', (d) => d.accept())
  await page
    .getByRole('button', { name: 'Remove', exact: true })
    .first()
    .click()
  await expect(
    page.getByRole('button', { name: 'Remove', exact: true }),
  ).toHaveCount(1)
  await page.getByRole('link', { name: 'analysis', exact: true }).click()
  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Delete document' }).click()
  await expect(
    page.getByRole('heading', { name: 'Upload fee documents' }),
  ).toBeVisible()
  await page.goto('/#/notifications')
  await page.getByRole('button', { name: 'Mark all as read' }).click()
  await expect(
    page.getByRole('button', { name: 'Mark all as read' }),
  ).toBeDisabled()
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true)
  expect(errors).toEqual([])
})

test('recovery, session revocation and account deletion', async ({ page }) => {
  test.setTimeout(90000)
  const email = 'recover-' + randomUUID() + '@example.test'
  await register(page, email, 'student')
  await page.goto('/#/security')
  await page.getByRole('button', { name: 'Revoke session' }).click()
  await expect(
    page.getByRole('button', { name: 'Sign in', exact: true }),
  ).toBeVisible()
  await page.getByRole('link', { name: 'Forgot password?' }).click()
  await expect(page.getByRole('heading', { name: 'Recover your account' })).toBeVisible()
  await page.getByLabel('Email', { exact: true }).fill(email)
  const [recovery] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/v1/auth/forgot') && r.request().method() === 'POST'),
    page.getByRole('button', { name: 'Recover your account' }).click(),
  ])
  expect(recovery.status()).toBe(200)
  await expect(page.getByRole('status')).toContainText(
    'If this address has an account',
  )
  await page.goto(await readMailLink(email, 'reset'))
  await page
    .getByLabel('Password (at least 12 characters)')
    .fill('replacement-browser-password-04')
  await page.getByRole('button', { name: 'Set a new password' }).click()
  await expect(page.getByRole('status')).toContainText('Password changed')
  await page.getByRole('link', { name: 'Sign in', exact: true }).last().click()
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page
    .getByLabel('Password', { exact: true })
    .fill('replacement-browser-password-04')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/dashboard/)
  await page.goto('/#/security')
  await page
    .getByLabel('Confirm password to delete account')
    .fill('replacement-browser-password-04')
  page.once('dialog', (dialog) => dialog.accept())
  await page.getByRole('button', { name: 'Delete account' }).click()
  await expect(page).toHaveURL(/#\/$/)
  expect((await page.request.get('/api/v1/me')).status()).toBe(401)
})
