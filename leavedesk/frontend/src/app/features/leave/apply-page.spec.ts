import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen, waitFor } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { ApplyPage } from './apply-page';

describe('ApplyPage', () => {
  let server: HttpTestingController;

  beforeEach(async () => {
    await render(ApplyPage, {
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    server = TestBed.inject(HttpTestingController);
    server.expectOne('/api/holidays').flush([{ day: '2026-12-25', name: 'Christmas' }]);
    server.expectOne('/api/long-weekends').flush([
      {
        leave_start: '2027-01-25',
        leave_end: '2027-01-25',
        leave_days: 1,
        off_start: '2027-01-23',
        off_end: '2027-01-26',
        days_off: 4,
        holidays: ['Republic Day'],
      },
    ]);
  });

  async function fill(start: string, end: string, reason = 'Family function') {
    await userEvent.type(screen.getByLabelText('Start date'), start);
    await userEvent.type(screen.getByLabelText('End date'), end);
    await userEvent.type(screen.getByLabelText('Reason'), reason);
    await userEvent.click(screen.getByRole('button', { name: 'Submit' }));
  }

  it('lists the upcoming holidays', async () => {
    expect(await screen.findByText(/Christmas/)).toBeTruthy();
  });

  it('fills in the dates of a long weekend', async () => {
    expect(await screen.findByText('4 days off for 1 day of leave')).toBeTruthy();
    await userEvent.click(screen.getByRole('button', { name: /Use these dates/ }));
    expect((screen.getByLabelText('Start date') as HTMLInputElement).value).toBe('2027-01-25');
    expect((screen.getByLabelText('End date') as HTMLInputElement).value).toBe('2027-01-25');
    expect(document.activeElement).toBe(screen.getByLabelText('Reason'));
  });

  it('shows how many days the dates use', async () => {
    await userEvent.type(screen.getByLabelText('Start date'), '2026-12-07');
    await userEvent.type(screen.getByLabelText('End date'), '2026-12-08');
    await waitFor(() =>
      server.expectOne((call) => call.url === '/api/leave-days').flush({ days: 2 }),
    );
    expect(await screen.findByText(/Working days used/)).toBeTruthy();
  });

  it('warns when the team would be short of people', async () => {
    await userEvent.type(screen.getByLabelText('Start date'), '2026-12-07');
    await userEvent.type(screen.getByLabelText('End date'), '2026-12-08');
    await waitFor(() =>
      server
        .expectOne((call) => call.url === '/api/leave-cover')
        .flush({ short_days: ['2026-12-08'] }),
    );
    expect(await screen.findByText(/Your team would be short of people/)).toBeTruthy();
    expect(screen.getByText('Tue 8 Dec')).toBeTruthy();
  });

  it('refuses an end date before the start date', async () => {
    await fill('2026-12-08', '2026-12-07');
    expect(await screen.findByText('End date is before the start date')).toBeTruthy();
    server.expectNone('/api/leave-requests');
  });

  it('refuses a short reason', async () => {
    await fill('2026-12-07', '2026-12-08', 'hi');
    expect(await screen.findByText('Write 3 to 200 characters')).toBeTruthy();
    server.expectNone('/api/leave-requests');
  });

  it('refuses a half day over two dates', async () => {
    await userEvent.click(screen.getByRole('combobox', { name: 'Day part' }));
    await userEvent.click(await screen.findByRole('option', { name: 'Morning' }));
    await fill('2026-12-07', '2026-12-08');
    expect(await screen.findByText('A half day must be a single date')).toBeTruthy();
    server.expectNone('/api/leave-requests');
  });

  it('shows the overlap message from the server and keeps the form', async () => {
    await fill('2026-12-07', '2026-12-08');
    const call = server.expectOne('/api/leave-requests');
    expect(call.request.headers.get('Idempotency-Key')).toBeTruthy();
    call.flush(
      { error: { code: 'OVERLAPPING_LEAVE', message: 'these dates overlap another request' } },
      { status: 409, statusText: 'Conflict' },
    );
    expect(await screen.findByText('These dates overlap another request')).toBeTruthy();
    expect((screen.getByLabelText('Reason') as HTMLTextAreaElement).value).toBe('Family function');
  });
});
