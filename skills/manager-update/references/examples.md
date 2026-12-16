# Manager update examples

These use invented work; write about the real change. Read them for tone and shape, not as phrases to copy.

## Shipped feature (good)

Manager update: Customers can now export their invoice history as a spreadsheet from the billing page, which replaces a request the support team currently handles by hand. Exports were checked against large accounts and stay responsive. The scheduled monthly export is next.

## Partial work (good)

Manager update: The billing page now lets customers export their invoice history as a spreadsheet, replacing a request the support team handles by hand. The export has been checked on standard accounts; large accounts are still untested and monthly scheduling has not been built yet.

## Risk reduction or maintenance (good)

Manager update: A flaw that could have sent customers duplicate payment receipts has been fixed before it affected anyone. The fix was checked against last month's transaction records, and no customer data needs correcting. No action is needed from you.

## Investigation or decision (good)

Manager update: We now know why invoice exports time out for accounts with over a year of history: reports are rebuilt from scratch on every request and the data has outgrown the current limit. Reusing stored totals would fix the failure for every affected account and takes about two days. We recommend doing it next, ahead of the dashboard work.

## Blocked or bad news (good)

Manager update: The billing export is on hold: the payment provider's sandbox has been unavailable since Monday, so exports cannot yet be checked against real transactions. The work is ready to test as soon as access returns; if it is not restored by Thursday, the release date slips by a week and I will need your help escalating with the provider.

## Final update for a whole piece of work (good)

Manager update (final): Customers can now export invoice history on demand or on a monthly schedule, which removes a manual support task and gives finance a consistent report. Every part was checked before it was combined, and a final review of the whole feature found and fixed two issues in how large exports are handled. Exports of very large accounts take a few minutes, which is acceptable for now but worth watching. One follow-up remains: the export does not yet include credit notes, which was not part of this work.

## Process log (bad)

Manager update: Implemented ExportService in billing/export.ts and added 14 tests. The implementer subagent finished in a worktree and I merged branch ticket-42 after lint passed.

(File names, process narration, and nothing about why it matters.)

## Inflated and vague (bad)

Manager update: Successfully delivered a robust, seamless overhaul of the billing export system — a major win for customers. Testing went great and everything is working perfectly. This will transform how customers manage invoices.

(Hype words, unverifiable praise, no concrete outcome, and no real evidence anything was checked.)
