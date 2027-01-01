# MediFlow AI: Master Fix Prompt

Use this file as the full instruction for a coding agent (or developer) working in this repository.
It covers every known defect found in the December 2026 audit. The AI chatbot is a separate, later phase.

## Role and goal

You are a senior Django + React engineer. Fix the defects below so that every feature does what its
screen says it does. Do not add new features, redesign screens or refactor unrelated code.

## Ground rules

1. Reproduce a bug before fixing it, and add a regression test for each backend fix.
2. Never weaken or delete an existing test to make it pass. Change one only when it asserts the bug itself, and say so.
3. Never write a real password, API key or token in the repository.
4. Every model change needs a migration that is safe on existing data.
5. Do not call state-changing endpoints on the live site.
6. Do not commit, push or deploy without the owner's approval.

## Part A: Security

| ID | Fix | Accepted when |
|---|---|---|
| A1 | Seeding must not reset passwords or put known passwords in production. Read them from environment variables. Remove seeding from the login request. | Re-running the seed keeps a changed password. With `DEBUG=False` and no variables, no demo account is created. |
| A2 | Limit password reset codes to 5 wrong attempts and throttle the reset endpoints. | The correct code is refused after 5 wrong ones. |
| A3 | Throttle login per account as well as per IP. | Changing `X-Forwarded-For` does not avoid the limit. |
| A4 | Delete the public `/api/system/migrate/` endpoint and migrations run from inside requests. | The URL returns 404. |
| A5 | Allow only known frontend origins through CORS. | An unknown origin gets no CORS header; the live frontend does. |
| A6 | Apply Django's password validators at registration, reset and change. | `123456` is refused with a clear message. |
| A7 | Escape user text in every HTML email. | A booking reason containing HTML appears as plain text. |
| A8 | Use production settings in WSGI/ASGI and refuse a missing or placeholder `SECRET_KEY`. | Production does not start with the placeholder key. |
| A9 | Update vulnerable npm packages. | `npm audit` is clean, and the build passes. |

## Part B: Backend behaviour

| ID | Fix | Accepted when |
|---|---|---|
| B1 | Send booking and cancellation notifications once, after the database commit. | One notification and one email per recipient. |
| B2 | Replace the retired Groq model and make the model configurable. | A real request returns an answer. |
| B3 | Never store an AI error message as a report summary; ignore ones already stored. | A summary is generated once the AI recovers. |
| B4 | Rejecting works only for pending doctors and is logged as `DOCTOR_REJECTED`. | An approved doctor and their records survive. |
| B5 | Treat email addresses as case-insensitive. | Login works in any case; a duplicate in another case is refused. |
| B6 | Respect doctors' working days and the Sunday closure by default. | A Mon-Fri doctor cannot be booked on Sunday. |
| B7 | The last slot must end by closing time. | A 9-5 doctor's last slot is 16:30. |
| B8 | A patient cannot hold two appointments at the same date and time. | The second booking returns 400. |
| B9 | Validate profile updates. | A bad date of birth returns 400, and nothing is saved. |
| B10 | Email links must point to pages that exist, and names must not show "Dr. Dr.". | Every link matches a frontend route. |

## Part C: Frontend behaviour

| ID | Fix | Accepted when |
|---|---|---|
| C1 | Use the local date, not the UTC date, for "today" and calendars. | At 01:00 IST, "today" is the current Indian date. |
| C2 | Show "saved" only after the server has saved. | A failed save shows the server's error. |
| C3 | Do not log the user out when the server is only down or slow. | Only a 401 clears the session. |
| C4 | Return the user to the page they asked for after login. | An email link opens its page after login. |
| C5 | Remove the fake support ticket confirmation. | The form opens a real email to support. |
| C6 | Match password hints to the server rule of 8 characters. | No screen says 6. |

## Part D: Verification

Run the full backend suite, the new regression tests, `makemigrations --check`, `npm audit` and the
frontend build. Then run the app locally and check the main patient, doctor and admin flows.

## Part E: Needs the owner

- Restore or replace the live Render database.
- Set the production environment variables listed in `DEPLOYMENT.md`.
- Choose permanent storage for uploaded reports; Render's free disk is wiped on restart.
- Choose how daily reminders run in production; Celery Beat needs its own service.
- Decide whether admin/doctor preference switches, which are stored only in the browser, should become real features.

## Out of scope

The new AI chatbot. Start it only after Parts A to D pass.
