import { defineConfig } from '@playwright/test'
import { resolve } from 'node:path'
import { existsSync } from 'node:fs'
process.env.FEEROUTE_BROWSER_STATE ??= resolve('test-results-state')
const localPython =
  process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python'
const python =
  process.env.FEEROUTE_PYTHON ||
  (existsSync(localPython) ? localPython : 'python')
export default defineConfig({
  testDir: './tests/browser',
  fullyParallel: false,
  workers: 1,
  timeout: 30000,
  use: {
    baseURL: 'http://127.0.0.1:8051',
    actionTimeout: 12000,
    launchOptions: {
      executablePath: process.env.FEEROUTE_BROWSER || undefined,
    },
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1366, height: 768 } } },
    {
      name: 'phone',
      use: {
        viewport: { width: 390, height: 844 },
        isMobile: true,
        hasTouch: true,
      },
    },
  ],
  webServer: {
    command: '"' + python + '" -m scripts.browser_server',
    url: 'http://127.0.0.1:8051/api/health',
    reuseExistingServer: false,
    timeout: 120000,
  },
})
