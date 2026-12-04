# LeaveDesk API specification

Base URL `http://localhost:8000`. Swagger is at `/docs`. All routes except login and health need
`Authorization: Bearer <token>`.

## Endpoints

| Method | Path | Who | Request | Success | Errors |
|---|---|---|---|---|---|
| POST | /auth/login | Anyone | email, password | 200 token | 401, 422 |
| GET | /auth/me | Signed in | - | 200 user | 401 |
| GET | /employees/{id}/balance | Self or their manager | - | 200 list of balances | 401, 403, 404 |
| GET | /employees | Manager | query: search | 200 list, at most 20 | 401, 403, 422 |
| GET | /holidays | Signed in | - | 200 list of day and name, until the end of next year | 401 |
| GET | /leave-days | Signed in | query: start_date, end_date, day_part | 200 number of working days | 401, 422 |
| GET | /leave-cover | Signed in | query: start_date, end_date, day_part | 200 `short_days`: dates on which the department would be short | 401, 422 |
| GET | /long-weekends | Signed in | - | 200 list of suggestions, until the end of next year | 401 |
| GET | /team-calendar | Manager | query: month, for example 2026-12 | 200 holidays and approved leave of the team | 401, 403, 422 |
| POST | /leave-requests | Employee | leave_type, start_date, end_date, day_part, reason. Optional `Idempotency-Key` header | 201 request | 401, 409, 422 |
| GET | /leave-requests | Employee or manager | query: status, employee_id, sort, limit, cursor | 200 page | 400, 401, 403 |
| GET | /leave-requests/{id} | Owner or their manager | - | 200 request | 401, 404 |
| GET | /leave-requests/{id}/history | Owner or their manager | - | 200 list of action, actor_name, at, oldest first | 401, 404 |
| GET | /leave-requests/{id}/clashes | Manager | - | 200 approved leave of the rest of the team on those dates | 401, 403, 404 |
| POST | /leave-requests/{id}/approve | Manager | optional version | 200 request | 401, 403, 404, 409 |
| POST | /leave-requests/{id}/reject | Manager | reason, optional version | 200 request | 401, 403, 404, 409, 422 |
| DELETE | /leave-requests/{id} | Owner | - | 200 cancelled request | 401, 403, 404, 409 |
| GET | /notifications | Self | query: unread, limit, cursor | 200 page, unread first | 400, 401 |
| POST | /notifications/{id}/read | Owner | - | 200 notification | 401, 404 |
| POST | /notifications/read-all | Self | - | 200 count | 401 |
| GET | /notifications/stream | Self | token header or `access_token` query | SSE stream | 401 |
| GET | /health | Anyone | - | 200 | - |

Notes

- `GET /leave-requests` gives an employee their own requests. A manager sees their team by default and
  can pass their own id in `employee_id`. Asking for someone else's is 403.
- `sort` is `date` or `-date` (default, newest first).
- A page is `{"items": [...], "next_cursor": "..." or null}`. Pass `next_cursor` back as `cursor`.
- A request that exists but belongs to another team is 404, so ids cannot be guessed.
- The same `Idempotency-Key` from the same person returns the first request again.
- Five wrong passwords lock the account for 10 minutes. The answer is the same 401 (added on Day 3).
- Each department has `min_present`, the people who must be at work on every working day. Approving is
  refused with 409 TEAM_TOO_SHORT when it would leave fewer. The person's own leave is not counted.
- The stream also accepts the token in the query because the browser's EventSource cannot send headers.

## Schemas

- Login response: `{"access_token", "token_type", "user": {"id", "name", "email", "role"}}`
- Leave request: `id, employee_id, employee_name, leave_type, start_date, end_date, day_part, days, reason, status, decided_by, decision_note, version, created_at`
- Balance: `leave_type, year, entitled, used, remaining`
- Long weekend: `leave_start, leave_end, leave_days, off_start, off_end, days_off, holidays`
- Team calendar: `holidays` (day, name) and `leave` (employee_name, start_date, end_date, day_part)
- History step: `action` (SUBMITTED, APPROVED, REJECTED or CANCELLED), `actor_name`, `at`
- Notification: `id, event, message, request_id, read, created_at`

## Errors

Every error has the same shape:

```json
{"error": {"code": "OVERLAPPING_LEAVE", "message": "these dates overlap another request", "details": []}}
```

| Status | Codes |
|---|---|
| 400 | BAD_REQUEST |
| 401 | NOT_AUTHENTICATED, LOGIN_FAILED |
| 403 | NOT_ALLOWED |
| 404 | NOT_FOUND |
| 405 | METHOD_NOT_ALLOWED |
| 409 | OVERLAPPING_LEAVE, INVALID_TRANSITION, STALE_REQUEST, BALANCE_TOO_LOW and TEAM_TOO_SHORT (on approve) |
| 422 | VALIDATION_ERROR, INVALID_REQUEST, POLICY_VIOLATION, INSUFFICIENT_BALANCE |
| 500 | SERVER_ERROR |
| 503 | TRY_AGAIN (database lock or timeout) |

## Acceptance criteria

| # | Given / when | Then | Test |
|---|---|---|---|
| A1 | Right email and password | 200 and a token | `test_login_and_me` |
| A2 | Wrong password or unknown email | 401 with the same message | `test_wrong_password_and_unknown_email_look_the_same` |
| A3 | No token, a broken token or an expired token | 401 | `test_routes_need_a_token`, `test_bad_tokens` |
| A4 | Employee reads own balance, manager reads a team member's | 200 | `test_balance` |
| A5 | Employee reads someone else's balance | 403 | `test_balance` |
| A6 | Valid leave request | 201, PENDING | `test_apply` |
| A7 | Overlapping dates | 409 | `test_overlap_is_409` |
| A8 | Bad dates, short reason, policy or balance problem | 422 | `test_bad_requests_are_422` |
| A9 | List with status, employee_id, sort and limit | filtered, sorted, paged | `test_list_filters_and_sorts`, `test_list_pages` |
| A10 | Employee lists someone else's requests | 403 | `test_bad_list_parameters` |
| A11 | Read a request: owner and manager / others / missing | 200 / 404 / 404 | `test_get_one` |
| A12 | Manager approves | 200, balance drops | `test_approve_drops_the_balance` |
| A13 | Employee or another manager approves | 403 | `test_only_the_manager_can_decide` |
| A14 | Approve or reject when not pending | 409 | `test_decide_twice_is_409` |
| A15 | Reject without a reason | 422 | `test_reject` |
| A16 | Owner cancels pending / decided / someone else's | 200 / 409 / 403 | `test_cancel` |
| A17 | Notifications list | unread first, filter works, paged | `test_unread_come_first`, `test_pages` |
| A18 | Mark read, mark all read, someone else's | 200 / 200 / 404 | `test_unread_come_first`, `test_read_all`, `test_cannot_read_someone_elses` |
| A19 | Submit, approve, reject, cancel | notifier queued as a background task | `test_actions_queue_the_notifier` |
| A20 | New notification | pushed on the stream of that user only | `test_stream_sends_only_your_own`, `test_new_notification_reaches_the_stream` |
| A21 | Any request | X-Request-ID header and one log line | `test_every_response_has_a_request_id`, `test_server_error_has_a_request_id` |
| A22 | Unexpected error | 500 without details | `test_unexpected_error_hides_the_details` |
| A23 | Dates with a holiday inside / only a holiday | holiday not counted / 422 | `test_holiday_is_not_counted` |
| A24 | GET /holidays | upcoming ones, in date order | `test_list_is_upcoming_and_in_order` |
| A25 | Numbers that are too big, a NUL character | 422 | `test_huge_numbers_are_refused`, `test_nul_character_is_refused` |
| A26 | Broken JSON or cursor | 400 | `test_broken_json_is_400`, `test_bad_cursor_is_400` |
| A27 | Person without a manager applies | 422 | `test_manager_without_a_manager_cannot_apply` |
| A28 | Five wrong passwords | account locked, same 401 | `test_account_locks_after_five_wrong_passwords` |
| A29 | Team member already off / other dates / not the manager | listed / empty / 403 or 404 | `test_clashes_show_approved_leave_of_the_team`, `test_clashes_ignore_other_dates_and_own_leave`, `test_clashes_are_only_for_the_manager` |
| A30 | Days preview, good and bad dates | number of days / 422 | `test_days_preview`, `test_days_preview_refuses_bad_dates` |
| A31 | Holiday one or two working days from a weekend | suggested, in date order | `test_long_weekends_use_the_saved_holidays` |
| A32 | Team calendar: approved / pending or another team | listed without type and reason / not listed | `test_calendar_shows_approved_leave_and_holidays`, `test_calendar_leaves_out_other_teams` |
| A33 | Team calendar: employee / bad month | 403 / 422 | `test_calendar_is_only_for_managers`, `test_calendar_refuses_a_bad_month` |
| A34 | History: owner and manager / others / missing | steps in order / 404 / 404 | `test_history_lists_each_step`, `test_history_is_private` |
| A35 | Approve when the department would be too short / at the same moment | 409 TEAM_TOO_SHORT / only one approved | `test_approve_refuses_when_the_team_would_be_too_short`, `test_parallel_approvals_keep_the_team_cover` |
| A36 | Cover check before applying | short dates listed | `test_cover_warns_before_applying` |

## Plan

1. Settings and password/token helpers
2. Error handlers and middleware
3. Login and balance
4. Leave request endpoints
5. Notification endpoints and stream
6. Tests for A1 to A36
7. Dockerfile and compose

## Changes

| When | Change |
|---|---|
| Day 3 | Five wrong passwords lock the account (A28) |
| After Day 4 | Holidays are not counted, `GET /holidays` (A23, A24) |
| After Day 4 | Huge numbers, a NUL character, broken JSON and cursors are refused (A25, A26) |
| After Day 4 | A person without a manager cannot apply (A27) |
| After Day 4 | Team clash warning and days preview (A29, A30) |
| After Day 4 | Long weekend finder and team calendar (A31 to A33) |
| After Day 4 | Request history (A34) |
| After Day 4 | Team cover rule, `GET /leave-cover` (A35, A36) |
