![CI](https://github.com/mraadrsh45/workora-devops-task/actions/workflows/ci.yml/badge.svg)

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
- No release workflow yet (Task 4)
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

## Continuous integration

Continuous integration (CI) means every change is checked automatically in a clean environment before it merges into `main`. Every push to `main` and every pull request targeting `main` (plus optional manual runs via `workflow_dispatch`) triggers the GitHub Actions workflow in [`.github/workflows/ci.yml`](.github/workflows/ci.yml). Its permissions are locked down to `contents: read`.

### What each step does

| Step | What it does, in plain words | Why it is there |
|---|---|---|
| `on: push`, `pull_request`, and `workflow_dispatch` | Starts the workflow after merges to `main`, on pull requests into `main`, or when triggered manually from the Actions tab | Ensures every change is checked automatically before and after merging |
| `runs-on: ubuntu-latest` | GitHub starts a fresh Linux runner for the job and discards it when finished | Proves the project passes in a clean environment, not only on one laptop |
| Check out the code | Copies the repository at the commit being tested onto the runner using `actions/checkout@v7` | The runner starts empty, so it needs the source code first |
| Set up Python (with pip cache) | Installs Python `3.13` using `actions/setup-python@v7` and caches pip downloads keyed on `requirements*.txt` | Keeps the Python version consistent and speeds up repeat runs |
| Install the packages | Runs `python -m pip install -r requirements.txt -r requirements-dev.txt` | Installs both app dependencies and dev tools (`pytest`, `flake8`) |
| Check the code style with flake8 | Runs `flake8` using the rules in `.flake8` | Catches style issues and common mistakes like unused imports |
| Run the tests with pytest | Runs `python -m pytest` using the settings in `pytest.ini` | Verifies routes and validation rules work before code reaches `main` |

### A failing run, then a passing run

- First CI workflow PR: [PR #7 — Add GitHub Actions CI workflow](https://github.com/mraadrsh45/workora-devops-task/pull/7) ([run 53000362269](https://github.com/mraadrsh45/workora-devops-task/actions/runs/53000362269))
- Pull request that broke a test on purpose: [PR #8 — Demonstrate failing and passing CI check](https://github.com/mraadrsh45/workora-devops-task/pull/8)
- The failed run: [run 53001391805](https://github.com/mraadrsh45/workora-devops-task/actions/runs/53001391805) (`tests/test_app.py::test_a_200_character_note_is_accepted` failed with `AssertionError: assert 400 == 201`; `1 failed, 11 passed in 0.18s`)
- The passing run after the fix: [run 53001741569](https://github.com/mraadrsh45/workora-devops-task/actions/runs/53001741569) (pip cache restored, all 12 tests and `flake8` passed)

Temporarily lowering `MAX_NOTE_LENGTH` from `200` to `100` in `app.py` caused `POST /api/notes` with a 200-character note to return HTTP `400` instead of `201`. Restoring `MAX_NOTE_LENGTH = 200` in the same pull request made the next run pass while preserving the failed run history on PR #8. _(Screenshot of the failed check to be added manually from PR #8 / run `53001391805`.)_

### The required check

The `Protect Main` ruleset requires the `test` status check (the job name in `.github/workflows/ci.yml`) to pass before a pull request can merge into `main`. When the check failed on PR #8, GitHub reported the pull request as `BLOCKED` and disabled merging; once the fix commit passed, the status changed to `CLEAN`.
