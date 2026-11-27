# ResiRate implementation architecture

ResiRate is a Django application with server-rendered HTML and PostgreSQL. Its implemented scope covers address search, public profiles, resident contributions, accounts, reporting, and permission-controlled moderation. The local Docker deployment is the prototype deployment; cloud hosting is optional.

## System and deployment

```mermaid
flowchart LR
  browser[Guest or registered user browser] -->|HTTP localhost 8001| django[Django web container port 8000]
  moderator[Authorized moderator browser] -->|Session and CSRF| django
  django -->|PostgreSQL protocol port 5432| postgres[(PostgreSQL 17 container)]
  postgres --> volume[Persistent postgres_data volume]
  django -->|Verified HTTPS read only| geo[NYC Planning GeoSearch]
  browser -->|HTTPS styles and scripts| cdn[Bootstrap CDN]
```

The host exposes Django at 127.0.0.1:8001 and PostgreSQL at 127.0.0.1:5433. Both bindings are local. The source directory is mounted at /app. Compose waits for the database health check and applies migrations before starting Django's development server. Stopping or recreating containers preserves the named volume. These development settings are intended for a local demonstration. A future public deployment needs environment-based secrets, DEBUG disabled, allowed hosts, HTTPS, static serving, and a production application server.

GeoSearch provides address lookup and normalization. It does not provide housing violations or 311 building insights. HPD/311 integration is deferred and is not required for resident reviews or profiles. GeoSearch uses verified HTTPS, a 1.5-second socket timeout, and a process-local 60-second cache. A socket timeout is not a strict whole-request deadline; upstream DNS and transport behavior can still affect latency. Local results remain visible on provider failure, and opening an existing profile does not call the provider.

## Components and interfaces

| Component | Responsibility | Implementation |
| --- | --- | --- |
| Accounts | Registration, hashed passwords, sessions, private contribution lists | accounts/models.py and views.py; Django authentication |
| Buildings | Address search, signed address selection, profile aggregation | buildings/models.py, views.py, geosearch.py |
| Reviews | Review and rating validation, issue classification, ownership, atomic writes | reviews/models.py, forms.py, views.py |
| Moderation | Confidential reports, duplicate prevention, permission checks, removal, audit records | moderation/models.py, forms.py, views.py, signals.py |
| Presentation | Shared navigation, native controls, responsive Bootstrap layout, processing feedback | templates/ and static/ |
| Configuration | URL composition, middleware, database settings, friendly database errors | config/ |

| Interface | Producer and consumer | Contract |
| --- | --- | --- |
| IF-01 Browser pages | Browser and Django views | Named GET page routes; form-encoded POST with CSRF for mutations; redirect after success |
| IF-02 Address suggestions | Browser JavaScript and buildings/views.py | GET /api/addresses/suggestions/?q=; JSON suggestions with signed selection token |
| IF-03 Address resolution | Browser JavaScript and buildings/views.py | POST /buildings/resolve/ with selection_token; JSON building URL; expired or altered tokens rejected |
| IF-04 Database persistence | Django ORM and PostgreSQL | Foreign keys, unique constraints, rating range constraint, transactions; credentials from environment |
| IF-05 External addresses | buildings/geosearch.py and GeoSearch v2 | HTTPS GET search/autocomplete; parsed address metadata; bounded socket wait; safe service error |
| IF-06 Content reports | Signed-in browser and moderation views | GET/POST /moderation/reviews/<pk>/report/ or issues/<pk>/report/; reason plus optional comment |
| IF-07 Decisions | Authorized moderator and moderation views | GET queue/detail; POST /moderation/reports/<pk>/resolve/; dismissed or removed decision and optional note |

## Data model

```mermaid
erDiagram
  User ||--o{ Review : writes
  User ||--o{ IssueReport : submits
  Building ||--o{ Review : receives
  Building ||--o{ IssueReport : receives
  Review ||--o{ Rating : contains
  RatingCategory ||--o{ Rating : classifies
  User o|--o{ ContentReport : files
  Review o|--o{ ContentReport : flagged_review
  IssueReport o|--o{ ContentReport : flagged_issue
  ContentReport ||--o{ ModerationAction : records
  User o|--o{ ModerationAction : decides
```

Review stores author, building, body, optional floor_band/orientation, timestamps, and is_hidden. The public form requires written text. Existing records with blank text remain readable. One user may have one review per building. Rating stores a unique review/category pair and a score of 1–5, or NULL only for a category whose form permits no experience/not applicable. The database enforces the numeric range; the form enforces which categories allow NULL. RatingCategory stores key, label, display_order, and allows_na. Existing five categories remain required; elevators, packages/mail, parking, and amenities allow no experience. Adding categories is data-driven and does not require redesigning the form or aggregates. Historical reviews are not assigned invented scores when new categories are added.

IssueReport stores reporter, building, title, category, description, open/resolved status, visibility, and timestamps. Existing issues migrate to Other; users can reclassify their own reports. Profiles group visible issues by category, newest first within each group.

ContentReport retains the target kind/id, nullable live target foreign key, reporter, reason/comment, building address, content snapshot, status, and timestamps. The snapshot and original target identifiers survive author deletion. A unique reporter/kind/id constraint prevents repeat reports even after dismissal. ModerationAction stores the administrator, decision, note, and timestamp; it references the report with deletion protection. User deletion clears nullable audit identities. Author deletion closes pending reports as unavailable through a pre-delete signal.

## Calculations and visibility

Overall building rating is the arithmetic mean of every non-NULL score attached to a visible review. Each category average uses non-NULL scores for that category from visible reviews. A review's overall score is the mean of its own non-NULL category scores. Values display to one decimal; calculations use stored integers without rounding first. Categories with no numeric scores show No ratings yet. Buildings without numeric ratings show Insufficient rating information. No score is inferred from an issue report. A reviewer who supplies more applicable categories contributes more individual scores to the overall building mean; this is the same rule for all buildings.

Aggregates are computed from current data on each request, so create/edit/delete/moderation needs no cache invalidation. Profile queries prefetch ratings and categories and join authors to avoid a query per score. Search computes all result ratings in one aggregate query. Profiles show resident content only when is_hidden is false. Owner account lists retain access to hidden content; editing does not restore visibility.

## Execution and consistency

UC-01 search reads local address matches and external suggestions. Selection carries signed provider data with a 15-minute lifetime. Resolution finds or creates a building with a unique provider/building key.

UC-02 profile reads the building, visible reviews/issues, and current overall/category averages. Missing buildings return 404; missing content has explicit empty states.

UC-03 review create/edit validates text, structured apartment context, all category rows, duplicate categories, and score ranges. A transaction saves the review and replaces its rating rows together. Updates lock the review and preserve current moderation visibility. Invalid input returns 400, a duplicate review returns 409, and a database write failure rolls back and returns a clear 503 form error. Ownership is checked before changes. Delete uses POST, an atomic transaction, and a row lock.

UC-04 issue create/edit validates the required title/category/description, assigns ownership server-side, and saves atomically. Update locks preserve moderation visibility. Delete uses POST and closes pending content reports through the deletion signal.

UC-05 report creation requires login, validates a reason/comment, locks the target, snapshots it, and inserts the report transactionally. Duplicate reports return 409. Report identities and details are never included in public or author account pages.

UC-06 moderation requires moderation.moderate_content, including superusers. The queue shows pending reports and counts per target. Resolution locks the content before its report, records a decision, updates visibility if removing, and resolves all pending reports on that target atomically. Repeat resolution returns 409. Failed decisions roll back hidden state, report states, and audit entries together. Generic Django admin is not used to expose confidential reporting records.

## State model

```mermaid
stateDiagram-v2
  state Review {
    [*] --> Visible
    Visible --> Visible: owner edits atomically
    Visible --> Hidden: moderator removes
    Hidden --> Hidden: owner edits
    Visible --> Deleted: owner deletes
    Hidden --> Deleted: owner deletes
  }
  state ContentReport {
    [*] --> Pending: authenticated report
    Pending --> Dismissed: moderator keeps
    Pending --> Removed: moderator removes
    Pending --> Unavailable: author deletes target
  }
```

Issue visibility has the same moderation lifecycle as Review; its open/resolved operational status is separate. Current resident forms leave operational status open rather than accepting a client-supplied status. A Rating exists only within its review transaction. A ModerationAction is an append-only application record created by a successful decision.

## Maintenance and recovery

Run migrations before serving new code. Never remove the PostgreSQL volume to apply a schema update. Model migrations add fields without deleting existing reviews/issues/scores. Tests inject failures after the review has saved and after rating deletion to verify rollback. Middleware returns a simple 503 without requiring a working database if an uncaught database exception reaches a view. A persistent database outage cannot serve database-backed profiles; provider outages can.

The test suite, HTTP load test, browser checks, traceability, and outstanding human acceptance steps are described in requirements.md and verification/README.md.
