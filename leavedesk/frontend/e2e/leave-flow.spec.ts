import { expect, test } from '@playwright/test';
import { findFreeDay, logIn } from './helpers';

test('full leave flow from request to approval', async ({ browser, request }) => {
  const day = await findFreeDay(request);
  const reason = `Family function ${Date.now()}`;
  const divya = await (await browser.newContext()).newPage();
  const latha = await (await browser.newContext()).newPage();

  await logIn(divya, 'divya');
  const daysLeft = divya.locator('[data-type=ANNUAL] .left');
  const before = Number(await daysLeft.innerText());

  await divya.getByRole('link', { name: 'Apply for leave' }).click();
  await divya.getByLabel('Start date').fill(day);
  await divya.getByLabel('End date').fill(day);
  await divya.getByLabel('Reason').fill(reason);
  await divya.getByRole('button', { name: 'Submit' }).click();
  const divyaRow = divya.getByRole('row').filter({ hasText: reason });
  await expect(divyaRow).toContainText('Pending');

  // her own "submitted" notification has arrived, now clear the count
  const bell = divya.getByRole('button', { name: /^Notifications/ });
  await expect(bell).not.toHaveAccessibleName('Notifications, 0 unread');
  await bell.click();
  await divya.keyboard.press('Escape');
  await expect(bell).toHaveAccessibleName('Notifications, 0 unread');

  await logIn(latha, 'latha');
  await latha.getByRole('link', { name: 'Approvals' }).click();
  const lathaRow = latha.getByRole('row').filter({ hasText: reason });
  await lathaRow.getByRole('button', { name: 'Approve' }).click();
  await latha.getByRole('dialog').getByRole('button', { name: 'Approve' }).click();
  await expect(lathaRow).toHaveCount(0);

  // Divya's page changes without a reload
  await expect(bell).toHaveAccessibleName('Notifications, 1 unread');
  const snackBar = divya.locator('mat-snack-bar-container').filter({ hasText: 'was approved' });
  await expect(snackBar).toBeVisible();
  await expect(divyaRow).toContainText('Approved');
  // next year's leave uses next year's balance
  const thisYear = day.startsWith(String(new Date().getFullYear()));
  await expect(daysLeft).toHaveText(String(thisYear ? before - 1 : before));

  // the history shows both steps, and the leave can go in a calendar
  await divyaRow.getByRole('button', { name: 'History' }).click();
  await expect(divya.getByRole('dialog')).toContainText('Approved by Latha Menon');
  await divya.getByRole('button', { name: 'Close' }).click();
  const download = divya.waitForEvent('download');
  await divyaRow.getByRole('button', { name: 'Add to calendar' }).click();
  expect((await download).suggestedFilename()).toBe(`leave-${day}.ics`);

  // the calendar of the manager shows it
  await latha.getByRole('link', { name: 'Calendar' }).click();
  const calendarDay = latha.locator('.day', { has: latha.locator(`time[datetime="${day}"]`) });
  await expect(latha.locator('.day').first()).toBeVisible();
  for (let i = 0; i < 12 && (await calendarDay.count()) === 0; i++) {
    await latha.getByRole('button', { name: 'Next' }).click();
    await expect(latha.locator('.day').first()).toBeVisible();
  }
  await expect(calendarDay).toContainText('Divya Nair');
});
