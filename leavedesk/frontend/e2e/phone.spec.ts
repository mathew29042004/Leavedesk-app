import { expect, Page, test } from '@playwright/test';
import { logIn } from './helpers';

test.use({ viewport: { width: 375, height: 800 } });

async function expectNoSideScroll(page: Page) {
  const extra = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(extra).toBe(0);
}

test('pages fit a phone', async ({ page }) => {
  await page.goto('/login');
  await expectNoSideScroll(page);
  await logIn(page, 'latha');
  await expect(page.locator('[data-type=ANNUAL]')).toBeVisible();
  await expectNoSideScroll(page);
  await page.getByRole('link', { name: 'Approvals' }).click();
  await expect(page.getByRole('heading', { name: 'Approvals' })).toBeVisible();
  await expectNoSideScroll(page);
  await page.getByRole('link', { name: 'Calendar' }).click();
  await expect(page.getByRole('heading', { name: 'Calendar' })).toBeVisible();
  await expectNoSideScroll(page);
  await page.goto('/leave/apply');
  await expect(page.getByLabel('Reason')).toBeVisible();
  await expectNoSideScroll(page);
});

test('the bell opens with the keyboard', async ({ page }) => {
  await logIn(page, 'latha');
  const bell = page.getByRole('button', { name: /^Notifications/ });
  for (let i = 0; i < 10; i++) {
    await page.keyboard.press('Tab');
    if (await bell.evaluate((element) => element === document.activeElement)) {
      break;
    }
  }
  await expect(bell).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('menu')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menu')).toHaveCount(0);
});
