# Incidents

Real problems on the live demo: what visitors saw, why, and what changed. All data in the app is synthetic. No secret
values here.

## 2026-12-26: the live app could not reach its database

| | |
|---|---|
| **Visitors saw** | A `sqlalchemy.exc.OperationalError` stack trace instead of the schedule and the chat. |
| **First seen** | In keep-awake screenshots from 2026-12-23. The real start may be earlier: older screenshots are deleted after 3 days. |
| **Detected** | 2026-12-26 04:00 UTC, by the first keep-awake run that checks what a page shows. |
| **Fixed** | 2026-12-26, between 17:48 UTC (last failed check) and 21:13 UTC (schedule seen working). |
| **Cause** | The `DATABASE_URL` in the app's Streamlit secrets was out of date. |
| **Fix** | The owner replaced it with the current connection string and rebooted the app. No code change was needed for this. |

**How sure the cause is.** Replacing `DATABASE_URL` fixed it, so the old value was the problem. The owner's two candidates
were an old password or an unused, empty database project. The log line with the exact reason was not kept. An empty
database alone does not explain the error: the app fills one by itself on the first visit (tested on Postgres 17 on
2026-12-26). So an old password is the more likely one.

**Checked after the fix (2026-12-26, 21:13-21:16 UTC).** The schedule shows the day's activities. The chat answered a
question about the spa's cancellation policy with the right citation, and the saved conversation was read back from the
database.

**Why it lasted for days**

- The keep-awake check only looked for the "wake up" button, so every run passed while the page showed an error.
- The app showed a stack trace. The retry and the friendly message never ran, because creating the tables connected first
  (decision 2).

**What changed**

- Keep-awake checks each page's own text and fails on an error message (streamlit-keep-awake, since 2026-12-26).
- Pages show a short message, and the reason goes to the app log with secrets masked (decision 2).
- The schedule and the chat run on demo data while the database can't be reached. The page title differs then, so the
  keep-awake check still fails (decision 18).

**Next time**

1. In Streamlit, open Manage app → logs and find the newest line with `"where": "database"`. Note the reason first: a
   reboot can clear the log.
2. `password authentication failed` or an unknown host: copy the current connection string from Neon into `DATABASE_URL`
   in the app's secrets, then reboot the app. A saved secret alone is not enough, because the running app keeps its old
   connection settings.
3. After every password reset in Neon, update `DATABASE_URL` in each app that uses that project, then reboot each one.
