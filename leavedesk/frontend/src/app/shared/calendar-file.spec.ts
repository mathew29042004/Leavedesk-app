import { makeRequest } from '../../testing/data';
import { calendarFile } from './calendar-file';

describe('calendarFile', () => {
  const now = new Date('2026-11-26T10:30:00Z');

  it('is an all-day event that ends the morning after the last day', () => {
    const text = calendarFile({ ...makeRequest(4), end_date: '2026-12-31' }, now);
    expect(text).toContain('DTSTART;VALUE=DATE:20261207\r\n');
    expect(text).toContain('DTEND;VALUE=DATE:20270101\r\n');
    expect(text).toContain('SUMMARY:Annual leave\r\n');
    expect(text).toContain('DTSTAMP:20261126T103000Z\r\n');
    expect(text).toContain('UID:leave-4@leavedesk\r\n');
  });

  it('names a half day and never has the reason', () => {
    const request = { ...makeRequest(5), end_date: '2026-12-07', day_part: 'MORNING' as const };
    const text = calendarFile(request, now);
    expect(text).toContain('SUMMARY:Annual leave (morning)');
    expect(text).toContain('DTEND;VALUE=DATE:20261208');
    expect(text).not.toContain('Reason 5');
  });
});
