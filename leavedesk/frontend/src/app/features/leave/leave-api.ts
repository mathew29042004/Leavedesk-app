import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  Balance,
  Clash,
  DayPart,
  HistoryStep,
  Holiday,
  LeaveRequest,
  LeaveStatus,
  LongWeekend,
  NewLeave,
  Page,
  TeamCalendar,
} from '../../core/models';

const URL = '/api/leave-requests';

@Injectable({ providedIn: 'root' })
export class LeaveApi {
  private http = inject(HttpClient);

  balances(employeeId: number) {
    return this.http.get<Balance[]>(`/api/employees/${employeeId}/balance`);
  }

  holidays() {
    return this.http.get<Holiday[]>('/api/holidays');
  }

  longWeekends() {
    return this.http.get<LongWeekend[]>('/api/long-weekends');
  }

  teamCalendar(month: string) {
    return this.http.get<TeamCalendar>('/api/team-calendar', { params: { month } });
  }

  myRequests(employeeId: number, status: LeaveStatus | '', cursor: string | null) {
    const params: Record<string, string | number> = { employee_id: employeeId, limit: 8 };
    if (status) {
      params['status'] = status;
    }
    if (cursor) {
      params['cursor'] = cursor;
    }
    return this.http.get<Page<LeaveRequest>>(URL, { params });
  }

  teamPending() {
    const params = { status: 'PENDING', sort: 'date', limit: 100 };
    return this.http.get<Page<LeaveRequest>>(URL, { params });
  }

  apply(leave: NewLeave, key: string) {
    return this.http.post<LeaveRequest>(URL, leave, { headers: { 'Idempotency-Key': key } });
  }

  cancel(id: number) {
    return this.http.delete<LeaveRequest>(`${URL}/${id}`);
  }

  days(start_date: string, end_date: string, day_part: DayPart) {
    const params = { start_date, end_date, day_part };
    return this.http.get<{ days: number }>('/api/leave-days', { params });
  }

  cover(start_date: string, end_date: string, day_part: DayPart) {
    const params = { start_date, end_date, day_part };
    return this.http.get<{ short_days: string[] }>('/api/leave-cover', { params });
  }

  history(id: number) {
    return this.http.get<HistoryStep[]>(`${URL}/${id}/history`);
  }

  upcomingLeave(employeeId: number) {
    // the newest 20 approved requests, the page picks the first one still ahead
    const params = { employee_id: employeeId, status: 'APPROVED', limit: 20 };
    return this.http.get<Page<LeaveRequest>>(URL, { params });
  }

  clashes(id: number) {
    return this.http.get<Clash[]>(`${URL}/${id}/clashes`);
  }

  approve(id: number, version: number) {
    return this.http.post<LeaveRequest>(`${URL}/${id}/approve`, { version });
  }

  reject(id: number, version: number, reason: string) {
    return this.http.post<LeaveRequest>(`${URL}/${id}/reject`, { version, reason });
  }
}
