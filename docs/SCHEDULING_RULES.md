# NeuroShift Scheduling Rules and Project Memory

This document is the canonical collective memory for scheduling behavior agreed during the NeuroShift project chats. Future changes should improve the existing working scheduler incrementally, not replace it. When a later explicit user instruction conflicts with this document, the later instruction wins and this document should be updated.

For source-code navigation and the local review scope, see [CODE_MAP.md](CODE_MAP.md).

For the personal-calendar project, cloud resources and live test status,
see [CALENDAR_PILOT.md](CALENDAR_PILOT.md). The app now exposes workbook selection,
change preview, explicit publishing and existing pilot links through **יומנים אישיים**;
see [CALENDAR_PUBLISHING.md](CALENDAR_PUBLISHING.md). This workflow never generates
or optimizes a roster. On 2026-11-02 the user authorized removing calendar test
labels for sharing with workers, preserving all subscription URLs. Future
publications must remain without בדיקה/TEST labels. The unused **שיפור סידור קיים**
option and its handlers were removed entirely from the app at the user's request.
Personal calendar names use exactly `Neuroshift - <worker>` (lowercase s),
independent of the published month. Preserve existing subscription URLs when
updating this metadata; Google's client-selected display name still requires
client verification and may need a manual rename.
The dedicated private calendars Google Sheet has a **קישורי יומנים** tab with
worker names, calendar names and permanent subscription URLs. Preserve it on
future publications and update it only from successfully published links. The
app's **עדכון גיליון הקישורים** refreshes it without generating a roster or
redeploying calendar feeds; do not put this directory in the scheduler input Sheet.
The spreadsheet is named **05 Neuroshift - יומנים אישיים**, stored in the shared
project Drive folder **סידורי עבודה/Google sheets**, with a matching local `.gsheet`
entry. It retains the original file ID, NeuroShift ownership and subscription links.
It has permanent tabs
**נתוני שיבוצים** and **קישורי יומנים**, reused across months. Publishing replaces
only the selected month's events and preserves other months and personal links.
Resource access checks accept NeuroShift ownership plus the user's existing
`shlomi9994@gmail.com` editor access; other users/public/domain sharing remain blocked.

Personal calendar night events end at 23:59 on their start date in Asia/Jerusalem,
including previously published events. Keep event titles and subscription URLs.
Both resident night types start at 16:00 Sunday-Thursday, 13:00 Fridays/holiday
eves, and 09:00 Saturdays/full holidays (חופש). Senior כונן מיון and כ.שבץ start
at 15:00 on ordinary Sunday-Thursday and weekday eves, 13:00 on Fridays, and
09:00 on Saturdays/full holidays. Full holidays override Friday hours.
Informational holidays do not change hours. This cutoff is for calendar exports.
The calendar pilot also imports populated כ.שבץ cells from the final duty sheet;
this does not add a new generated duty or alter any scheduler assignment.
Normal GUI publishing also includes Friday morning אטנדינג, מחלקה, מיון and
ייעוצים assignments from the finalized monthly roster tab, 08:00–13:30. If a
worker has a night duty or on-call shift that Friday, publish their night events
only. This applies to actual Fridays and keeps all existing subscription links.
The monthly roster's `חלופי` row also feeds personal calendars. Publish these
events on the assigned date, 08:00–16:00 Israel time, alongside any other events.

## General Precedence

Use this order when rules compete:

1. Hard eligibility and safety constraints.
2. Fixed assignments (`שיבוצים קבועים`).
3. The protected resident-duty optimization order below, including two-month historical duty compensation inside the total-fairness stage.
4. Other balancing and pairing preferences.
5. Preferred/requested dates as seeding guidance.
6. Remaining history and recency measures as exact tie-breakers only.

Hard constraints include capability, submitted days off, vacations, complete or night-duty unavailability, post-duty rest, resident adjacent-night restrictions, incompatible same-day work, and other genuine safety constraints.

## Fixed Assignments

- A fixed assignment must not be removed or replaced for balancing, preferred requests, history, pairing, or another soft objective.
- A fixed assignment may change only when keeping it would violate a genuine hard eligibility or safety constraint.
- A later fixed resident night blocks assignment of a non-fixed resident night to the same worker on the preceding date. If such a conflict is discovered during cleanup, remove/refill the non-fixed earlier night and preserve the fixed later night. Two conflicting fixed nights remain a genuine hard conflict unless an explicit dated exception applies.
- When a hard constraint defeats a fixed assignment, log the conflict and legally refill the resulting vacancy when possible.
- A fixed `כונן מיון` assignment remains the anchor for that date. Associated pairing rules may adapt around it, but optimization must not replace the fixed on-call senior.

Fixed assignments are therefore highly protected, but they are not equal to hard safety constraints: hard constraints win.

## Resident Night Duties

Resident night duties are `ת.מיון` and `ת.מיון 2`.

- Combined monthly resident-night ranges are controlled by `כללים אישיים` as described below. The upper bound applies to fixed, seeded, automatically filled, and repaired assignments; an over-limit fixed assignment is skipped and its required slot remains available for legal refill. The current confirmed target for `חדיג'ה` is exactly 6 (minimum 6, maximum 6), following the user's 2026-10-30 correction.

### One-Time Yom Kippur 2026 Exception

- For the consecutive nights `20/09/2026` and `21/09/2026` only, the same resident may perform both resident night duties when that resident is explicitly entered in `שיבוצים קבועים` on both dates.
- The exception is derived from the fixed assignments after availability filtering. It does not authorize the algorithm to create a consecutive pair for another resident.
- It relaxes only the adjacent-resident-night and next-day-rest conflict for the second resident night itself. Capability, vacation, unavailability, next-day clinic, same-day compatibility, and all other hard rules remain active.
- Morning/day work on `21/09/2026` is still removed after the `20/09/2026` night, and ordinary post-duty rest still applies on `22/09/2026` after the `21/09/2026` night.
- Both duties count normally in totals, weekend/Saturday balance, history, and duty-type balance, and remain protected as fixed assignments.
- No other date pair, including another pair in September or any later month, inherits this exception automatically.

### Holiday and Holiday-Eve Classification

- A full holiday/rest day is a `חגים` row whose `סוג` contains `חופש`, except when the holiday name itself begins with `ערב `.
- A row whose `סוג` is `חופש ללא ערב חג` is still a full holiday/rest day itself, but it does not make the preceding date Friday-equivalent. The preceding date keeps its real weekday staffing and display behavior.
- A holiday name beginning with `ערב ` is always treated as `ערב חג` (Friday-equivalent), including the normal live-sheet form `סוג=מידע`. This protects the roster from accidentally treating an eve as a full holiday when its `סוג` was entered as `חופש`.
- The day before another genuine full holiday may still be inferred as Friday-equivalent when an explicit eve row is absent. A misclassified row whose name begins with `ערב ` and a `חופש ללא ערב חג` row are excluded from that inference source.

### Protected Optimization Order

Preserve this exact lexicographic order:

1. Fill missing resident duties, without violating hard rules.
2. Total-duty fairness.
3. Balance weekends and Fridays.
4. Balance Saturdays.
5. Minimize the total number of sandwiches.
6. Distribute unavoidable sandwiches fairly.
7. Balance `ת.מיון` versus `ת.מיון 2` as much as possible.

A lower item may improve only while every higher item remains equal. Do not reorder these priorities without explicit approval.

### Total-Duty Fairness

- Among active, legally participating residents, the final total-duty spread should be no greater than 1 whenever legally feasible.
- Evaluate total-duty fairness lexicographically as: current-month spread, current-month squared load, spread across the current month plus the two preceding calendar months, then combined squared load. History can choose between equally fair current-month outcomes before weekend, Saturday, sandwich, duty-type and request tie-breaks.
- In an otherwise equal current-month split such as 6/7 duties, prefer giving 6 to a resident who carried more duties across the previous two months and 7 to a resident who carried fewer, when a legal movable assignment makes that possible. Use finalized roster history. Read detailed resident duty rows first, with a per-month summary fallback. A month with neither source contributes no counts.
- Historical workload may decide *which* resident receives the high or low side of an equally fair current-month distribution. It must never justify increasing the current-month spread or squared load, leaving a duty empty, moving a protected fixed assignment, or violating a hard rule.
- Later balancing stages must preserve both the current-month and historical components of the completed total-fairness result.
- If a spread greater than 1 is genuinely unavoidable, keep all hard rules and emit a useful diagnostic instead of silently accepting the result or violating safety.
- A worker who cannot participate in the month must not distort the fairness pool.
- Fairness and history comparisons use the flexible resident pool: residents with at least one movable resident duty or legal capacity to receive one. A resident whose duties are all protected and who cannot legally receive a movable duty remains assigned but does not distort the flexible comparison target.

### Sandwich Definition

A sandwich is an alternating-night pair for the same resident on dates `D` and `D+2`, with no resident night duty on `D+1`. First minimize the total number of such pairs; only then balance unavoidable pairs between residents. When the resident explicitly requested both endpoint dates and is ultimately assigned both, that pair is an acceptable requested sandwich: allow it during preferred-date seeding/recovery and exclude it from sandwich-total, sandwich-distribution, repair, and rolling-sandwich penalties. A sandwich-only repair must not remove either requested endpoint, including by using that assignment as the other side of a swap intended to improve another resident's sandwich count. It is not protected from hard rules or higher objectives 1–4 (missing duties, total fairness, weekend/Friday balance, and Saturday balance). Requesting only one endpoint does not create this exception. Repairs must compare the net actionable-sandwich result: a replacement that creates one actionable sandwich may still be useful when it removes more actionable sandwiches overall, provided every higher protected priority remains safe. Existing replacement and two-person swap searches should consider multiple legal alternatives instead of stopping after the first protected-objective failure.

### Preferred Dates and History

- Preferred/requested resident-duty dates guide initial seeding.
- Preference preservation is enforced after every protected balancing stage,
  not only in a final cleanup pass. If the completed stage and every higher
  protected priority can remain exactly unchanged, restore a lost requested
  duty by moving a non-requested alternative instead. A later stage may still
  sacrifice the request only when its own protected improvement cannot
  otherwise be achieved legally.
- The same stage-local safeguard applies across missing-duty coverage,
  total-duty fairness, weekend/Friday balance, Saturday balance, sandwich
  total, sandwich distribution, and duty-type balance. At each point, lower
  stages that have not yet been optimized remain free to change.
- Direct-swap and three-assignment request-recovery search budgets apply independently to each request. An earlier difficult request must not exhaust the search allowance and prevent later requests from being reconsidered.
- A starred preferred date is stored and projected as `DD/MM/YYYY יום X' (חשוב)`. It is parsed as stronger seeding guidance than a regular preferred date, but it is not a hard constraint or a protected optimization objective.
- When post-duty cleanup finds two illegal consecutive resident nights for the same worker, fixed assignments, mandatory personal assignments, explicit exceptions, clinics, and other hard constraints remain stronger. If both nights are movable, keep the night with the stronger preferred-date request and remove/refill the other night. Thus an important requested date beats a regular request, and any requested date beats a non-requested adjacent night. Apply this rule uniformly to every resident.
- Within the same request strength, prefer retaining Friday/Saturday requests over weekday requests whenever a protected balancing stage has multiple equally valid repairs. This is a request-level tie-breaker only: it must never prevent improvement of a higher protected priority.
- When two residents in the same request-strength/date class compete for the same non-fixed requested-duty capacity, first compare the projected result under the complete protected resident core. If that core is equal, prefer the resident with the lower percentage of their *other* preferred requests already fulfilled. A resident with no other requests is treated as 0% for this comparison.
- Recompute that percentage from the live trial roster after every seed, swap, and balancing repair. Do not freeze it from the initial request list or use a worker-level cached explanation. Equal request-class removals should preferentially come from the resident whose other-request approval percentage is higher.
- Across rosters with the same number and classes of fulfilled requests, prefer distributing approvals instead of repeatedly fulfilling requests for the same resident. This remains guidance outside the protected core: any genuine improvement in priorities 1–7 may still displace a request.
- A preferred date cannot override a hard rule or any protected optimization objective.
- Two-month **total-duty** compensation is part of the protected total-fairness stage as described above; it is not deferred until after preferred requests.
- Other resident history and recency measures are consulted only when the entire protected core and the preferred-request coverage/distribution result are equal. These residual measures include rolling weekends, rolling sandwiches, recent-duty spacing, and duty-type compensation. Rolling resident weekend and sandwich measures and the historical part of senior on-call weekend balance use the same two preceding calendar months.
- Residual history must never worsen the protected core or preferred-request coverage/distribution. Deterministic jitter/name ordering is used only after both are equal.
- When several movable assignments provide the same historical total compensation, examine non-requested assignments before requested assignments. A requested assignment may be displaced only when no legal equally balanced alternative is found.
- If the history/recency tie-break displaces a seeded preferred date, record that exact stage and the alternate date received by the resident instead of emitting an untracked-removal diagnostic.

For a standing resident sandwich preference, add a separate row in
`כללים אישיים` with the worker's exact `שם`, `שיבוץ=סנדוויצ'ים`,
`איוש=משמרת`, and `תנאי=אם אפשר`. Leave both monthly quotas and `יום` blank.
Remove the row to turn it off. At the end of balancing, the scheduler checks
legal swaps of the same resident shift type on different dates. A swap must
give the opted-in workers more pairs within the current month while preserving
the full balancing result, preferred dates, fixed and mandatory assignments,
and next-day rest. The setting does not increase the protected sandwich total
or introduce duties, and paired requests for specific dates remain separate.

### Active and New Workers

- A worker with `0` capability for every shift in the `עובדים` sheet is unavailable for the entire month.
- Exclude such a worker from assignment and from fairness pools.
- The live `עובדים` sheet remains the source of truth when a worker's capability changes. As of `2026-09-18`, `שיר` is enabled for `ת.מיון 2` only and has submitted October availability; the earlier all-zero exclusion no longer applies.

### Availability-Form Identity Mapping

- Availability blocks and preferred dates from `תגובות לטופס 1` must resolve to the exact canonical worker name used in `עובדים` before scheduling begins. The same canonical identity must be used for both blocked dates and preferred dates.
- The correct email mapping for `שיר` is `hodayashir.hs@gmail.com` -> `שיר`. The obsolete address without `.hs` must not be used as her canonical mapping.
- An unrecognized email that falls back to a display name such as `ד"ר הודיה שיר` can create an orphan availability record while the scheduler assigns the canonical worker `שיר`. Treat any submitted identity that does not resolve to exactly one `עובדים` name as an input-validation problem; do not silently schedule around its blocks.

### Worker Roles and Names Updated 2026-10-30

- `גלינסקיה` is a senior independently of night-duty capability. Her explicit Python role override and blue Excel summary section must not enable `ת.מיון`, `ת.מיון 2`, or `כונן מיון`; all three were verified as `0` in `עובדים`. Her availability-app team role is already `בכיר`.
- `דלל` is a resident, shown immediately below `שיר` in the green summary section and included in workbook worker lists. Map `alondalal@gmail.com` to canonical `דלל`, including availability blocks, preferred dates, and submitted-worker identity. The form's full display name `ד"ר אלון דלל` must not become a separate scheduling identity.
- `דלל` had every capability set to `0` when verified on 2026-10-30. Listing him in Excel does not enable assignment. The live worker sheet remains the source for subsequent capability changes.
- Summary worker rows and available-worker formulas must use the actual senior/resident group boundaries. Seniors without on-call eligibility remain excluded from available on-call candidates even though their summary row is blue.
- For future exports, recolor the complete `תורנויות` summary rows `I:Q` for `גלינסקיה` and `דלל` by copying the existing senior/resident fill pattern, including the metric and total cells. Coloring only the worker-name cell leaves stale template fills. Preserve the matching role's intentionally unfilled cells and shared metric colors; do not change formulas or existing roster files.

### Current Monthly Limit Configuration

- In the template Google workbook's `כללים אישיים` sheet, set `שיבוץ` to **`תורנויות לילה`** for one shared cap across **`ת.מיון` + `ת.מיון 2`**. It does not count senior `כונן מיון` or daytime shifts.
- Set `שם` to the exact `עובדים` name, `איוש` to `משמרת`, both monthly bounds to nonnegative integers, `תנאי` to `חובה`, and leave `יום` blank. Minimum must not exceed maximum. **Equal bounds mean an exact monthly target**, as explicitly clarified by the user; do not tell the user to replace a positive minimum with zero.
- Minimum `0` (or blank) means no minimum requirement: `0–5` permits 0–5 resident nights, `3–5` requests a range, and `5–5` requests exactly 5. Numeric formatting such as `0.00` or `5.0` is accepted. Bounds never enable capability or override availability, rest, clinics, adjacent-night rules, fixed assignments, or staffing capacity.
- On 2026-10-30 the live sheet was read and parsed successfully with the following ranges. These values were preserved, not rewritten:

| שם | שיבוץ | איוש | מכסה מקסימלית בחודש | מכסה מינימלית בחודש | תנאי | יום |
| --- | --- | --- | --- | --- | --- | --- |
| חדיג'ה | תורנויות לילה | משמרת | 6 | 6 | חובה | |
| שיר | תורנויות לילה | משמרת | 5 | 5 | חובה | |
| דלל | תורנויות לילה | משמרת | 5 | 5 | חובה | |

- Maximum `0` forbids both resident night-duty types. Limits apply to the calendar month being generated, reset each month, and do not include historical or senior duties. Each generation loads one consistent set of sheet bounds.
- Missing/invalid maxima, negative/fractional numbers, minimum greater than maximum, unknown worker names, nonblank weekday scope, companion staffing, and conflicting duplicate combined-bound rows fail input validation before scheduling. Blank maximum does not mean unlimited; remove the row to remove an explicit override.
- An explicit combined-cap row overrides the legacy default for that worker. The existing `חדיג'ה: 5` code default remains a compatibility fallback if her combined-cap row is absent. Other workers without a combined-cap row have no additional shared cap.
- The same run-specific cap mapping governs fixed assignments, preferred seeding, automatic fill/refill, mandatory placement, and replacement/swap/chain eligibility gates. A final invariant prevents an over-limit roster from being returned/exported if a later code path ever bypasses a gate.
- Positive combined minimums use the existing mandatory personal-rule placement on both resident night rows before protected balancing, with final bounded reconsideration after cleanup. A legal night placement triggers post-duty cleanup and legal daytime refill. Transfers may use only non-protected duties above the donor's own minimum; hard resident-night legality is checked for the recipient. Fulfilled minimums and progress towards minimums constrain subsequent balancing, while exact dates remain movable for count-preserving swaps. The protected priority order is unchanged within those configured load constraints. Exact-load residents without adjustable total capacity stay outside the flexible comparison target.
- Genuine hard cleanup can still defeat a minimum. If bounded legal placement cannot reach it, do not force an ineligible worker or invent an extra slot. Store the shortfall in roster metadata, log it in the GUI/runtime log, and add an explicit monthly exception row inside `הסבר תורנויות` → `תורנויות חסרות`. Keep the existing three audit sections. State the concrete capability/availability block when known, otherwise state that bounded search found no legal alternative; do not claim an exhaustive infeasibility proof.
- Generated duty availability and missing/unfulfilled-request explanations use the same cap mapping. These explanations reflect the generated roster, not changes subsequently made by hand in Excel.
- Ordinary per-shift personal rules retain their existing behavior; separate `ת.מיון` and `ת.מיון 2` rows are separate limits and do not define a shared total. This addition does not make every older per-shift maximum universal.
- The separate existing-workbook optimizer is outside this change and does not load these combined sheet bounds. No roster generation or optimization was run for this implementation. All 132 unit tests passed, including isolated tests of actual placement and repair functions on tiny fixtures, minimum protection, fixed/safety conflicts, exact/range parsing, and shortfall export.

### October 2026 Availability Handoff

- The October workbook generated before the email correction assigned `שיר` seven `ת.מיון 2` duties on blocked dates because her response was stored under the orphan name `ד"ר הודיה שיר`. Her October form blocks 28 nights and leaves `14/10`, `22/10`, and `28/10` available/preferred. After correcting the mapping, focused verification parses all of these under `שיר`; the existing October workbook has not been regenerated.
- The current October response for `עסלי` does not encode a full-month night block. It blocks 28 nights and leaves `08/10`, `22/10`, and `30/10` open; the inspected roster assigned exactly those three dates. If her intention is zero October duties, the form/source data must first be corrected.

## Post-Night and Next-Morning Rules

- A resident must not remain assigned to ordinary morning work after a resident night duty.
- An actual next-day clinic blocks assignment of the preceding night duty. The clinic is scheduled first and wins this hard conflict.
- Non-clinic morning work such as `מיון`, `מחלקה`, `מחקר`, or ordinary rotation must not pre-emptively block the preceding night duty.
- When a night duty is assigned, incompatible non-clinic work on the following morning is removed, including a fixed morning assignment when necessary to enforce the hard post-duty rest rule.
- The resulting morning vacancy should be legally refilled when possible.

## Personal Rules Sheet

- `כללים אישיים` is loaded from `01 משמרות`. Its canonical worker-name column is `שם`; the legacy header `What` remains accepted temporarily so existing rows are not silently discarded. Any other missing worker-name header must stop parsing with a clear error.
- Every row is an independent rule. When otherwise identical rows specify different weekdays, each row's minimum and maximum are counted separately for its own weekday. For example, a `מחקר` rule of 3–4 on Monday and another of 3–4 on Wednesday require 3–4 Monday assignments plus 3–4 Wednesday assignments; one weekday cannot satisfy the other.
- Values in `שיבוץ` use the scheduler's canonical shift names. For senior emergency-department on-call rules, write `כונן מיון`; the display abbreviation `כ.מיון` is not a recognized scheduling key.

## Full-Month Rotation as a Reserve Pool

- A worker placed in a full-month fixed `רוטציה` remains protected whenever an ordinary legally eligible worker can cover the required daytime shift.
- `רוטציה` may act as a reserve pool only after the ordinary eligible candidate pool for that shift is exhausted. Improving the balance of removed rotation days must never make a rotation worker outrank an ordinary candidate.
- When more than one rotation worker is the only remaining legal reserve, balance the unavoidable rotation withdrawals between those workers.
- For the resident two-shifts-per-day limit, do not count a full-month `רוטציה` placeholder when a real daytime assignment on that date already supersedes it. The real daytime assignment plus one compatible resident night is two assignments, not three.
- When a daytime shift must use that reserve pool, first prefer a rotation worker who is not also assigned to `ת.מיון` or `ת.מיון 2` that day. Only use a same-day resident-night worker when every legal rotation reserve has such a night assignment. Within each group, preserve the monthly balance of rotation withdrawals.
- Re-check earlier reserve withdrawals after night-duty optimization and post-duty cleanup. If an ordinary worker has become legally available, replace the reserve worker in the daytime shift and restore the fixed `רוטציה` assignment.
- Genuine hard constraints such as post-duty rest, vacation, or universal unavailability may still remove a rotation assignment.

## Clinic Sources of Truth

A clinic assignment may originate only from:

- `שיבוצים קבועים`, or
- `יומן מרפאות` / the actual clinic calendar.

Legacy weekly clinic metadata such as `מרפאות קבועות` may support lookup or display behavior, but it must not independently create or force a worker's clinic assignment. In particular, it must not hard-assign a resident to a clinic that is absent from both approved sources.

## Friday Rules for Residents

- Prefer the Friday `ת.מיון` resident for Friday `מיון`.
- Prefer the Friday `ת.מיון 2` resident for Friday `מחלקה`.
- These are pairing preferences, not hard rules. Hard eligibility and the protected resident optimization core outrank them.
- Required staffing and row capacity must remain valid.

## Friday and Weekend Rules for Seniors

### Friday-Morning Balance

- Balance Friday-morning work among active seniors, ideally approximately one Friday per senior when legally feasible.
- Count a Friday once per senior even when that senior performs more than one Friday-morning role on that date.
- `כונן מיון` by itself is a night on-call duty and does not consume the senior's Friday-morning target.
- Friday-morning balance is stronger than the preference that Friday `כונן מיון` and `אטנדינג` be the same person.
- Therefore, use the same senior for Friday `כונן מיון` and `אטנדינג` only when doing so does not worsen the protected Friday-morning distribution.
- When a Friday `כונן מיון` comes from `שיבוצים קבועים`, keep that fixed senior as on-call and try to use the same person for `אטנדינג` only if Friday balance, hard eligibility, and row capacity allow it.
- `גלינסקיה` targets one Friday morning if she did no Friday morning in the immediately preceding month's detailed finalized history, and zero if she did. Multiple eligible roles on one date count once. `כונן מיון` alone and Fridays from older months do not trigger a skip. With no detailed previous Friday morning in history she is due. Apply the cadence to automatic assignments, honor legal fixed assignments, and log a target mismatch if a fixed assignment or limited legal placement prevents it. The Friday morning cadence is separate from שמעון's special rules and from the two-month balancing totals.

### Friday/Saturday On-Call Pair

- Friday and Saturday `כונן מיון` should be the same senior whenever legally possible.
- A fixed assignment on either day should anchor the pair rather than be replaced for balance.
- This paired senior weekend duty is a deliberate exception to an ordinary adjacent-night preference for senior on-call work. It does not relax resident adjacent-night safety rules.
- Monthly `כונן מיון` balance is protected before weekend balancing and pairing: `שמעון` should reach his target of 2 when legally possible, and the remaining active senior pool should have a monthly spread of at most 1.
- A weekend-only swap or Friday/Saturday pairing must not worsen that protected monthly result or reduce fulfilled preferred `כונן מיון` dates. If no such pairing is legal, leave the weekend unpaired and report the unresolved preference instead of degrading the monthly result.
- After weekend pairing, run one final bounded monthly-balance repair and emit a diagnostic if `שמעון` remains off target or the regular senior spread remains above 1.

### Shimon's Current Special Behavior

- `שמעון` performs `ייעוצים מובילים` only on Fridays.
- His current `כונן מיון` target is 2 per month.
- His Friday assignment uses previous-month history: generally avoid assigning him a Friday in consecutive months, and use at most one Friday-morning date in a month when he is due.
- These special rules remain in force until explicitly changed by the user.

## Assignment and Request Audit in `הסבר תורנויות`

Keep three compact, separate audit sections:

1. `הסבר שיבוצים בפועל`: one row for every final `ת.מיון`, `ת.מיון 2`, and `כונן מיון` assignment.
2. `תורנויות חסרות`: every unfilled duty and its legal alternatives or blocking reasons.
3. `בקשות מועדפות שלא שובצו`: every unfulfilled personal/preferred date request and a short causal explanation.

The third section includes both resident-night requests and senior `כונן מיון` requests; senior requests must not disappear merely because they use a different duty row.

For completed assignments:

- Key every explanation to the exact `(date, shift, worker)` assignment. Never reuse a worker-level explanation across different dates.
- Explain why that specific assignment was retained: fixed assignment, mandatory personal rule, fulfilled preferred request, or the relevant balancing decision.
- Include concise date-specific context, such as the assignment's ordinal position within that worker's monthly duties, instead of repeating a generic monthly paragraph for the worker.

For personal/preferred requests that were not fulfilled:

- Keep them in the sheet even though completed assignments are now also explained.
- Give the actual causal reason, not merely the final roster condition observed after later assignments.
- Use concise reason categories: hard-rule conflict, unavailable, or sacrificed to a specifically named higher protected balancing priority.
- When balance caused the loss, name the priority, for example total-duty fairness, weekend/Friday balance, or Saturday balance. Do not write only `ויתור לטובת עדיפות איזון מוגנת גבוהה יותר`.
- Add a very short scope to a protected-balance explanation: state whether the change improved that worker's own burden or the balance of the group/other residents.
- If a non-protected soft preference caused the loss while the protected core stayed equal, name that soft preference and, when applicable, the alternate preferred date that was retained.
- When one resident-night slot on a date is fixed and the other was taken by an earlier preferred request, do not report that the requested date was fully occupied by fixed assignments. State that one slot was fixed and name the competing preferred requester who received the remaining slot. Use the fixed-slot explanation only when every compatible resident-night slot was actually fixed.
- If a preferred request was seeded first and later displaced, explain the displacement. Do not imply that a later adjacent duty existed before the preferred request was considered.
- Reconsider a seed-time request loser if the originally named competing request is later moved away. First try a bounded direct swap and then a bounded three-assignment displacement chain, preserving the completed protected priorities. This check runs after every resident balancing stage and once more after the final protected-core pass.
- Before exporting a competition explanation, validate the named competitor against the final roster. Never name a worker who no longer occupies the requested date. If bounded reconsideration cannot restore the request, name the protected stage that prevents restoration and state briefly that no legal equal-balance alternative was found.
- Keep an event chain for each preferred request (seeded, rejected, displaced, reconsidered, restored, or unresolved) so the final explanation is derived from that date's actual path rather than from a worker-level or seed-only reason.

Do not duplicate monthly summary metrics already displayed in `תורנויות`.

## Workbook Invariants

- The existing summary panel in `תורנויות` works correctly. Do not modify or redesign it unless explicitly requested.
- `מתמחים פנויים` must remain a live workbook formula that updates from the current assignments, analogous to `בכירים פנויים`.
- `הסבר תורנויות` is a detailed assignment-and-exception audit sheet, not a second statistical summary sheet.
- The default print area of `תורנויות` includes only columns `A:F`; availability helpers and balancing summaries remain on screen but outside the printed roster.
- Keep irrelevant duplicate columns out of `הסבר תורנויות`, including duplicate sandwich, duty-total, weekend, or duty-type summaries already available in `תורנויות`.
- In monthly workbook sheets, color a same-day `רוטציה` plus `ת.מיון`/`ת.מיון 2` overlap yellow as a manual-review warning. Continue coloring night duty plus `חופש`/`חלופי` yellow, including `כונן מיון` plus `חופש`; duplicate-night conflicts remain red.

## GUI Progress and Stage Titles

- The GUI title must describe the roster stage that is actually running.
- Progress percentages should be weighted by expected computational work, including progress within long optimization stages, rather than merely by the number of top-level functions completed.
- Avoid misleading long plateaus such as quickly reaching the middle percentage and remaining there for most of the run.
- Percentages must remain monotonic. They are work estimates, not a promise of exact wall-clock time.

## Execution and Verification

- Do not run a full monthly roster generation or live Google-backed end-to-end run unless the user explicitly asks for that specific run.
- Normal implementation verification should use focused unit tests, compilation/static checks, and small targeted scripts.
- Preferred-request reconsideration must remain bounded. Run its additional direct-swap/cycle search only when a protected stage actually worsened request coverage or invalidated the original competition explanation; do not add an unbounded global optimization pass.
- The scheduler is already operational. Make focused improvements to the current algorithm rather than rebuilding it from scratch.
