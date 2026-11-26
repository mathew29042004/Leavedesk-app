import { APIRequestContext, expect, Page } from '@playwright/test';

const password = process.env['LEAVEDESK_DEMO_PASSWORD'] ?? '';

export async function logIn(page: Page, name: string) {
  await page.goto('/login');
  await page.getByLabel('Email').fill(`${name}@example.com`);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'My leave' })).toBeVisible();
}

function isoDate(day: Date) {
  const month = String(day.getMonth() + 1).padStart(2, '0');
  return `${day.getFullYear()}-${month}-${String(day.getDate()).padStart(2, '0')}`;
}

/** First weekday, eight days from now or later, where Divya has no leave yet. */
export async function findFreeDay(request: APIRequestContext) {
  const login = await request.post('/api/auth/login', {
    data: { email: 'divya@example.com', password },
  });
  const { access_token, user } = await login.json();
  const response = await request.get('/api/leave-requests', {
    headers: { Authorization: `Bearer ${access_token}` },
    params: { employee_id: user.id, limit: 100 },
  });
  const { items } = await response.json();
  const holidayResponse = await request.get('/api/holidays', {
    headers: { Authorization: `Bearer ${access_token}` },
  });
  const holidays = (await holidayResponse.json()).map((item: { day: string }) => item.day);
  const taken = items
    .filter((item: { status: string }) => ['PENDING', 'APPROVED'].includes(item.status))
    .map((item: { start_date: string }) => item.start_date);

  const blocked = [...taken, ...holidays];

  const day = new Date();
  day.setDate(day.getDate() + 8);
  while (day.getDay() === 0 || day.getDay() === 6 || blocked.includes(isoDate(day))) {
    day.setDate(day.getDate() + 1);
  }
  return isoDate(day);
}
