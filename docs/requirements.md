# ResiRate requirements and acceptance status

Updated November 19, 2026. This matrix maps SSDS Version 2.1 requirements to implementation and verification. Implemented does not mean final instructor acceptance. Representative-user alpha testing, independent peer review, policy approval, and the instructor demonstration remain human activities.

## Requirement traceability

| Requirement | Use cases | Design components | Verification | Status |
| --- | --- | --- | --- | --- |
| FR-01.1–01.6 | UC-01 | buildings/views.py; geosearch.py; search and building-card templates; address-search.js | GeoSearchTests; AddressEndpointTests; RequirementsTests search tests; browser guest search/autocomplete | Implemented; local and simulated-provider coverage |
| FR-02.1–02.7 | UC-02 | profile view/template; Rating and RatingCategory | ReviewModelTests; RequirementsTests N/A scores and profile tests; ModerationWorkflowTests removal; browser profiles | Implemented |
| FR-03.1–03.9 | UC-03 | Review; review/rating forms; reviews/views.py; account lists | ContributionViewTests; RequirementsTests apartment context, rollback, script escaping; browser create/edit/delete | Implemented |
| FR-04.1–04.8 | UC-04 | IssueReport category/date; issue form/views; grouped public profile | IssueReportFormTests; ContributionViewTests; RequirementsTests; browser create/edit/delete | Implemented |
| FR-05.1–05.8 | UC-03/04 preconditions | accounts; Django authentication; ownership decorators/checks | AccountFlowTests; ContributionViewTests authorization; browser signup/login/logout | Implemented |
| FR-06.1–06.12 | UC-05/06 | moderation models/forms/views; deletion signal; visibility queries | ModerationWorkflowTests; ModerationRouteTests; browser report/remove/dismiss/403 | Implemented |
| NFR-01.1–01.6 | All | base template; labelled native controls; Bootstrap responsive layout; autocomplete keyboard behavior | tools/browser_check.py and .cjs; desktop/narrow Chromium flows; screenshot review | Automated checks completed on tested viewports; broader browser and human usability review pending |
| NFR-02.1–02.6 | UC-03–06 | Django password hashing/CSRF/escaping; ownership; moderation permission; structured apartment context | AccountFlowTests; RequirementsTests; ModerationWorkflowTests permission/privacy/CSRF | Technical controls implemented; human policy review pending |
| NFR-03.1–03.6 | UC-01–04 | aggregate queries; rating prefetch; GeoSearch cache/socket timeout; processing feedback | buildings.test_performance; docs/verification/performance.json | Local 5-worker benchmark passed; external-provider latency not guaranteed |
| NFR-04.1–04.6 | UC-02–04/06 | Foreign keys; unique/range constraints; atomic contribution and decision writes | ReviewModelTests; ContributionViewTests; RequirementsTests fault injection; moderation rollback | Tested for simulated write failures; persistent outage gets 503 |
| NFR-05.1–05.6 | UC-03–06 | shared validation; content guidelines; confidential reports/snapshots; public visibility | Form tests; ModerationWorkflowTests; browser moderation | Implemented; guideline wording awaits team approval |
| NFR-06.1–06.6 | All | Django apps; data-driven categories; separate GeoSearch adapter; architecture and installation docs | source/design review; migrations check; docs/architecture.md | Documented and implemented; independent design review pending |

Privacy scope: structured apartment fields cannot contain exact unit numbers. Public contributions require written review text, reject recognizable unit-number references, and redact those references from older content when rendering. Public profiles omit the author's sign-in username. Free-text contributions are escaped and remain subject to reporting and moderation. The application does not automatically identify every possible disclosure of personal information in arbitrary text; this is a known limitation requiring review and moderation.

## Scenario evidence

| Test | Evidence and practical limits |
| --- | --- |
| ST-01 | Local search results display address and rating; guest selection and keyboard autocomplete exercised in browser with simulated address results. |
| ST-02 | RequirementsTests verifies no-results output; external empty/failure responses covered separately. |
| ST-03 | Profile overall/category ratings, reviews/issues, and empty-building state checked in unit/integration tests and browser. |
| ST-04 | Form POST and browser submission display confirmation and recalculate aggregates. |
| ST-05 | Missing/duplicate category rows, invalid/out-of-range scores, invalid required fields, and required N/A rejection leave data unchanged. |
| ST-06 | Owner changes/deletion and nonowner denial tested; database aggregates change on subsequent requests. |
| ST-07 | Issue categories/dates and create/edit/delete checked; default migration category is Other for existing reports. |
| ST-08 | Registration, invalid login, safe redirects, logout, and anonymous posting restrictions covered by AccountFlowTests and browser. |
| ST-09 | Confidential reports, duplicates, permission denial, remove/dismiss, audit records, author deletion, repeated resolution, and moderation rollback covered. |
| ST-10 | Password hashing, CSRF rejection, escaped scripts, restricted report details, structured apartment context covered. Arbitrary-text PII detection is not claimed. |
| ST-11 | 240 HTTP requests, 5 workers, 200 buildings, initially 30 reviews and 30 issues. All under 3 seconds. Provider simulated; full metrics in verification/performance.json. |
| ST-12 | Chromium desktop 1280×900 and mobile emulation 390×844; native controls and keyboard activation; layout/labels/JS checks. Actual phones, other engines, screen readers, and representative-user usability testing remain pending. |
| ST-13 | Injected database write failures verify rollback of creates, edits, and decisions. Provider failures preserve local results/profile access. Full database-service outage and operator recovery should also be exercised before deployment. |

## Public data scope

GeoSearch integration supplies address matching and normalization. Supplemental HPD violations/311 complaints are deferred. Resident reviews, ratings, and reports remain useful independently of supplemental datasets. An empty profile truthfully displays missing resident information. No initial housing insights from government datasets are promised for this release. This supersedes the earlier cold-start statement in Section 5.4 of SSDS Version 2.0.

## Remaining acceptance work

1. A teammate reviews policy wording, permissions, migrations, and the design document.
2. Representative renters/students perform the scenarios in verification/alpha-test.md and record observations without developer coaching.
3. Validate target browsers/devices beyond the two Chromium viewports and include screen-reader feedback where available.
4. Review live GeoSearch availability and response times on the demonstration network. The isolated load test does not measure that service.
5. Perform the instructor demonstration and record acceptance. Do not mark these steps complete without actual participants/results.
6. Team members complete the Design milestone hours and defect-count tracking with their actual records; historical entries were preserved and no team effort figures were invented.
