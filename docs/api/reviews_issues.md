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

- `body`: optional, at most 2000 characters.
- Standard Django formset management fields: `form-TOTAL_FORMS` and
  `form-INITIAL_FORMS` (render `ratings_formset.management_form`).
- For every category: `form-<index>-category` (category primary key) and
  `form-<index>-score` (integer 1 through 5).
- Categories are seeded as maintenance, cleanliness, noise, management, and
  safety. Each must appear exactly once. Missing, duplicate, or invalid
  scores prevent the entire review from saving.
- One review per user/building. Author and building come from the session
  and URL, not submitted identity fields.
- Review text and all scores save in one database transaction.

## Issue fields

- `title`: required, at most 150 characters.
- `description`: required, at most 2000 characters.
- Reports default to `open`. Editing these forms preserves status.
- Reporter and building come from the session and URL. Multiple issue
  reports per user/building are allowed.

## Retrieval

Building profiles embed public reviews, category scores, issues, and the
current overall mean score. Account routes `/accounts/reviews/` and
`/accounts/issues/` list only the signed-in user's contributions with edit
and delete links. `/accounts/` shows contribution counts.

Moderation flagging and resolution routes remain placeholders.
