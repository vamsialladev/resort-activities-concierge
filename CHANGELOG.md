# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
### Added
- Demo data when the database can't be reached: the schedule and the chat run on the built-in synthetic seed, with a
  "Demo data" banner, and go back to live data by themselves. Booking requests and share links are off meanwhile;
  the Staff page and shared conversations still show the short message (decision 18).
### Fixed
- The live app shows live data again (2026-12-26). Cause: an out-of-date `DATABASE_URL` in the app's Streamlit secrets;
  the owner updated it and rebooted the app. Timeline and lessons in [docs/INCIDENTS.md](docs/INCIDENTS.md).
- When the database can't be reached, pages show a short message instead of a stack trace, and the reason goes to the
  app log with secrets masked. The first connection now goes through the cold-start retry; before, creating the
  tables connected first, without it (decision 2).
- `/concierge`, `/about` and saved chat addresses (`/concierge?v=...`) work as the first page opened after a server
  start, and Streamlit's automatic page menu no longer appears there. The page files moved from `pages/` to `views/`;
  the addresses are the same (decision 17).
### Security
- `pypdf` 6.21 → 7.2.0, through `hotel-tools-mcp`: the fix for CVE-2026-150312 (a crafted PDF can use a lot of memory).
- `pillow` CVE-2026-137940 has no fixed version yet. The audit skips it until 2027-01-31, then reports it again
  (decision 16).

## [1.2.0] - 2026-10-26
### Added
- `hotel_policy` tool: hotel-wide policy from the stage 7 MCP server, as the guest role (decision 12).
- AG-UI events for every answer; the Steps panel is drawn from them; guest and staff decisions as CUSTOM events
  (decision 13, docs/AGUI_EVENTS.md).
- AP2 sandbox payment mandates for paid activities: database price, guest approval button, $300 a day per
  conversation, staff approve only after the guest (decision 14, docs/AP2_SANDBOX.md). No real money.
- `guest_services` tool: hands staff requests to the stage 2 Guest Request Agent over A2A, with a front-desk
  fallback (decision 15). Optional `requirements-agents.txt`.
- 11 AP2 red-team cases; eval split `protocols` (6 cases).
### Fixed
- The answer's AG-UI text message now closes before the final state snapshot.
- The Mountain Lodge FAQ's dog rule ("cabin rooms only") contradicted the hotel's pet policy; it now agrees.

## [1.1.0] - 2026-10-25
### Added
- Shared guardrails, tracing and ops log from [hotel-ai-platform](https://github.com/vamsialladev/hotel-ai-platform)
  v0.1.2 (`src/concierge/ops.py`, decision 11): input check before the rewrite and the model, output check on the
  answer against the turn's tool results, one trace per message (rewrite, model turns, tool calls), "Reference: ..."
  on errors, Staff → Traces, JSON startup logs, privacy note in the sidebar.
- Red-team suite in CI (`scripts/run_redteam.py`, docs/RED_TEAM.md) and a CycloneDX SBOM artifact.
### Changed
- Staff page: `ADMIN_PASSWORD` (STAFF_PASSWORD still accepted), shared 5-try lockout, hidden until signed in, absent
  without a password.
- FAQ quarantine also uses the shared patterns (red-team rt31).
- `?source=keepawake` visits stop before the database is touched.

## [1.0.0] - 2026-10-24

### Added

- Today & Tomorrow schedule for both properties (14 days from weekly templates), filters for kids, time of day and
  indoor/outdoor, "starting in the next hour", finished sessions marked.
- Concierge chat (Claude Haiku 5.5, five tools): activities with real times, ages, places and prices; cited FAQ
  answers (hybrid BM25 + embeddings, RRF); booking requests that stay PENDING and need the guest's own "yes";
  follow-ups rewritten; streamed answers with a step timeline; saved conversations per anonymous visitor; share
  links; suggested next messages; staff updates in the chat.
- Staff page: password sign-in, approve / decline (books the places, notifies the guest), analytics (top and
  unanswered questions, viewed vs requested, ignored activities, peak times), room QR codes.
- Neon Postgres via `DATABASE_URL` with a small pool and cold-start retries; SQLite when it isn't set.
- Limits per visit, per minute and per day (questions and cost), counted in the database.
- Eval: 61 dev + 15 held-out cases × 3 runs, 36 retrieval questions, re-score gate in CI; business case calculator.
