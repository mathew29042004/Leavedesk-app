# Database schema

PostgreSQL 17, SQLAlchemy 2 models in `backend/leavedesk/db/models.py`, changes only through Alembic in
`backend/migrations`.

## Tables

| Table | What it holds | Important rules |
|---|---|---|
| tenants | companies | unique name |
| departments | departments of a tenant, `min_present` people must be at work each day | unique name per tenant, min_present >= 0 |
| employees | people, with their manager | unique email per tenant |
| users | login accounts, failed logins, lock time | one per employee, unique email per tenant |
| leave_types | ANNUAL, SICK, CASUAL and days per year | unique code per tenant |
| holidays | company holidays | unique day per tenant; the API can only read it |
| leave_requests | the requests | CHECK dates, days, status, day part, reason length; EXCLUDE on overlap; unique idempotency key per employee |
| leave_balances | entitled and used per person, type and year | unique; CHECK 0 <= used <= entitled |
| leave_ledger | every change of a balance | append only; sum(change) = entitled - used |
| audit_log | who did what to which request | append only |
| notifications | in-app notifications | partial index on unread rows |
| notification_outbox | notifications waiting to be sent | partial index on NEW rows |

Every business table has `tenant_id`.

## Decisions

**Keys: identity or UUIDv7?** We use `bigint` identity. There is one database, ids are 8 bytes instead of
16, and new rows go to the end of the index. UUIDv7 is also ordered and is better when ids are made in
several places or must not be guessed. Our ids can be guessed, so every endpoint checks the owner and
returns 404 for other people's requests.

**Leave type: lookup table. Status: CHECK.** A company can add a leave type or change the days per year,
so leave types are rows. Statuses are fixed because the code depends on them, so a CHECK on text is
enough. We did not use ENUM: adding a value is easy but removing one is not.

**Days: `numeric(5,1)`.** Half days need one decimal, and float can give rounding errors in sums.

**Audit columns: `timestamptz`.** It stores one exact moment whatever the server's time zone. Leave dates
are `date` because a leave day has no time.

**Overlap: EXCLUDE.** The service checks first to give a clear message, but two requests at the same moment
can both pass that check. The constraint `ex_leave_requests_overlap` (btree_gist, daterange with `&&`)
lets only one in. It only looks at PENDING and APPROVED rows.

**Foreign keys** are not indexed automatically, so each one has an index. A test checks this.

**N+1 queries.** Relationships are `lazy="raise"`, so a forgotten load is an error, and `selectinload` is written where it
is needed. Set `LEAVEDESK_DATABASE_ECHO=true` to see every statement; a test counts the queries of the list.

**Pending days are not reserved.** A request is checked against the balance when it is made and again when
it is approved.

## Approving a request

One transaction, in `LeaveService.approve`:

1. read the request
2. lock the department row (`SELECT ... FOR UPDATE`), then count the approved leave of the others in the
   department on each working day; refuse if fewer than `min_present` would be at work
3. lock the balance row (`SELECT ... FOR UPDATE`)
4. check and change the balance, add a ledger row
5. update the request (the version must be the same as in step 1, otherwise 409)
6. add the audit row and the outbox rows

The department lock makes two approvals in one department wait for each other, so both cannot take the last
place. The department is always locked before the balance, so two approvals never wait for each other in a
circle (no deadlock).

If any step fails, nothing is saved.

## Notifications

The outbox row is saved in the same transaction as the change, so a rolled back change never sends
anything. After the response a background task runs the worker, and a thread checks every 3 seconds for rows left behind. The worker
takes one row with `FOR UPDATE SKIP LOCKED`, sends the email, inserts into `notifications` and marks the
row SENT. A trigger on `notifications` calls `pg_notify`, and the API listens and pushes it to the open
SSE streams. If the server stops between the email and the commit, the email can be sent twice.

## Roles

| Role | Used by | Rights |
|---|---|---|
| leave_owner | Alembic, tests | owns the tables |
| leave_api | the API | SELECT, INSERT, UPDATE. No DDL, no DELETE, cannot change ledger or audit rows |

`leave_api` has statement_timeout 4s, lock_timeout 3s and idle_in_transaction_session_timeout 20s. The lock
timeout is shorter than the statement timeout, so waiting for a lock gives its own error.

## Changes

| Migration | Change |
|---|---|
| 0001 | All tables, constraints, triggers and roles (Day 3) |
| 0002 | Partial, composite and trigram indexes, measured in `PERF.md` (Day 3) |
| 0003 | `holidays` table, read only for the API (after Day 4) |
| 0004 | Reason of 3 to 200 characters instead of 5 to 500 (after Day 4) |
| 0005 | `departments.min_present`, the team cover rule; 2 for Engineering and 1 for Finance in the demo (new demo departments get theirs from the seed) |

A change after a migration has run is a new numbered file, never an edit of an old one.
