# Contributing to the notes app

Thank you for helping. This file explains how to propose a change, so that every change is easy to review and safe to merge.

## What you need first

- **Python 3.10 or newer**
- **Git** (with your GitHub username and email configured via `git config`)
- A local copy of the repository:

```bash
git clone https://github.com/mraadrsh45/workora-devops-task.git
cd workora-devops-task
```

## Run the app and the checks

Create a virtual environment, install dependencies, and run the checks before opening a pull request:

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS / Linux
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
flake8
python app.py
```

Both `python -m pytest` and `flake8` must pass before a pull request is opened.

## Propose a change

1. Start from an up-to-date `main`:
   ```bash
   git switch main
   git pull
   ```
2. Create a short, descriptive branch:
   ```bash
   git switch -c feature/short-name
   ```
   Use prefixes like `feature/`, `fix/`, `docs/`, or `chore/`.
3. Write clear commit messages following the rules at <https://cbea.ms/git-commit/>:
   - Use the imperative mood (e.g., `Add an about page`).
   - Keep the subject line to about 50 characters, capitalized, with no trailing period.
   - Keep one idea per commit.
   - Explain why in the commit body when the reason is not obvious.
4. Push the branch and open a pull request into `main`. Fill in the form provided by `.github/pull_request_template.md`: what changed, why, how you checked it, and any notes for the reviewer.

## How a change gets merged

`main` is protected by a repository ruleset (`Protect Main`): direct pushes, force pushes, and branch deletion are blocked, and every change must arrive through a pull request.

Before merging, check that the PR is focused, tests pass, no debug leftovers or secrets are included, and the description clearly explains the change. Once merged, delete the feature branch on GitHub and locally (`git branch -d <branch>`).

## Reporting a problem

Open a GitHub issue that includes:

- The steps to reproduce the problem
- What you expected to happen
- What actually happened (including any error message)
