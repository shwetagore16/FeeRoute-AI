import { test, expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'

async function login(page: Page, role: 'admin' | 'provider') {
  await page.goto('/#/login')
  await page.getByLabel('Email', { exact: true }).fill(role + '@example.test')
  await page
    .getByLabel('Password', { exact: true })
    .fill('browser-suite-password-84')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/dashboard/)
}
test('reviewed directory, account settings, security and provider availability', async ({
  page,
}) => {
  test.setTimeout(90000)
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error' && !m.text().includes('401')) errors.push(m.text())
  })
  await login(page, 'admin')
  await page.getByRole('link', { name: 'Open administration' }).click()
  const name = 'Test College ' + randomUUID().slice(0, 8)
  await page.getByLabel('University name').fill(name)
  await page.getByLabel('Country', { exact: true }).fill('Ireland')
  await page
    .getByLabel('Reviewed beneficiary identifier')
    .fill('SYNTHETIC-COLLEGE')
  await page
    .getByLabel('Official verification source (HTTPS)')
    .fill('https://example.test/tuition')
  await page
    .getByLabel('Allowed providers (comma-separated, optional)')
    .fill('Demo Bank')
  await page.getByRole('checkbox').check()
  await page
    .getByRole('button', { name: 'Register verified directory entry' })
    .click()
  await expect(page.getByText(name, { exact: false }).last()).toBeVisible()
  await page.goto('/#/profile')
  await page.getByLabel('Display name').fill('Administrator')
  await page.getByRole('button', { name: 'Save profile' }).click()
  await expect(
    page.getByRole('link', { name: 'Administrator', exact: true }),
  ).toBeVisible()
  await page.getByRole('link', { name: 'Manage security and privacy' }).click()
  await expect(
    page.getByRole('button', { name: 'Revoke session' }).first(),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/#\/$/)
  await login(page, 'provider')
  await page.getByRole('link', { name: 'Open private comparison' }).click()
  await expect(
    page.getByRole('button', { name: 'Connect wallet and inspect round' }),
  ).toBeDisabled()
  await page.goto('/#/payments')
  await expect(
    page.getByText('No provider sessions have been created.'),
  ).toBeVisible()
  await page.goto('/#/reports')
  await expect(
    page.getByRole('heading', { name: 'Reports and analytics' }),
  ).toBeVisible()
  await page.goto('/#/notifications')
  await expect(
    page.getByRole('button', { name: 'Mark all as read' }),
  ).toBeDisabled()
  await page.getByRole('button', { name: 'Sign out' }).click()
  expect(errors).toEqual([])
})
