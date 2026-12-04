# LeaveDesk UI specification

## Screens

| Screen | Path | Who |
|---|---|---|
| Login | /login | Anyone |
| My leave | /leave | Signed in |
| Apply for leave | /leave/apply | Signed in |
| Approvals | /approvals | Managers, lazy loaded |
| Calendar | /calendar | Managers, lazy loaded |
| Toolbar with bell | every page after login | Signed in |

## States

Every list has a loading, an empty and an error state (with Try again). Buttons are disabled while sending.

- **Login**: the app's name with a small week picture, and the sign-in form. Email and password are required. A wrong login shows "Wrong email or password".
- **My leave**: a card for each leave type with the days left and a progress bar, and the total days left (`computed()`). A table with a status
  filter and Previous/Next pages. Pending rows have a Cancel button that asks first.
- **My leave, coming up**: above the cards, the next approved leave and the next holiday with the number of days
  until them. It is left out when nothing is coming or the call fails.
- **My leave, row buttons**: History opens the steps of the request in a dialog. An approved request has
  "Add to calendar", which saves a calendar file (.ics) with the dates only, never the reason.
- **Apply**: type, start date, end date, day part, reason. The end date cannot be before the start date,
  a half day must be one date, the reason is 3 to 200 characters. An error from the server, such as
  overlapping dates (409), shows in the form and the form keeps its values. The form shows how many working days the dates use. The next five holidays are listed beside the form,
  or below it on a phone.
- **Apply, long weekends**: the next four suggestions are listed under the holidays. "Use these dates" fills in the form
  and moves to the reason.
- **Calendar**: one month, Monday first, with Previous and Next. Working days show who is off, holidays show their name.
  On a phone only days with something on them are listed. Empty text: "Nobody is off this month".
- **Approvals**: pending requests of the team with Approve and Reject. Both ask in a dialog; Reject needs
  a reason. Approve shows who else in the team is already off. The row goes away at once and comes back if the server refuses.
- **Bell**: badge with the unread count (`computed()`). The panel lists notifications; opening it marks them
  read. Empty text: "No notifications". A new one shows a snackbar.

## Rules

- The token is kept in sessionStorage. An interceptor adds it to each API call. A 401 goes to login.
- The SSE stream opens after login and closes on logout.
- Colours are set once at the top of `styles.css`: teal, with marigold for the open tab and the bell count. Each
  leave type has its own colour.
- Works at 375 px and on desktop. On a phone each table row becomes a card and the menu goes to a second line.
  Every field has a label and works with the keyboard.
- A button in the top bar switches between light and dark. The choice is remembered in localStorage; without one
  the computer's setting is used.
- The bell's label says the count, for example "Notifications, 2 unread".

## Acceptance criteria

| # | Given / when | Then | Test |
|---|---|---|---|
| U1 | Right login | My leave opens and calls carry the token | Vitest, E2E |
| U2 | Wrong login | message, still on login | Vitest |
| U3 | Any call gives 401 | token removed, login opens | Vitest |
| U4 | My leave opens | balances, total and requests shown | Vitest |
| U5 | Filter or page changes | the right page is loaded | Vitest |
| U6 | End before start, half day over two dates, short reason | field error, nothing sent | Vitest |
| U7 | Server says 409 overlap | message in the form | Vitest |
| U8 | Employee opens /approvals | sent to My leave | Vitest |
| U9 | Manager approves and it works / fails | row gone / row back with a message | Vitest |
| U10 | Notification arrives | snackbar, count goes up | Vitest |
| U11 | Panel opened | all marked read | Vitest |
| U12 | Loading, empty, error | shown | Vitest |
| U13 | Apply, approve, notification, balance drops | full flow | Playwright |
| U14 | 375 px wide | page does not scroll sideways | Playwright |
| U15 | Manager rejects with a reason | employee sees it | Playwright |
| U16 | Cancel, Approve or Reject chosen, then Back | nothing is sent | Vitest |
| U17 | Approve opens and someone is off / the check fails | warning / message, can still approve | Vitest |
| U18 | Dates chosen on Apply | working days shown | Vitest |
| U19 | Long weekend chosen | the form has its dates | Vitest |
| U20 | Calendar opens, Next chosen | people on working days only, next month loaded | Vitest, Playwright |
| U21 | Calendar loading, empty, error | shown | Vitest |
| U22 | My leave opens | next leave and next holiday with days until them | Vitest |
| U23 | History chosen | steps with who and when | Vitest, Playwright |
| U24 | Add to calendar chosen on approved leave | a calendar file with the dates is saved | Vitest, Playwright |
| U25 | Dark mode switched on, page opened again | dark colours, choice kept | Vitest |
| U26 | Dates chosen on Apply and the team would be short | warning with the dates, can still submit | Vitest |

## Changes

| When | Change |
|---|---|
| After Day 4 | Days preview on Apply, clash warning when approving (U17, U18) |
| After Day 4 | New colours and layout; rows become cards on a phone |
| After Day 4 | Back in a dialog did the action; fixed, and the test now waits (U16) |
| After Day 4 | Long weekends on Apply, team calendar for managers (U19 to U21) |
| After Day 4 | Coming up, request history, calendar file and dark mode (U22 to U25) |
| Later | Team cover warning on Apply (U26) |
| Later | Motion: pages rise in, route changes fade, balance rings fill, cards lift, buttons press, pending dot breathes. All off when the system asks for less motion |

## Folders

`core/` (auth, interceptor, guards), `shared/` (small UI parts), `features/login`, `features/leave`,
`features/approvals`, `features/calendar`, `features/notifications`.
