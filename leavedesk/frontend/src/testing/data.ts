import { LeaveRequest } from '../app/core/models';

export function signIn(role: 'EMPLOYEE' | 'MANAGER' = 'EMPLOYEE') {
  const user = { id: 3, name: 'Divya Nair', email: 'divya@example.com', role };
  sessionStorage.setItem('leavedesk-login', JSON.stringify({ access_token: 'abc', user }));
}

export function makeRequest(id: number): LeaveRequest {
  return {
    id,
    employee_id: 3,
    employee_name: 'Divya Nair',
    leave_type: 'ANNUAL',
    start_date: '2026-12-07',
    end_date: '2026-12-08',
    day_part: 'FULL',
    days: 2,
    reason: `Reason ${id}`,
    status: 'PENDING',
    decision_note: null,
    version: 1,
  };
}
