import { makeRequest } from '../../testing/data';
import { LeaveDates } from './leave-dates';

describe('LeaveDates', () => {
  const pipe = new LeaveDates();

  it('shows a range', () => {
    expect(pipe.transform(makeRequest(1))).toBe('7 Dec 2026 to 8 Dec 2026');
  });

  it('shows one date once', () => {
    const request = { ...makeRequest(1), end_date: '2026-12-07' };
    expect(pipe.transform(request)).toBe('7 Dec 2026');
  });

  it('shows the half of the day', () => {
    const request = { ...makeRequest(1), end_date: '2026-12-07', day_part: 'MORNING' as const };
    expect(pipe.transform(request)).toBe('7 Dec 2026 (morning)');
  });
});
