# Frontend templates: what each view needs to pass

The routes below render their templates with the context listed. Field names follow `reviews/forms.py`
and Django's built-in auth forms, so the forms can be passed in unchanged.

| Route (name) | Template | Context |
| --- | --- | --- |
| `buildings:search` | `buildings/search.html` | `query`, `buildings`, `addresses`, `search_error` (unchanged) |
| `buildings:detail` | `buildings/detail.html` | `building`, `average_rating`, `rating_categories` with `average_rating`, prefetched visible `reviews`, and visible `issues` ordered by category/date. Never read unfiltered related managers in public templates. |
| `accounts:dashboard` | `accounts/dashboard.html` | `review_count`, `issue_count`; current user comes from the auth context processor |
| `accounts:my_reviews` | `accounts/my_reviews.html` | `reviews` belonging to the current user |
| `accounts:my_issues` | `accounts/my_issues.html` | `issues` belonging to the current user |
| `accounts:login` | `accounts/login.html` | `form` (`AuthenticationForm`), optional `next` |
| `accounts:register` | `accounts/register.html` | `form` (`UserCreationForm` subclass for `accounts.User`) |
| `reviews:review_create` | `reviews/review_form.html` | `building`, `form` (`ReviewForm`), `ratings_formset` (`ReviewRatingsFormSet(initial=ReviewRatingsFormSet.required_initial())`) |
| `reviews:review_edit` | `reviews/review_form.html` | same as create, plus `review` |
| `reviews:review_delete` (GET) | `reviews/review_confirm_delete.html` | `review` |
| `reviews:issue_create` | `reviews/issue_form.html` | `building`, `form` (`IssueReportForm`) |
| `reviews:issue_edit` | `reviews/issue_form.html` | same as create, plus `issue` |
| `reviews:issue_delete` (GET) | `reviews/issue_confirm_delete.html` | `issue` |
| `moderation:report_review` / `report_issue` | `moderation/report_form.html` | `form`, `target` with building |
| `moderation:queue` | `moderation/queue.html` | pending `reports`, each with `report_count` |
| `moderation:report_detail` | `moderation/detail.html` | `report`, `related_reports`, `actions`, resolution `form`; moderator permission required |

All forms POST back to their own route and include `{% csrf_token %}`.
The ratings formset uses Django's default `form` prefix
(`form-0-category`, `form-0-score`, ...).

`base.html` shows Django `messages` as Bootstrap alerts, so views can use
`messages.success(request, "...")` after a successful POST.

## Shared pieces

- `templates/components/`: `search_bar.html`, `building_card.html`,
  `rating_display.html`, `form_field.html`, `form_errors.html`,
  `empty_state.html` (usage is documented at the top of each file).
- `static/css/styles.css`: shared styles on top of Bootstrap 5.3.8.
- `static/js/main.js`: CSRF/fetch helpers and Bootstrap classes for Django
  form widgets inside `<form class="rr-form">`.
- `static/js/address-search.js`: address autocomplete on the search page.
  It calls `buildings:address_suggestions` and then POSTs the chosen
  `selection_token` to `buildings:resolve_address`, then opens the returned
  building URL.
