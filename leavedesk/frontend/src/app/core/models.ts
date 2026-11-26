export type LeaveType = 'ANNUAL' | 'SICK' | 'CASUAL';
export type LeaveStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'CANCELLED';
export type DayPart = 'FULL' | 'MORNING' | 'AFTERNOON';
export type LoadState = 'loading' | 'success' | 'error';

export interface User {
  id: number;
  name: string;
  email: string;
  role: 'EMPLOYEE' | 'MANAGER';
}

export interface LoginResult {
  access_token: string;
  user: User;
}

export interface Balance {
  leave_type: LeaveType;
  year: number;
  entitled: number;
  used: number;
  remaining: number;
}

export interface LeaveRequest {
  id: number;
  employee_id: number;
  employee_name: string;
  leave_type: LeaveType;
  start_date: string;
  end_date: string;
  day_part: DayPart;
  days: number;
  reason: string;
  status: LeaveStatus;
  decision_note: string | null;
  version: number;
}

export interface Clash {
  employee_name: string;
  start_date: string;
  end_date: string;
}

export interface Holiday {
  day: string;
  name: string;
}

export interface LongWeekend {
  leave_start: string;
  leave_end: string;
  leave_days: number;
  off_start: string;
  off_end: string;
  days_off: number;
  holidays: string[];
}

export interface TeamLeave {
  employee_name: string;
  start_date: string;
  end_date: string;
  day_part: DayPart;
}

export interface TeamCalendar {
  holidays: Holiday[];
  leave: TeamLeave[];
}

export interface HistoryStep {
  action: string;
  actor_name: string;
  at: string;
}

export interface NewLeave {
  leave_type: LeaveType;
  start_date: string;
  end_date: string;
  day_part: DayPart;
  reason: string;
}

export interface AppNotification {
  id: number;
  event: string;
  message: string;
  request_id: number;
  read: boolean;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}
