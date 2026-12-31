# Notes app: Workora DevOps starter

A small Python web app for Workora DevOps Tasks 1 to 6. It keeps short notes and counts visits.
It is made up for practice.

## Run it on your computer

You need Python 3.10 or newer.

```
python -m venv .venv
.venv\Scripts\activate            (Windows)
source .venv/bin/activate         (Mac or Linux)
pip install -r requirements.txt -r requirements-dev.txt
python app.py
```

Then open http://localhost:8000

## Check it

```
pytest
flake8
```

Both should pass before you change anything.

## Routes

| Route | What it does |
|---|---|
| `GET /` | Home page |
| `GET /about` | About page explaining the app |
| `GET /health` | Returns `{"status": "ok"}` and whether Redis is connected |
| `GET /version` | Returns the release number from `APP_VERSION` |
| `GET /visits` | Adds one to the visit counter and shows it |
| `GET /api/notes` | Lists all notes |
| `POST /api/notes` | Adds a note: `{"text": "Buy milk"}` (1 to 200 characters) |
| `GET /api/notes/<id>` | Shows one note |
| `DELETE /api/notes/<id>` | Deletes a note |

Try it from a second terminal:

```
curl -X POST -H "Content-Type: application/json" -d "{\"text\": \"Buy milk\"}" http://localhost:8000/api/notes
curl http://localhost:8000/api/notes
```

Notes are kept in memory, so they disappear when the app restarts. That is on purpose: the
visit counter is the part you make permanent with Redis in Task 3.

## Settings

The app reads its settings from environment variables:

| Variable | Default | Used for |
|---|---|---|
| `PORT` | `8000` | The port the app listens on |
| `APP_VERSION` | `dev` | The release number shown on `/version` (Task 4) |
| `REDIS_URL` | not set | For example `redis://redis:6379/0`. Without it, visits are counted in memory (Task 3) |

## What is not here yet

- No `Dockerfile`, `.dockerignore` or `compose.yaml` (Task 3)
- No GitHub Actions workflows (Tasks 2 and 4)
- No Kubernetes or Terraform files (Tasks 5 and 6)

You write these yourself. Never commit passwords, tokens or a real `.env` file.

## Team workflow

`main` is protected by the active `Protect Main` ruleset, so every change reaches `main` through a branch and pull request. Release [`v1.0.0`](https://github.com/mraadrsh45/workora-devops-task/releases/tag/v1.0.0) tags the state with the `/about` page, its test, the PR template, and `CONTRIBUTING.md`.

### Pull requests

- [PR #1 — Add the starter notes app](https://github.com/mraadrsh45/workora-devops-task/pull/1): Put the starter Flask app, tests, and config files onto the protected `main` branch.
- [PR #2 — Add an about page and PR template](https://github.com/mraadrsh45/workora-devops-task/pull/2): Added `GET /about` inside `create_app()`, its pytest test, and `.github/pull_request_template.md`.
- [PR #3 — Update home heading to team edition](https://github.com/mraadrsh45/workora-devops-task/pull/3): Changed the home page `<h1>` heading to `Workora notes app: team edition`.
- [PR #4 — Update home heading for students](https://github.com/mraadrsh45/workora-devops-task/pull/4): Changed the same heading line to `Workora notes app for students` and resolved the resulting conflict with PR #3.
- [PR #5 — Add contributing guidelines](https://github.com/mraadrsh45/workora-devops-task/pull/5): Added the completed `CONTRIBUTING.md` guide for setup, checks, branching, commits, and reviews.

### Merge conflict resolution

Both `heading-team` (PR #3) and `heading-students` (PR #4) edited line 50 of `app.py` (the home page `<h1>` heading), so merging PR #3 first caused a conflict when merging `origin/main` into `heading-students`. I resolved it by combining both versions into `<h1>Workora notes app: team edition for students</h1>` and removing all conflict markers. This preserved the intent of both pull requests while keeping the phrase `notes app` so `test_home_page_loads` continues to pass.
