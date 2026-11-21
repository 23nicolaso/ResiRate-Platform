# Verification evidence

All automated checks use test databases; the development data is not replaced by fixtures. Screenshots and browser fixture IDs are generated locally and excluded from Git. JSON measurements are retained as evidence for this change, not as guarantees for every machine or future build.

## Application checks

```powershell
docker compose exec -T web python manage.py check
docker compose exec -T web python manage.py makemigrations --check --dry-run
docker compose exec -T web python manage.py test
.\.venv\Scripts\python.exe -m ruff check .
```

The HTTP benchmark is intentionally opt-in:

```powershell
docker compose exec -T -e RESIRATE_LOAD_TEST=1 web python manage.py test buildings.test_performance
```

It uses Django's live HTTP test server and disposable PostgreSQL database, five concurrent workers, 200 buildings, and 30 initial reviews/issues. There are 60 requests per workflow: search, profile, review submission, and issue submission. Submissions follow the redirect and include rendering the resulting profile in their timings. GeoSearch returns immediate simulated empty results. Results are saved to performance.json. Timing assertions enforce search p95 at most three seconds and every sampled profile/submission at most three seconds.

Recorded application run: 58 tests passed, with the single opt-in benchmark skipped in the default suite and passed separately. System checks, migration drift checks, and Ruff passed. A separate read-only live provider check (`docker compose exec -T web python tools/address_smoke.py`) returned 10 matches for each of two public sample queries in 0.268 and 0.230 seconds. This small smoke check is not a provider load test or SLA.

## Browser checks

Requires the project Python environment, the local PostgreSQL service on port 5433, Node, and Playwright with a Chromium executable. Paths are supplied by environment variables, so no machine-specific paths are committed:

```powershell
$env:RESIRATE_NODE = '<absolute path to node.exe>'
$env:RESIRATE_NODE_MODULES = '<absolute package directory containing playwright>'
$env:RESIRATE_BROWSER = '<optional absolute Chromium executable path>'
.\.venv\Scripts\python.exe tools/browser_check.py
```

The runner creates test_resirate_browser, starts a temporary local HTTP server, seeds fictitious accounts/buildings, runs the browser flows, and drops its test database in a finally block. It never seeds the development database. Review the database name before changing the runner. Output: browser.json and local screenshots. GeoSearch is simulated to make flows reproducible. The browser script uses native keyboard activation and checks labels, horizontal overflow, and JavaScript errors. Some field filling/selection uses Playwright APIs; this is automated keyboard coverage rather than a claim that a person completed every task using only Tab.

## Interpretation

Passing automation verifies the behaviors exercised by these scripts. It does not establish legal approval of policies, production readiness, representative-user acceptance, screen-reader compatibility, or instructor acceptance. Record those separately in alpha-test.md and the SSDS.
