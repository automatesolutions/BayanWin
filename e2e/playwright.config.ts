import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: '.',
  timeout: 240_000,
  retries: 1,
  workers: 2,
  reporter: [['list']],
  use: { browserName: 'chromium', headless: true },
});
