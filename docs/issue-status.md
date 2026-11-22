# Status of the fourteen implementation issues

| Issue | Delivered | Remaining human work |
| --- | --- | --- |
| 1 Content flagging | Authenticated report forms, reasons/comments, confidential storage, duplicate prevention, tests | None for implementation |
| 2 Administrator moderation | Permission-controlled queue/detail, keep/remove decisions, atomic audit trail, hidden-content exclusions, deletion handling, tests | Designated moderator assignment as needed |
| 3 Issue categories | Migration, required category field, create/edit validation, category/date grouping | Existing users may reclassify reports migrated to Other |
| 4 Category averages | Current visible numeric score aggregates, empty states, moderation/deletion updates | None for implementation |
| 5 Search-result ratings | One aggregate query, rating/empty display | None for implementation |
| 6 Rating category alignment | Nine categories; explicit N/A for elevators, packages, parking, amenities; original scores preserved | Team review of documented averaging/applicability policy |
| 7 Apartment context | Optional broad floor range and orientation, edit/clear, validation/display | None for implementation |
| 8 Response times | Provider timeout/cache, query prefetch, loading feedback, successful local HTTP benchmark and live smoke queries | Confirm conditions on the demonstration network |
| 9 Mobile and keyboard | Desktop/mobile Chromium checks, keyboard autocomplete/menu/action coverage, labels/overflow checks, screenshots reviewed | Other browser engines, actual phones, screen readers, representative users |
| 10 Failure recovery | Atomic writes/deletes/decisions, rollback tests, safe database error response, provider fallback | Operator recovery/full service outage exercise before any public deployment |
| 11 Terms/guidelines | Policy pages and footer/submission/report links | Team approval of wording |
| 12 Architecture/deployment | Repository architecture document and revised SSDS Design DOCX with interfaces, data/execution design, diagrams and local deployment | Independent review/approval; actual team milestone hours/defects |
| 13 Traceability/acceptance | Requirement/scenario mapping, application/load/browser/live-provider results, CI workflow, alpha-test form | Actual alpha participants, independent review, branch protection, instructor acceptance |
| 14 Public-data scope | Consistent distinction between implemented address lookup and deferred supplemental HPD/311 data | None for documentation |

Evidence and reproduction commands are in verification/README.md. The original source Word document is unchanged. No cloud deployment, publication, GitHub issue creation, or final course acceptance is claimed.
