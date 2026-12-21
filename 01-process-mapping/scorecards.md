# Process Scorecards: Lab 1

**Scenario:** Operations Hub, a synthetic multi-branch service business (branches in Nairobi, Eldoret, Mombasa and Kisumu).
**Data source:** the `operations_hub.db` database built in Lab 0 (all data is synthetic).

This file scores three manual processes as automation candidates, estimates the return on automating each, and lists the exceptions a build must handle.

---

## Summary

| # | Process | Score (max 40) | Verdict | Net first-year value | Payback | Build phase |
|---|---|---|---|---|---|---|
| 1 | Service reminders | **33** | Strong candidate: full automation | KES 80,800 | 1.2 months | Phase 2 (n8n / Power Automate) |
| 2 | Low-stock alerts | **35** | Strongest candidate: full automation | KES 178,880 | 1.0 month | Phase 2 and Phase 3 (SQL and Python) |
| 3 | Support ticket triage | **25** | Partial candidate: AI-assisted, human approves | KES 57,467 | 3.0 months | Phase 5 (AI and agents) |

**Scoring guide:** each criterion is scored 1 (low) to 5 (high). Above about 28 out of 40 is a strong candidate. For *Exception rate*, a high score means few exceptions.

**Method used for all three ROI estimates:**

- Hours saved per year = (minutes per run ÷ 60) × runs per year × people involved × **share of the work the automation takes over**
- Annual value = hours saved × hourly cost
- Net first-year value = annual value − build cost − annual maintenance − annual tool cost
- Payback (months) = build cost ÷ (annual value ÷ 12)
- Hourly cost assumed at **KES 800** for every process (a blended rate; replace it with real figures where you have them)
- Build and maintenance time is valued at the same KES 800 per hour
- All assumptions are estimates, labelled as such, to be replaced with measured figures after the build

---

# Process 1: Service Reminders

## Description

Customers should be reminded about an upcoming service so they bring the asset in. Today a service advisor does this by hand every day.

- **Trigger:** daily, a few days before a scheduled job
- **Owner:** Service Advisor, with escalation to the Branch Manager
- **Data used:** `service_jobs`, `assets`, `customers`

## Manual process today

1. Service advisor opens the job schedule.
2. They filter for jobs scheduled in the next few days.
3. They look up the asset and the customer's contact details.
4. They check whether the customer has already been contacted.
5. They choose a channel (phone, email or WhatsApp).
6. They write and send the reminder.
7. They record that the customer was contacted.
8. If there is no reply within 3 days, they follow up.
9. They confirm the slot or rebook it.

## SIPOC

| Suppliers | Inputs | Process | Outputs | Customers |
|---|---|---|---|---|
| Scheduling data (`service_jobs`), customer records (`customers`), asset records (`assets`) | Job date, job type, asset registration, customer name, phone and email | Daily check, validate contact details, build message, send, log, follow up | Reminder sent, contact log, confirmed or rebooked slot | The customer; the Branch Manager (no-show rates) |

## Scorecard

| Criterion | Score (1-5) | Why |
|---|---|---|
| Frequency | 5 | Runs every working day |
| Volume | 4 | Many jobs scheduled each week across four branches |
| Time cost | 3 | A few minutes per reminder; adds up over a year |
| Rule clarity | 5 | "Remind 3 days before the job" is an exact rule |
| Data availability | 5 | Everything needed is in three database tables |
| Error cost | 3 | A missed reminder means a no-show and an idle technician slot |
| Stability | 4 | The reminder process rarely changes |
| Exception rate (high = few) | 4 | Most cases are standard |
| **Total** | **33 / 40** | **Strong candidate** |

## ROI estimate (assumptions stated)

| Assumption | Value |
|---|---|
| Reminders per week | 25 |
| Minutes per reminder, manual | 6 |
| People involved | 1 |
| Share of the work automated | 90% (replies, rebooking and escalations stay human) |
| Hourly cost | KES 800 |
| Working weeks per year | 52 |
| Build time | 12 hours |
| Maintenance per year | 4 hours |
| Tool cost per year | KES 0 (free tier or self-hosted, to be verified) |

**Calculation**

- Manual hours per year = (6 ÷ 60) × 25 × 52 = **130 hours**
- Hours saved = 130 × 90% = **117 hours**
- Annual value = 117 × 800 = **KES 93,600**
- Build cost = 12 × 800 = **KES 9,600**
- Maintenance = 4 × 800 = **KES 3,200**
- **Net first-year value = 93,600 − 9,600 − 3,200 = KES 80,800**
- **Payback = 9,600 ÷ (93,600 ÷ 12) = 1.2 months**

**Benefits not counted in the figures:** fewer no-shows, steadier technician utilisation, a consistent customer experience, and less dependence on one advisor remembering to send reminders.

## Exceptions to design for

| # | Exception | Planned handling |
|---|---|---|
| 1 | Customer has no email and no phone number | Skip sending, add to a "needs contact details" list for the advisor |
| 2 | Job cancelled or rescheduled after the reminder was queued | Re-check job status immediately before sending |
| 3 | Asset is inactive or decommissioned | Exclude from reminders |
| 4 | Customer replies | Mark as responded and stop follow-ups |
| 5 | Message fails or bounces | Retry once, then alert the advisor |
| 6 | Same reminder sent twice | Log each send and check the log first (idempotency) |
| 7 | Dates in mixed or invalid formats | Validate and standardise dates before comparing; flag unreadable ones |
| 8 | Two jobs for the same customer on one day | Combine into one message |
| 9 | Customer has opted out of messages | Respect the opt-out and use another channel or none |

## Target automated design

**Trigger:** schedule, daily at 08:00 Nairobi time (UTC+3).

1. Query jobs with status `scheduled` and a date 3 days ahead, joined to active assets and customers.
2. Validate contact details; route failures to the "needs contact details" list.
3. Build the message from a template with customer name, asset registration, job type, date and branch.
4. Send by email (WhatsApp or SMS later).
5. Log the send (job ID, time, channel, result).
6. After 3 days with no reply, notify the Branch Manager.
7. Send a failure alert to the owner if any step errors.

**Success metrics:** reminders sent on time (target above 98%), no-show rate before and after, duplicate sends (target 0), advisor hours spent on reminders.

**Starter query**

```sql
SELECT j.job_id, j.job_type, j.scheduled_date,
       a.registration_no, c.name, c.email, c.phone
FROM service_jobs j
JOIN assets a ON a.asset_id = j.asset_id
JOIN customers c ON c.customer_id = a.customer_id
WHERE j.status = 'scheduled'
  AND j.scheduled_date = date('now', '+3 day')
  AND a.status = 'active';
```

---

# Process 2: Low-Stock Alerts

## Description

Parts clerks check stock against reorder levels and email suppliers to reorder. At present this is a weekly manual check in each branch.

- **Trigger:** weekly, per branch (could become daily once automated)
- **Owner:** Parts Clerk, with approval by the Branch Manager for large orders
- **Data used:** `stock_levels`, `parts`, `suppliers`, `branches`

## Manual process today

1. Parts clerk exports or opens the stock list for the branch.
2. They compare each part's quantity on hand with its reorder level.
3. They list the parts at or below the reorder level.
4. They check which supplier supplies each part and its lead time.
5. They decide how much to order.
6. They write an email or order form for each supplier.
7. They send it and note the order in a spreadsheet.
8. They follow up with the supplier if there is no confirmation.
9. They update stock levels when the delivery arrives.

## SIPOC

| Suppliers | Inputs | Process | Outputs | Customers |
|---|---|---|---|---|
| Stock records (`stock_levels`), parts catalogue (`parts`), supplier details (`suppliers`) | Quantity on hand, reorder level, supplier contact and lead time | Compare stock with reorder level, group by supplier, build order request, send, log, follow up | Low-stock report, supplier order requests, order log | Branch Manager, technicians (who need parts available), suppliers |

## Scorecard

| Criterion | Score (1-5) | Why |
|---|---|---|
| Frequency | 4 | Weekly today, and could usefully run daily |
| Volume | 5 | 150 parts across 4 branches means 600 stock lines to check each time |
| Time cost | 4 | Each branch spends well over an hour a week |
| Rule clarity | 5 | The rule is exact: quantity on hand at or below the reorder level |
| Data availability | 5 | Everything is in structured database tables |
| Error cost | 4 | A missed alert causes stock-outs, delayed jobs and idle technicians |
| Stability | 4 | The reorder logic changes rarely |
| Exception rate (high = few) | 4 | Mostly standard, with some supplier and quantity quirks |
| **Total** | **35 / 40** | **Strongest candidate** |

## ROI estimate (assumptions stated)

| Assumption | Value |
|---|---|
| Time per branch per week, manual | 1.5 hours (checking, reorder emails and logging) |
| Branches | 4 |
| Share of the work automated | 80% (the clerk still reviews and approves orders) |
| Hourly cost | KES 800 |
| Working weeks per year | 52 |
| Build time | 20 hours |
| Maintenance per year | 6 hours |
| Tool cost per year | KES 0 (free tier or self-hosted, to be verified) |

**Calculation**

- Manual hours per year = 1.5 × 4 × 52 = **312 hours**
- Hours saved = 312 × 80% = **249.6 hours**
- Annual value = 249.6 × 800 = **KES 199,680**
- Build cost = 20 × 800 = **KES 16,000**
- Maintenance = 6 × 800 = **KES 4,800**
- **Net first-year value = 199,680 − 16,000 − 4,800 = KES 178,880**
- **Payback = 16,000 ÷ (199,680 ÷ 12) = 1.0 month**

**Benefits not counted in the figures:** fewer stock-outs and delayed jobs, less money tied up in over-ordering, faster supplier response, and an order history that can be analysed later.

## Exceptions to design for

| # | Exception | Planned handling |
|---|---|---|
| 1 | Part has no supplier or an invalid supplier email | Add to an "action needed" list and alert the clerk |
| 2 | A reorder was already placed and the delivery is pending | Check the order log and do not reorder; avoid duplicate orders |
| 3 | Stock quantity is negative or clearly wrong | Flag for a physical stock count rather than ordering |
| 4 | Stock data is stale (the `updated_at` timestamp is old) | Warn that the data may be outdated before alerting |
| 5 | Supplier lead time is long and the stock-out is imminent | Mark as urgent and suggest transferring stock from another branch |
| 6 | Part is discontinued or substituted | Keep a status or substitute field and route to the clerk |
| 7 | Several branches need the same part from one supplier | Combine into one consolidated order |
| 8 | Order quantity looks unusually large | Require Branch Manager approval above a set threshold |
| 9 | Supplier email fails to send | Retry, then alert the clerk |

## Target automated design

**Trigger:** schedule, daily at 07:30 Nairobi time.

1. Query stock lines at or below their reorder level, joined to supplier and lead time.
2. Check the order log to exclude parts already on order.
3. Group the remaining items by supplier and by branch.
4. Suggest an order quantity using a stated rule (for example, order up to twice the reorder level; **confirm the rule with the branch before relying on it**).
5. Send the Parts Clerk a digest with an approve or edit step.
6. After approval, email each supplier its consolidated order.
7. Log the order (supplier, parts, quantities, time) and set a follow-up reminder based on lead time.
8. Alert the owner if any step fails.

**Success metrics:** number of stock-outs per month, time spent on stock checks, duplicate orders (target 0), orders sent within one day of the alert.

**Starter query**

```sql
SELECT b.name AS branch, p.sku, p.name AS part,
       s.qty_on_hand, p.reorder_level,
       su.name AS supplier, su.lead_time_days
FROM stock_levels s
JOIN parts p ON p.part_id = s.part_id
JOIN branches b ON b.branch_id = s.branch_id
JOIN suppliers su ON su.supplier_id = p.supplier_id
WHERE s.qty_on_hand <= p.reorder_level
ORDER BY b.name, s.qty_on_hand;
```

---

# Process 3: Support Ticket Triage

## Description

Customer requests arrive by email, phone, web form and WhatsApp. Someone reads each one, decides what it is and how urgent it is, and assigns it to the right person. Some tickets are emergencies, such as a vehicle broken down on the road, and need an immediate response.

- **Trigger:** every incoming ticket
- **Owner:** Service Advisor or Admin, with escalation to the Branch Manager for urgent cases
- **Data used:** `support_tickets`, `customers`, `assets`, `service_jobs`, `invoices`

## Manual process today

1. A ticket arrives through one of four channels.
2. A staff member reads it.
3. They identify the customer and find their record.
4. They classify it (booking, invoice query, quote, complaint, parts query, reschedule, payment, emergency).
5. They judge the urgency.
6. They assign it to the right person or team.
7. They send an acknowledgement or a first reply.
8. They log it and track it until it is closed.
9. Urgent cases are phoned through to a manager.

## SIPOC

| Suppliers | Inputs | Process | Outputs | Customers |
|---|---|---|---|---|
| Customers, email inbox, web form, WhatsApp, phone notes | Ticket subject and message text, customer identity, channel, time received | Read, identify customer, classify, set urgency, assign, acknowledge, track | Categorised and prioritised ticket, assignment, acknowledgement, drafted reply | The customer; the assigned staff member; Branch Manager (urgent cases) |

## Scorecard

| Criterion | Score (1-5) | Why |
|---|---|---|
| Frequency | 5 | Tickets arrive every day |
| Volume | 3 | Moderate volume (assumed 40 a week) |
| Time cost | 3 | A few minutes per ticket |
| Rule clarity | 2 | Needs understanding of free text, so fixed rules alone do not work |
| Data availability | 3 | The text is digital, but it is unstructured and spread across four channels; phone calls need transcription |
| Error cost | 4 | A missed urgent ticket (brakes failing, machine down) is costly and risky |
| Stability | 3 | Request types and wording change over time |
| Exception rate (high = few) | 2 | Many unusual, vague or mixed-topic messages |
| **Total** | **25 / 40** | **Partial candidate** |

**Reading the score:** 25 is below the usual 28 threshold for full automation, mainly because rule clarity and exception rate are low. This is exactly the situation where AI helps, since understanding free text is something AI does well. The recommended design is **AI-assisted triage with a human approving anything sensitive**, not a fully autonomous process.

## ROI estimate (assumptions stated)

| Assumption | Value |
|---|---|
| Tickets per week | 40 (assumed; the sample data has 400 tickets over a year, which is a small sample) |
| Minutes per ticket, manual | 5 (read, classify, assign, acknowledge) |
| People involved | 1 |
| Share of the work automated | 70% (AI classifies, flags urgency and drafts a reply; humans review and send) |
| Hourly cost | KES 800 |
| Working weeks per year | 52 |
| Build time | 30 hours |
| Maintenance per year | 12 hours (reviewing misclassifications and updating prompts) |
| AI and tool cost per year | KES 6,000 (assumed; check current pricing before relying on it) |

**Calculation**

- Manual hours per year = (5 ÷ 60) × 40 × 52 = **173.3 hours**
- Hours saved = 173.3 × 70% = **121.3 hours**
- Annual value = 121.3 × 800 = **KES 97,067**
- Build cost = 30 × 800 = **KES 24,000**
- Maintenance = 12 × 800 = **KES 9,600**
- Tool cost = **KES 6,000**
- **Net first-year value = 97,067 − 24,000 − 9,600 − 6,000 = KES 57,467**
- **Payback = 24,000 ÷ (97,067 ÷ 12) = 3.0 months**

**Benefits not counted in the figures:** faster response to urgent tickets (the biggest benefit), consistent categorisation, less time lost to wrong assignments, and an analysable record of what customers ask about.

## Exceptions to design for

| # | Exception | Planned handling |
|---|---|---|
| 1 | Urgent ticket classified as normal | Use urgency keyword rules *in addition to* the AI; urgent cases always alert a human |
| 2 | Message covers several topics at once | Split into separate items or flag for manual review |
| 3 | Customer cannot be identified (unknown email or phone) | Create a "needs identification" item for a human |
| 4 | Message is vague or missing details | Draft a clarifying question for human approval |
| 5 | Message in Swahili, Sheng or mixed language | Confirm language handling during testing; route low-confidence cases to a human |
| 6 | AI confidence is low or the category is "other" | Send to a human queue instead of guessing |
| 7 | Duplicate tickets about the same issue | Detect by customer and subject and link them |
| 8 | Ticket contains sensitive or personal data | Minimise what is sent to the AI and avoid logging sensitive details |
| 9 | Phone tickets arrive as short staff notes | Standardise a note template and accept lower detail |
| 10 | AI service is unavailable | Fall back to routing all tickets to the human queue and alert the owner |

## Target automated design

**Trigger:** new ticket received (a webhook from the form or email, or a scheduled poll).

1. Capture the ticket and normalise it into a standard format (channel, text, time in UTC, customer identifier).
2. Match the customer against `customers` by email or phone.
3. Run a **rule-based urgency check** first (for example, "brakes", "broken down", "no power", "URGENT"). If it matches, alert the Branch Manager immediately.
4. Send the text to an AI model to return **structured JSON**: category, urgency level, a short summary and a confidence score.
5. If confidence is below the threshold, route to the human queue.
6. Pull context (the customer's latest job and any unpaid invoice) to help the responder.
7. Draft a reply for human approval.
8. Assign to the right team and log everything (input, AI output, human decision).
9. Alert the owner if any step fails.

**Success metrics:** correct-category rate on a test set (measure against hand-labelled tickets), time to first response for urgent tickets, urgent tickets missed (target 0), share of AI drafts accepted with little or no edit.

**Starter query**

```sql
SELECT ticket_id, channel, subject, message, created_at, status
FROM support_tickets
WHERE status = 'open'
ORDER BY created_at;
```

---

# Cross-process notes

**Suggested build order:** Process 1 first, because it is the simplest and teaches triggers, queries and messaging. Process 2 next, because it has the largest return and adds grouping and approvals. Process 3 last, in Phase 5, because it needs AI skills and careful safeguards.

**Shared building blocks:** a scheduled trigger, a database query, a message template, a send-and-log step, and a failure alert appear in all three. Build them once as reusable pieces.

**Shared design rules:** log every action, make every step safe to run twice, test on synthetic data and a test email address, and never send real messages from a learning project.

**Review dates:** after each build, replace every assumed figure above (minutes, volumes, rates, tool costs) with measured values and update this file.