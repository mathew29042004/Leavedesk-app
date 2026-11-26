import { expect, test } from '@playwright/test';
import { findFreeDay, logIn } from './helpers';

test('Latha rejects with a reason and Divya can read it', async ({ browser, request }) => {
  const day = await findFreeDay(request);
  const reason = `Short trip ${Date.now()}`;
  const divya = await (await browser.newContext()).newPage();
  const latha = await (await browser.newContext()).newPage();

  await logIn(divya, 'divya');
  await divya.getByRole('link', { name: 'Apply for leave' }).click();
  await divya.getByLabel('Start date').fill(day);
  await divya.getByLabel('End date').fill(day);
  await divya.getByLabel('Reason').fill(reason);
  await divya.getByRole('button', { name: 'Submit' }).click();
  const divyaRow = divya.getByRole('row').filter({ hasText: reason });
  await expect(divyaRow).toContainText('Pending');

  await logIn(latha, 'latha');
  await latha.getByRole('link', { name: 'Approvals' }).click();
  const lathaRow = latha.getByRole('row').filter({ hasText: reason });
  await lathaRow.getByRole('button', { name: 'Reject' }).click();
  const dialog = latha.getByRole('dialog');
  await dialog.getByLabel('Reason').fill('Release week');
  await dialog.getByRole('button', { name: 'Reject' }).click();

  await expect(divyaRow).toContainText('Rejected');
  await expect(divyaRow).toContainText('Manager: Release week');
});
