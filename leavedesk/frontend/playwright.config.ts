import { defineConfig, devices } from '@playwright/test';

// LEAVEDESK_DEMO_PASSWORD comes from the same .env that docker compose uses
process.loadEnvFile('../.env');

export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  // E2E_BASE_URL when port 8080 is taken on this computer
  use: { baseURL: process.env['E2E_BASE_URL'] ?? 'http://localhost:8080', trace: 'retain-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
