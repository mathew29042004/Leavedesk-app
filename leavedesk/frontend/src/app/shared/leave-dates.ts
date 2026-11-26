import { Pipe, PipeTransform } from '@angular/core';
import { formatDate } from '@angular/common';
import { LeaveRequest } from '../core/models';

/** "7 Dec 2026", "7 Dec 2026 (morning)" or "7 Dec 2026 to 9 Dec 2026" */
@Pipe({ name: 'leaveDates' })
export class LeaveDates implements PipeTransform {
  transform(request: LeaveRequest): string {
    const start = formatDate(request.start_date, 'd MMM y', 'en');
    if (request.day_part !== 'FULL') {
      return `${start} (${request.day_part.toLowerCase()})`;
    }
    if (request.start_date === request.end_date) {
      return start;
    }
    return `${start} to ${formatDate(request.end_date, 'd MMM y', 'en')}`;
  }
}
