import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { render, screen } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { TeamCalendar } from '../../core/models';
import { CalendarPage } from './calendar-page';
import { monthDays, moveMonth } from './month-days';

const DECEMBER: TeamCalendar = {
  holidays: [{ day: '2026-12-25', name: 'Christmas' }],
  leave: [
    {
      employee_name: 'Divya Nair',
      start_date: '2026-12-24',
      end_date: '2026-12-28',
      day_part: 'FULL',
    },
    {
      employee_name: 'Joel Mathew',
      start_date: '2026-12-24',
      end_date: '2026-12-24',
      day_part: 'MORNING',
    },
  ],
};

describe('monthDays', () => {
  it('lists people on working days only', () => {
    const days = monthDays('2026-12', DECEMBER);
    expect(days.length).toBe(31);
    const busy = days.filter((day) => day.people.length > 0).map((day) => day.date);
    expect(busy).toEqual(['2026-12-24', '2026-12-28']);
    expect(days[23].people).toEqual(['Divya Nair', 'Joel Mathew (morning)']);
    expect(days[24].holiday).toBe('Christmas');
  });

  it('knows the length of February', () => {
    expect(monthDays('2028-02', { holidays: [], leave: [] }).length).toBe(29);
  });

  it('moves over the end of the year', () => {
    expect(moveMonth('2026-12', 1)).toBe('2027-01');
    expect(moveMonth('2027-01', -1)).toBe('2026-12');
  });
});

describe('CalendarPage', () => {
  let server: HttpTestingController;

  beforeEach(async () => {
    vi.useFakeTimers({ toFake: ['Date'], now: new Date(2026, 11, 1) });
    await render(CalendarPage, {
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    server = TestBed.inject(HttpTestingController);
  });

  afterEach(() => vi.useRealTimers());

  function call(month: string) {
    return server.expectOne(`/api/team-calendar?month=${month}`);
  }

  it('shows loading, then the people', async () => {
    expect(screen.getByRole('status')).toBeTruthy();
    call('2026-12').flush(DECEMBER);
    expect((await screen.findAllByText('Divya Nair')).length).toBe(2);
    expect(screen.getByText('Christmas')).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'December 2026' })).toBeTruthy();
  });

  it('loads the next month and forgets a late answer', async () => {
    const december = call('2026-12');
    await userEvent.click(screen.getByRole('button', { name: 'Next' }));
    call('2027-01').flush({ holidays: [], leave: [] });
    december.flush(DECEMBER);
    expect(await screen.findByText('Nobody is off this month')).toBeTruthy();
    expect(screen.queryByText('Divya Nair')).toBeNull();
  });

  it('shows the error and loads again', async () => {
    call('2026-12').flush(null, { status: 500, statusText: 'Error' });
    await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
    call('2026-12').flush(DECEMBER);
    expect(await screen.findByText('Christmas')).toBeTruthy();
  });
});
