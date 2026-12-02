# ResiRate

Residential building reviews for NYC. Uses Django, PostgreSQL, and HTML templates styled with Bootstrap. Django and PostgreSQL run in Docker for local development.

## Install tools (first time only)

Skip anything you already have installed.

1. Install [Git](https://git-scm.com/install/windows) using the default installer options. It lets you clone the repository and share changes.
2. Install [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/), using the WSL 2 backend. If Docker asks for WSL installation, open PowerShell as administrator, run `wsl --install`, and restart Windows if prompted. If WSL needs updating, run `wsl --update`. Start Docker Desktop and wait until its engine is running; use Linux containers for this project.
3. Install an editor such as [VS Code](https://code.visualstudio.com/download), or use your existing editor. In VS Code, choose File > Open Folder and select the cloned project folder.
4. Reopen your terminal after installation and check:

```powershell
git --version
docker --version
docker compose version
docker info
```

The first three commands should print versions; `docker info` should show server information without a connection error. Docker Desktop includes Compose. Python, Django, PostgreSQL, and their dependencies are installed inside the containers; you do not need separate local installations. Bootstrap CSS is loaded by the page from a CDN.

To get the code, copy this repository's clone URL from GitHub's Code button and run `git clone <repository-url>` with the actual URL, then open the downloaded folder. Continue with Run locally below.

## Run locally

Both frontend and backend developers use this same Docker setup. Clone the repository with Git, open it in your editor, and run all commands below from the folder containing `compose.yaml` and `manage.py`.

Install and start Docker Desktop. From the project folder, run:

```powershell
docker compose up --build -d
```

Docker installs Python dependencies, waits for PostgreSQL, applies migrations, and starts Django. No local Python installation, virtual environment, or `.env` file is required for this setup. The first build takes longer while images and dependencies download.

Open http://127.0.0.1:8001/. To add sample buildings through http://127.0.0.1:8001/admin/, first create an administrator:

```powershell
docker compose exec web python manage.py createsuperuser
```

For later sessions, run `docker compose up -d`. Run `docker compose up --build -d` after dependency or Dockerfile changes. Python changes reload automatically; refresh the browser after template or static-file changes.

View startup errors with `docker compose logs -f web`. Use `docker compose stop` to stop both services. The Docker volume keeps database data between restarts. Each teammate has their own database; Git does not share its contents. The website uses port 8001 on your computer to avoid conflicts with a local Django server on port 8000.

## Backend routes

Shared custom error responses belong in `config/errors.py`. Views import `not_implemented` from that module for unfinished features.

Search, profiles, accounts, contributions, content reports, and moderation routes are implemented. Account and contribution pages require login, and edit/delete operations require ownership. POST requests use Django CSRF protection. Successful contributions redirect to the profile; invalid submissions return 400, duplicate reviews/reports return 409, and handled database write failures return a clear 503 error. Login preserves a safe local `next` destination.

These are Django page/form routes: GET displays information or a form; POST performs changes. Deletion GET requests display confirmation. Registration/login are public; account/contribution/reporting actions require login; moderation queue/detail/resolution require `moderation.moderate_content`. Superusers have this permission; other designated moderators can receive it through the Django admin user permissions page.

| Path | Methods | Purpose |
| --- | --- | --- |
| `/` | GET | Building address search (basic implementation) |
| `/buildings/<pk>/` | GET | Building profile (basic implementation) |
| `/accounts/register/` | GET, POST | Registration |
| `/accounts/login/` | GET, POST | Login |
| `/accounts/logout/` | POST | Logout |
| `/accounts/` | GET | Account dashboard |
| `/accounts/reviews/` | GET | Own reviews |
| `/accounts/issues/` | GET | Own issue reports |
| `/buildings/<building_pk>/reviews/new/` | GET, POST | Submit review and category ratings |
| `/reviews/<pk>/edit/` | GET, POST | Edit own review and ratings |
| `/reviews/<pk>/delete/` | GET, POST | Confirm/delete own review |
| `/buildings/<building_pk>/issues/new/` | GET, POST | Submit issue report |
| `/issues/<pk>/edit/` | GET, POST | Edit own issue report |
| `/issues/<pk>/delete/` | GET, POST | Confirm/delete own issue report |
| `/moderation/reviews/<pk>/report/` | GET, POST | Flag a review |
| `/moderation/issues/<pk>/report/` | GET, POST | Flag an issue report |
| `/moderation/` | GET | Flagged-content queue |
| `/moderation/reports/<pk>/` | GET | Flagged-content details |
| `/moderation/reports/<pk>/resolve/` | POST | Keep/remove content and resolve flags |
| `/admin/` | Django admin | Existing administration interface |

Profiles display visible reviews, overall/category rating averages, and issues grouped by category and date. Search results include overall ratings. Rating changes and moderation removal affect aggregates on the next request. `/terms/` and `/guidelines/` describe contribution and moderation policies. GeoSearch supplies addresses; supplemental HPD/311 information is deferred.

Reviews allow one contribution per user/building and save text/context/scores atomically. Maintenance, cleanliness, noise, management, and safety require 1–5 scores. Elevators, package/mail services, parking, and amenities allow “Not applicable / no experience”; NULL scores are excluded from averages. Existing scores are preserved by migrations. Broad floor ranges and orientation are optional. Content reports are confidential; moderators can keep/remove content with recorded decisions. Owner edits do not restore removed content.

## Python linting

Install the development tools in the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

Check Python code:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
```

Apply safe automatic fixes:

```powershell
.\.venv\Scripts\python.exe -m ruff check . --fix
```

Ruff checks common Python errors, unused imports, and import ordering.
