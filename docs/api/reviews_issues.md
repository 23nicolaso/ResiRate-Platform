# Review and issue-report browser routes

These routes are implemented in `reviews/views.py` using Django forms and
HTML templates. They accept standard form-encoded POST submissions. The JSON
examples in `reviews/contracts.py` describe a possible future API; they are
not the wire format of these browser routes.

All routes require login. Anonymous users are redirected to login with a
`next` destination. All mutations require POST and CSRF protection.

| Route | GET | Successful POST |
| --- | --- | --- |
| `/buildings/<building_pk>/reviews/new/` | Review form, or redirect to existing review edit | Save review and all scores; redirect to building |
| `/reviews/<pk>/edit/` | Prepopulated review form | Replace own text/scores; redirect to building |
| `/reviews/<pk>/delete/` | Confirmation | Delete own review and scores; redirect to building |
| `/buildings/<building_pk>/issues/new/` | Issue form | Save issue; redirect to building |
| `/issues/<pk>/edit/` | Prepopulated issue form | Update own title/description; redirect to building |
| `/issues/<pk>/delete/` | Confirmation | Delete own issue; redirect to building |

Invalid submissions render the bound form with HTTP 400 and persist no
changes. Duplicate review POSTs return 409. Existing records belonging to
another user return 403 on edit/delete. Missing buildings/contributions
return 404 for authenticated users. Unsupported methods return 405.

## Review fields

- `body`: required written review, at most 2000 characters. Remove exact apartment or unit numbers.
- Standard Django formset management fields: `form-TOTAL_FORMS` and
  `form-INITIAL_FORMS` (render `ratings_formset.management_form`).
- For every category: `form-<index>-category` (category primary key) and
  `form-<index>-score` (1–5; blank only for optional categories).
- Categories are seeded as maintenance, cleanliness, noise, management, and
  safety (required), plus elevator, packages, parking, and amenities (allow no experience/N/A). Every category row must appear exactly once. Missing rows, duplicates, invalid scores, or missing required scores reject the complete submission. Optional blank scores persist as NULL and do not affect averages.
- `floor_band`: optional `low`, `middle`, or `high` (1–5, 6–15, 16+).
- `orientation`: optional `north`, `south`, `east`, `west`, `street`, or `courtyard`.
- One review per user/building. Author and building come from the session
  and URL, not submitted identity fields.
- Review text and all scores save in one database transaction.

## Issue fields

- `title`: required, at most 150 characters.
- `category`: required; maintenance, noise, elevator, safety, packages, management, amenities, or other.
- `description`: required, at most 2000 characters.
- Reports default to `open`. Editing these forms preserves status.
- Reporter and building come from the session and URL. Multiple issue
  reports per user/building are allowed.

## Retrieval

Building profiles embed public reviews, category scores, issues, and the
current overall/category means. Hidden content is excluded. Issues are grouped by category, newest first. Account routes `/accounts/reviews/` and
`/accounts/issues/` list only the signed-in user's contributions with edit
and delete links. `/accounts/` shows contribution counts.

## Moderation

GET/POST `/moderation/reviews/<pk>/report/` and `/moderation/issues/<pk>/report/` require login. POST fields are `reason` (abuse, spam, misleading, privacy, other) and optional `comment` (up to 1000 characters). Reporting the same target twice returns 409, even if the earlier report was dismissed. Reporter identity is not exposed to authors or public profiles.

GET `/moderation/` and `/moderation/reports/<pk>/` require `moderation.moderate_content`. POST `/moderation/reports/<pk>/resolve/` accepts `decision` (`dismissed` or `removed`) and optional `note` (up to 1000 characters). It records the administrator/time and resolves every pending report on the target in one transaction. Removed content and its scores disappear from public results. Repeated resolution returns 409. Author deletion closes pending reports and preserves confidential snapshots. Hidden content remains editable/deletable by its owner; editing does not restore visibility.

Contribution and decision write failures roll back and return 503 with a retry message. A persistent database outage produces a standalone 503 page. Policies: `/terms/`, `/guidelines/`.
