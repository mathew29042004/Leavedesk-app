import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { render, screen } from '@testing-library/angular';
import { makeRequest, signIn } from '../../../testing/data';
import { ComingUp, daysUntil } from './coming-up';

describe('daysUntil', () => {
  it('says today, tomorrow or the number of days', () => {
    expect(daysUntil('2026-12-07', '2026-12-07')).toBe('today');
    expect(daysUntil('2026-12-08', '2026-12-07')).toBe('tomorrow');
    expect(daysUntil('2027-01-01', '2026-12-07')).toBe('in 25 days');
  });
});

describe('ComingUp', () => {
  let server: HttpTestingController;

  beforeEach(async () => {
    vi.useFakeTimers({ toFake: ['Date'], now: new Date(2026, 11, 1) });
    signIn();
    await render(ComingUp, { providers: [provideHttpClient(), provideHttpClientTesting()] });
    server = TestBed.inject(HttpTestingController);
  });

  afterEach(() => vi.useRealTimers());

  it('shows the next leave and the next holiday', async () => {
    const later = { ...makeRequest(2), start_date: '2026-12-20', end_date: '2026-12-21' };
    const next = makeRequest(1);
    const past = { ...makeRequest(3), start_date: '2026-11-02', end_date: '2026-11-03' };
    server
      .expectOne((call) => call.url === '/api/leave-requests')
      .flush({ items: [later, next, past], next_cursor: null });
    server.expectOne('/api/holidays').flush([{ day: '2026-12-25', name: 'Christmas' }]);
    expect(await screen.findByText('Mon 7 Dec')).toBeTruthy();
    expect(screen.getByText(/in 6 days/)).toBeTruthy();
    expect(screen.getByText('Christmas, Fri 25 Dec')).toBeTruthy();
  });

  it('shows nothing when nothing is coming', () => {
    server
      .expectOne((call) => call.url === '/api/leave-requests')
      .flush({ items: [], next_cursor: null });
    server.expectOne('/api/holidays').flush(null, { status: 500, statusText: 'Error' });
    expect(screen.queryByLabelText('Coming up')).toBeNull();
  });
});
