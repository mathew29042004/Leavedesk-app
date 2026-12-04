# LeaveDesk - Specification

LeaveDesk is a small app where employees apply for leave and managers approve or reject it.
This document covers Capstone 1 (the leave rules). The API is in `API_SPEC.md`, the database in
`SCHEMA.md` and the screens in `UI_SPEC.md`.

## 1. Entities

| Entity | Fields |
|---|---|
| Employee | id, name, email, department, manager id |
| Department | name, people who must be at work on every working day (`min_present`) |
| Manager | an Employee who can approve or reject the leave of their own team |
| LeaveType | ANNUAL, SICK, CASUAL |
| LeaveRequest | id, employee, leave type, start date, end date, day part (FULL, MORNING, AFTERNOON), reason, days, status, decided by, decision note, version |
| LeaveBalance | employee, leave type, year, entitled, used. Remaining = entitled - used |
| Notification | id, recipient, event, message, leave request, read flag, created at |

A request starts as PENDING and can move once, to APPROVED, REJECTED or CANCELLED.

### Who is notified

| Event | Employee | Manager |
|---|---|---|
| Submitted | yes | yes |
| Approved | yes | no |
| Rejected | yes | no |
| Cancelled | yes | yes |

## 2. Functional requirements

**FR-1 Apply for leave**
- Given Divya has 24 annual days left, when Divya applies for Monday to Wednesday in two weeks, then a
  PENDING request of 3 days is created.
- Given an employee without a manager, when they apply, then it is refused because nobody could approve it.
- Given dates after the end of next year, when Divya applies, then it is refused.
- Given the reason is shorter than 3 or longer than 200 characters, when Divya applies, then the request is refused.

**FR-2 Count only working days**
- Given a request from Friday to Monday, when the days are counted, then the result is 2.
- Given a holiday inside the dates, when the days are counted, then the holiday is not counted.
- Given only weekend days and holidays, when Divya applies, then it is refused because it has no working days.

**FR-3 Half days**
- Given a single working day and day part MORNING or AFTERNOON, when Divya applies, then it counts as 0.5 days.
- Given more than one date and a half day part, when Divya applies, then the request is refused.

**FR-4 No overlapping requests**
- Given a PENDING or APPROVED request for 10 to 12 June, when Divya applies for 12 to 14 June, then it is refused as overlapping.
- Given the earlier request was REJECTED or CANCELLED, when Divya applies for the same dates, then it is accepted.

**FR-5 Balance check**
- Given 1 day left, when Divya applies for 2 days, then it is refused for insufficient balance.
- Given two pending requests that together are more than the balance, when the second one is approved, then the approval is refused.

**FR-6 Leave policies**
- Annual: 24 days a year, at least 7 days' notice.
- Sick: 12 days a year, can be entered up to 3 days after it started.
- Casual: 10 days a year, one day at a time, cannot start in the past.
- Given annual leave starting tomorrow, when Divya applies, then it is refused by the policy.

**FR-7 Approve and reject**
- Given a PENDING request, when the employee's manager approves it, then it becomes APPROVED and the days are added to used.
- Given a PENDING request, when the manager rejects it with a reason, then it becomes REJECTED and the balance does not change.
- Given someone who is not the employee's manager, when they approve or reject, then it is refused.
- Given no reason, when the manager rejects, then it is refused.

**FR-8 Cancel**
- Given their own PENDING request, when the employee cancels it, then it becomes CANCELLED.
- Given an APPROVED, REJECTED or CANCELLED request, when anyone tries to change it, then it is refused as an invalid transition.

**FR-9 Notifications**
- Given any of the four events, when it succeeds, then everyone in the table above gets a notification, sent at the same time.
- Given the action fails, then nobody is notified.

**FR-10 Audit**
- Given any service call, when it finishes or fails, then one log line has the action, result and time taken. The reason text is never logged because it may be about health.

**FR-11 Help before deciding**
- Given approved leave of a team member on the same dates, when the manager approves another request, then the manager sees who is off. It is a warning, the manager can still approve.
- Given valid dates, when the employee fills in the form, then the number of working days is shown before submitting.

**FR-12 Long weekend finder**
- Given Republic Day on Tuesday 26 January, when Divya opens the form, then Monday 25 January is suggested: 1 day of leave, 4 days off.
- Given a suggestion, then it uses 1 or 2 days of leave, gives at least 4 days off and has a holiday in it.
- Given leave that would start within the 7 days' notice, or run over two years, then it is not suggested.

**FR-13 Team calendar**
- Given approved leave in the team, when the manager opens a month, then the working days show who is off.
- Given pending leave or another team's leave, then it is not shown. The leave type and the reason are never shown.

**FR-14 Request history**
- Given a request that was submitted and approved, when the employee or their manager opens its history, then
  they see each step in order with who did it and when.
- Given anyone else, when they ask for the history, then the request looks missing.

**FR-15 Team cover**
- Given Engineering has 3 people and needs 2 at work, and Joel's leave on 10 June is approved, when Latha
  approves Divya's leave on 10 June, then it is refused with `TeamTooShortError` and the request stays pending.
- Given two managers approve leave in one department at the same moment, then the rule still holds: only
  what fits is approved.
- Given dates on which the department would be short, when the employee picks them, then a warning shows
  before submitting. It is only a warning; the manager decides.

## 3. Edge cases and validation rules

| # | Case | Result |
|---|---|---|
| E1 | End date before start date | `InvalidLeaveRequestError` |
| E2 | Weekend inside the range | Weekend days are not counted; if nothing is left, `InvalidLeaveRequestError` |
| E3 | Overlapping request | `OverlappingLeaveError` |
| E4 | Not enough balance | `InsufficientBalanceError` |
| E5 | Half day over several dates | `InvalidLeaveRequestError` |
| E6 | Request goes across two years | `InvalidLeaveRequestError` (apply once per year) |
| E7 | Morning and afternoon on the same date as two requests | Counts as overlapping |
| E8 | Deciding a request that is not pending | `InvalidTransitionError` |
| E9 | Only holidays, or a half day on a holiday | `InvalidLeaveRequestError` |
| E10 | Employee without a manager | `InvalidLeaveRequestError` |
| E11 | Dates after the end of next year | `InvalidLeaveRequestError` |
| E12 | Approving would leave fewer than `min_present` people of the department at work on a working day | `TeamTooShortError` |
| E13 | The person's own approved leave on those dates | not counted against them |

Holidays were added after the capstone brief. They are saved once a year with `import_holidays`. Changing the
list later does not change requests that already exist.

## 4. Task breakdown

| Task | Requirement | Code |
|---|---|---|
| Models and validators | FR-1, FR-3, E1, E5, E6 | `domain/models.py` |
| Working days, overlap | FR-2, FR-4, E2, E9 | `domain/dates.py` |
| Yearly holidays | FR-2, E9 | `import_holidays.py` |
| Long weekends | FR-12 | `domain/long_weekends.py` |
| Team calendar | FR-13 | `api/routes/planning.py` |
| Request history | FR-14 | `db/repository.py`, `api/routes/leave.py` |
| Balance and policies | FR-5, FR-6 | `domain/policies.py` |
| Exceptions | all edge cases | `domain/exceptions.py` |
| Storage | FR-4, FR-5 | `domain/repository.py` |
| Apply, approve, reject, cancel | FR-1 to FR-8, E3, E4, E7, E8, E10, E11 | `domain/service.py` |
| Notifiers | FR-9 | `domain/notifications.py` |
| Audit and timer | FR-10 | `domain/audit.py` |
| Team cover | FR-15, E12, E13 | `domain/cover.py`, `db/repository.py` (`get_cover`) |
| Demo | all | `demo.py` |

## 5. Changes

| When | Change |
|---|---|
| Day 3 | Balance checked again on approval, under a lock |
| After Day 4 | Own leave limits; holidays; no request without a manager or after the end of next year |
| After Day 4 | Reason 3 to 200 characters; team clash warning; days preview |
| After Day 4 | Long weekend finder; team calendar |
| After Day 4 | Request history |
| Later | Team cover rule (FR-15); more demo people in Human Resources and Sales |
