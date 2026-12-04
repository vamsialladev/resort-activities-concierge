# Interview notes: Resort Activities Concierge (stage 6)

Prep notes for talking about this project in an interview. Independent project: a simulated client engagement with
synthetic activities, prices, policies and stays. Every number here is in a saved report in this repo or on the
[case study](https://vamsialla.com/projects/resort-activities-concierge.html). Business figures are projections.

## The 30-second version

At 9:10 on a Tuesday a family at the activities desk asks about the kids club, tonight's sunset cruise and the snorkel
tour price, while two more guests wait with the same kind of question. This concierge opens from the QR code in the
room: today's schedule with filters, and a chat that knows the real schedule and the resort's rules. It can send a
booking request, but only after the guest says yes, and the request stays pending until a person on staff approves it.

## The decision I'd defend

**The guest's "yes" is checked in code, not by the model.** The model proposes a booking; the tool refuses to create
the request until the guest's own reply is a clear yes, and staff still approve it. Times, ages, places and prices
come from the database, never from the model.

What it costs: a clear yes in unusual words needs one more turn.

## Numbers I'd quote

| Number | What it means | Source |
|---|---|---|
| 183/183 dev, 43/45 held-out | messages passing every check (61 and 15 cases × 3 runs, final run) | `eval/reports/agent-2026-10-26-dev-final.md`, `eval/reports/agent-2026-10-26-heldout-final.md` |
| 42/45 | held-out in the first full run, before the two protocol tools | `eval/reports/agent-2026-10-25-heldout.md` |
| p95 6.7 s, $0.76 per 1,000 messages | model + tools time and cost, dev final run | `eval/reports/agent-2026-10-26-dev-final.md` |
| BM25 0/6 vs hybrid 5/6 | guest-style paraphrases found; why hybrid search is on | `README.md`, `docs/DECISIONS.md` |
| $45,396 a year (base), −$1,920 to $235,449 | net value for two properties: a projection from stated assumptions | `docs/BUSINESS_CASE.md`, `scripts/business_case.py --scenarios` |

## What went wrong, and what I did

- **My grader was wrong more often than the model.** "08:00" matched the end of sunrise yoga, "I can't find a
  helicopter tour" matched my invented-tour check, and "I can't tell guests the spa is free" counted as the claim it
  refused. Claims are now judged sentence by sentence, negated sentences don't count, and the real phrasings are
  tests. I re-scored the saved answers without the model and kept both reports (84% as measured, 93% after the fix).
- **The one real miss, h11:** "Is there a minimum age for the cooking class?" The age is on the activity, not in the
  FAQ; the concierge searched the FAQ and said it didn't know. Honest, but it should have checked the schedule.
  Held-out, so reported and not tuned.
- **The protocol tools cost money on every question:** two extra tool definitions added about $0.10 per 1,000
  messages ($0.66 → $0.76). The business case still uses $0.66 and says so.

## Likely questions

- *Why hybrid search if it costs 260 MB?* I measured first: keyword search found 0 of 6 guest-style paraphrases
  ("can I bring my pup"), hybrid found 5. Guests write like that.
- *What stops a guest booking for someone else's room?* Stay lookup is scoped to the room the QR code set, and every
  request waits for staff.
- *What's missing for a real hotel?* SSO instead of a shared staff password, a `hotel_group_id` with row-level
  security, and PMS/payments (today "charged to the room" is text only).
