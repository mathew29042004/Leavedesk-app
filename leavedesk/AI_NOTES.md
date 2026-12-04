# AI usage log

Capstones 1 to 4 were built with an AI coding assistant (Claude Code), which wrote the code, tests and documents from
our requirements and decisions. Another team's public repository (naren2601/leave-capstone) was read for reference
before the start, and the layout of this file follows theirs.

## Our requirements and decisions

Several were chosen from options the assistant suggested.

- Follow the workshop plan and keep the code simple
- Annual 24 days with 7 days' notice, sick 12 and 3 days back, casual 10 and one day at a time
- Reason of 3 to 200 characters, account locked for 10 minutes, own waiting times, 8 rows per page
- Own demo people
- Weekends and festival days are not counted, with a free calendar
- Team clash warning for managers, and a days preview for employees
- Long weekend finder, team calendar and a new screen design
- Coming up strip, request history, calendar file and dark mode
- Check the whole project against the plan
- A team cover rule and a live demo server, chosen from the assistant's list of ideas. An AI leave assistant was
  also built, then removed again at our request

## Main prompts (shortened)

1. Build the LeaveDesk application from the workshop PDF. Follow the PDF fully and keep the code simple.
2. Keep the code as simple as you can.
3. Do not count Saturdays, Sundays and festival days, using a free calendar such as Google's.
4. Read and check everything against the PDF and the rules, and improve it.
5. Redesign the frontend.
6. Add a long weekend finder and a team calendar.
7. Add a coming up strip, request history, add to calendar and dark mode.
8. Re-run the speed test and check everything against the PDF again.
9. Add an AI leave assistant, a team cover rule and a live deployment, on your own.
10. Make the UI look more interactive.
11. Remove the AI leave assistant again.

## What was asked and produced

| Step | Produced |
|---|---|
| Day 1 | `SPEC.md`, `leavedesk/domain/`, `demo.py`, unit tests |
| Day 2 | `API_SPEC.md`, `leavedesk/api/`, API tests, Dockerfile and Compose file |
| Day 3 | `SCHEMA.md`, `leavedesk/db/`, migrations, outbox worker, `PERF.md` |
| Day 4 | `UI_SPEC.md`, `frontend/`, Vitest and Playwright tests |
| Extras | holidays, team clash warning, days preview, long weekend finder, team calendar, request history, calendar file, dark mode |
| Later | team cover rule (migration 0005, department lock), `docker-compose.prod.yml` with Caddy, `DEPLOY.md`, motion in the UI (page and route transitions, balance rings, hover and press effects, example chips), all off for people who ask their system for less motion |

## Issues found and fixed

1. **The same request could be approved twice at once.** The days were taken twice. Found by a parallel test. Fixed by
   comparing the version before saving.
2. **The example secret was accepted (security).** The app now refuses to start with it.
3. **Very big numbers and a NUL character gave a 500.** They now get a 422.
4. **A person without a manager could apply.** Nobody could approve it. Now refused.
5. **The history query used the wrong index.** Found by reading the plans. Fixed with a partial unique index.
6. **Two holidays on one date lost a name.** Both names are kept.
7. **Back in the dialog still approved, rejected or cancelled the request.** The test looked before the dialog had
   closed, so it passed. Seen in screenshots during the redesign. Fixed, and the test now waits.

8. **A request that was just approved counted against itself.** When the same request was approved twice at
   once, the second approval saw the first one's leave and gave TEAM_TOO_SHORT instead of STALE_REQUEST. Found
   by the existing parallel test. Fixed by not counting the person's own leave. The new parallel test was
   checked to fail without the department lock.

Rejected: the first leave limits and demo people, and in-memory code left over after Day 3.

## Limits

- Emails are a stub, and one can be sent twice if the server stops between sending and saving.
- Google's holiday dates are general. The company's own list must be checked every year.
- Row-level security and the PWA stretch goals are not done.

## Team review

<!-- Each teammate: add what you checked yourself and anything you changed. -->
