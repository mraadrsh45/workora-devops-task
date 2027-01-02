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

- No Kubernetes or Terraform files (Tasks 5 and 6)

You write these yourself. Never commit passwords, tokens or a real `.env` file.

## Run it with Docker Compose

The app and Redis each run in their own container inside the same Compose project network.
The `app` container serves the Flask notes API on port `8000`, and the `redis` container stores the
visit counter in `/data`. Because Compose provides service-name DNS on the shared network, the app
connects to Redis using the hostname `redis` (`redis://redis:6379/0`), while Redis keeps its port
closed to the host machine.

### Architecture overview

- **`Dockerfile`**: Builds a small image from `python:3.13-slim`, sets `PYTHONDONTWRITEBYTECODE=1`
  and `UNBUFFERED=1`, creates the non-root user `appuser`, installs only production dependencies
  from `requirements.txt` (before copying `app.py` to maximize Docker layer caching), exposes port
  `8000`, and runs `python app.py` as `appuser`.
- **`.dockerignore`**: Keeps `.git`, `.github`, virtual environments (`.venv`, `venv`), Python
  bytecode, test/coverage output (`.pytest_cache`, `.coverage`, `htmlcov`), and `.env` out of the
  build context so images stay small and never contain secrets.
- **`compose.yaml`**: Runs `app` (with `init: true` for clean signal handling, port `"8000:8000"`,
  `env_file: .env`, health check, and `depends_on` Redis health) alongside `redis:8-alpine` (with
  `redis-server --save 60 1 --loglevel warning`, health check, and named volume `redis-data:/data`).

### Before the first run

Copy `.env.example` to `.env` before starting Compose:

```bash
cp .env.example .env
```

`.env` is listed in both `.gitignore` and `.dockerignore`, so real settings and secrets are never
committed to Git or copied into a Docker image.

### Commands

| Command | Purpose |
|---|---|
| `docker compose up --build -d` | Build and start containers in the background |
| `docker compose ps` | Check container state and health |
| `docker compose logs app` | View application logs |
| `docker compose logs redis` | View Redis logs |
| `docker compose exec app sh` | Open a shell inside the running app container |
| `docker compose config` | Validate and print the resolved Compose configuration |
| `docker compose down` | Stop and remove containers and network (keeps volumes) |
| `docker compose down --volumes` | Stop containers and delete named volumes (`redis-data`) |
| `docker image ls` | List Docker images and their sizes |

### Application URLs

- Home page: http://localhost:8000/
- About page: http://localhost:8000/about
- Health check: http://localhost:8000/health
- Version: http://localhost:8000/version
- Visit counter: http://localhost:8000/visits
- Notes API: http://localhost:8000/api/notes

### Settings

| Setting | Example value | What it is for |
|---|---|---|
| `REDIS_URL` | `redis://redis:6379/0` | Connection URL for the Redis service on the Compose network |
| `APP_VERSION` | `dev` | Release number returned by `/version` and shown on `/` |

### Health checks and start order

- **Redis health check**: Runs `redis-cli ping` every 5s (timeout 3s, 5 retries) and expects `PONG`.
- **App health check**: Uses Python's `urllib.request.urlopen("http://localhost:8000/health", timeout=2)`
  every 10s (timeout 3s, 3 retries, 10s start period) so no `curl` binary is needed in the slim image.
- **Start order**: `depends_on` with `condition: service_healthy` makes Compose wait until `redis`
  reports healthy before starting `app`.

> Verified in GitHub Codespaces (`Docker 29.9.2-2`, `Docker Compose v5.6.1`):

```text
NAME                          IMAGE                     COMMAND                  SERVICE   CREATED          STATUS                    PORTS
workora-devops-task-app-1     workora-devops-task-app   "python app.py"          app       29 seconds ago   Up 24 seconds (healthy)   0.0.0.0:8000->8000/tcp, [::]:8000->8000/tcp
workora-devops-task-redis-1   redis:8-alpine            "docker-entrypoint.s…"   redis     32 seconds ago   Up 29 seconds (healthy)   6379/tcp
```

```text
$ docker compose exec redis redis-cli ping
PONG

$ curl -s http://localhost:8000/health
{"redis":"connected","status":"ok"}
```

### The visit counter survives a restart

Verified live against `http://localhost:8000/visits` in GitHub Codespaces:

1. After 3 visits:
   ```json
   {"storage":"redis","visits":1}
   {"storage":"redis","visits":2}
   {"storage":"redis","visits":3}
   ```
2. After `docker compose down` and `docker compose up -d` (both services healthy):
   ```json
   {"storage":"redis","visits":4}
   ```
3. After `docker compose down --volumes` and `docker compose up -d` (volume `workora-devops-task_redis-data` removed and recreated; both services healthy):
   ```json
   {"storage":"redis","visits":1}
   ```

The counter survives `docker compose down` because Redis stores snapshots in `/data`, which is
backed by the named volume `redis-data` outside the container lifecycle. Adding `--volumes`
deletes `redis-data`, so Redis starts empty and the counter begins again at `1`.

### The image

- `docker run --rm notes-app whoami`: `appuser` (the app runs as a non-root user to limit impact if
  the process is ever compromised).
- `docker image ls notes-app`:
  ```text
  IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
  notes-app:latest   ed217efec44f        188MB         45.7MB
  ```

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

## Releases

Continuous delivery means every release is built and published automatically by the same workflow from a known commit, never by hand from a laptop. Pushing a Git tag that starts with `v`, such as `v1.1.0`, triggers [`.github/workflows/release.yml`](.github/workflows/release.yml), which builds the image from `Dockerfile` (passing the tag name as `APP_VERSION`) and publishes it to GitHub Container Registry (`ghcr.io`) with two tags: the version tag and `latest`.

### How a release works

| Part of `release.yml` | What it does, in plain words |
|---|---|
| `on: push: tags: ["v*"]` | Runs the workflow only when a Git tag starting with `v` is pushed. Ordinary pushes and pull requests never publish an image by accident. |
| `permissions` | Grants `contents: read` (to check out code) and `packages: write` (to publish the container image), and nothing else. |
| Sign in to GitHub Container Registry | Uses `docker/login-action@v4` to sign in to `ghcr.io` with the job's short-lived `secrets.GITHUB_TOKEN` (no password or personal access token). |
| Work out the image name, tags and labels | Uses `docker/metadata-action@v6` to build the lowercase image name `ghcr.io/mraadrsh45/workora-devops-task`, generate the version tag and `latest`, and add OCI labels linking the package to this repository. |
| Build the image and push it | Uses `docker/build-push-action@v7` to build `Dockerfile` with `APP_VERSION=${{ github.ref_name }}` and push both tags to `ghcr.io`. |

### Releases and the package

- Release [`v1.1.0`](https://github.com/mraadrsh45/workora-devops-task/releases/tag/v1.1.0) (workflow run [`53012322553`](https://github.com/mraadrsh45/workora-devops-task/actions/runs/53012322553)): Adds the automated GHCR release pipeline and `APP_VERSION` build argument support so `GET /version` returns `v1.1.0`.
- Release [`v1.2.0`](https://github.com/mraadrsh45/workora-devops-task/releases/tag/v1.2.0) (workflow run [`53012839647`](https://github.com/mraadrsh45/workora-devops-task/actions/runs/53012839647)): Improves the home page with a short description, highlighted running version, and links to `/version` and `/about` (PR [#13](https://github.com/mraadrsh45/workora-devops-task/pull/13)).
- Package on `ghcr.io`: `https://github.com/mraadrsh45/workora-devops-task/pkgs/container/workora-devops-task` (tags: `v1.1.0`, `v1.2.0`, `latest`).

### Both versions run

```bash
docker pull ghcr.io/mraadrsh45/workora-devops-task:v1.1.0
docker pull ghcr.io/mraadrsh45/workora-devops-task:v1.2.0

docker run --rm --init -d -p 8001:8000 --name notes-old ghcr.io/mraadrsh45/workora-devops-task:v1.1.0
docker run --rm --init -d -p 8002:8000 --name notes-new ghcr.io/mraadrsh45/workora-devops-task:v1.2.0

curl http://localhost:8001/version   # {"version":"v1.1.0"}
curl http://localhost:8002/version   # {"version":"v1.2.0"}

docker stop notes-old notes-new
```

- `v1.1.0` digest: `sha256:1b3f67ea5a97ba78d7e0167b0e65ea5e775b789f1620bbc103076adf428eeab2`
- `v1.2.0` digest: `sha256:614d39274778cc6a170a1bbdc20b7952f78bc23db1b358f043f4e6a422e38866`

Verified in GitHub Codespaces (`verbose-engine-wrr6qxx5j5xgf94gw`):

```text
v1.1.0 (8001): {"version":"v1.1.0"}
v1.2.0 (8002): {"version":"v1.2.0"}
```

- `v1.1.0` `/version` screenshot: _(optional: add browser screenshot from port `8001/version`)_
- `v1.2.0` `/version` screenshot: _(optional: add browser screenshot from port `8002/version`)_

### Rollback plan

**When we roll back:** Roll back immediately if any of the following occur after deploying `v1.2.0`:
- `GET /health` stops responding or returns an error.
- `docker logs notes-app` shows repeated crashes or serious application errors.
- Users cannot add, list, or read notes via `/api/notes`.
- The new release breaks core functionality.

**Who decides:** The person on duty rolls back first to restore service, then notifies the team afterwards.

**The commands:** Assuming `v1.2.0` is running as container `notes-app` on port `8000`:

```bash
docker pull ghcr.io/mraadrsh45/workora-devops-task:v1.1.0
docker stop notes-app
docker rm notes-app
docker run -d --init --name notes-app -p 8000:8000 ghcr.io/mraadrsh45/workora-devops-task:v1.1.0
```

Never use `latest` during a rollback — during a broken `v1.2.0` rollout, `latest` still points at `v1.2.0`. Always roll back to an exact version tag (or immutable digest):

- `v1.1.0` immutable digest: `ghcr.io/mraadrsh45/workora-devops-task@sha256:1b3f67ea5a97ba78d7e0167b0e65ea5e775b789f1620bbc103076adf428eeab2`

**How we check it worked:**
- Open `http://localhost:8000/version` and confirm it returns `{"version":"v1.1.0"}`.
- Open `http://localhost:8000/health` and confirm it returns `{"status":"ok", ...}`.

**What happens next:**
- Do **not** move, delete, or overwrite existing version tags (`v1.1.0`, `v1.2.0`). Every published tag must permanently refer to the same image.
- Diagnose and revert or fix the faulty change through a pull request into `main`, wait for CI to pass, and publish a new patch release (for example, `v1.2.1`).

**Rehearsal:** Executed in GitHub Codespaces (`verbose-engine-wrr6qxx5j5xgf94gw`) on `2026-12-31`:

```text
before rollback: {"version":"v1.2.0"}
v1.1.0: Pulling from mraadrsh45/workora-devops-task
Digest: sha256:1b3f67ea5a97ba78d7e0167b0e65ea5e775b789f1620bbc103076adf428eeab2
Status: Image is up to date for ghcr.io/mraadrsh45/workora-devops-task:v1.1.0
after rollback version: {"version":"v1.1.0"}
after rollback health: {"redis":"not configured","status":"ok"}
rollback_duration_ms=2292
```

- Measured rollback duration: **`2.292 seconds`** (`2292 ms`) with the `v1.1.0` image cached locally.
- Post-rollback container cleaned up (`docker stop notes-app && docker rm notes-app`).
- Post-rollback `/version` screenshot: _(optional: add browser screenshot of `v1.1.0`)_

---

## Run it on Kubernetes

The files in `k8s/` run the notes app on Kubernetes: three pods from the public GHCR image
`ghcr.io/mraadrsh45/workora-devops-task:v1.1.0` behind one `ClusterIP` Service, with readiness
and liveness probes on `/health:8000`. The Kubernetes environment used was **GitHub Codespaces**
with **minikube v1.39.0** (Kubernetes **v1.37.0**, Docker driver).

> **Note:** `k8s/deployment.yaml` stays at `replicas: 3` and image tag `v1.1.0` (never `latest`).
> The temporary scale-to-5, rolling update to `v1.2.0`, and rollback to `v1.1.0` were performed
> live with `kubectl` and recorded below.

### Kubernetes in plain words

| Concept | What it means, in my own words |
|---|---|
| Cluster | A group of machines (nodes) that Kubernetes manages together as one system. Here it is a single-node minikube cluster. |
| Pod | The smallest unit Kubernetes runs: one or more containers sharing a network address and lifecycle. |
| Deployment | A declaration of the desired state for identical pods (image, count, probes, resources) and how updates should roll out. |
| ReplicaSet | The controller a Deployment creates behind the scenes to keep the exact requested number of pods running. |
| Label and selector | A label is a key/value tag on a pod (`app=notes-app`); a selector finds matching pods so Deployments and Services manage the right ones. |
| Service | A single stable internal IP and DNS name (`notes-app`) that spreads requests across the ready pods matching its selector. |
| Readiness probe | A check (`/health` on port `8000` every `5s`) that controls whether a pod receives traffic from the Service. |
| Liveness probe | A check (`/health` on port `8000` every `10s`, after a `5s` initial delay, `failureThreshold: 3`) that tells Kubernetes to restart a stuck container. |
| Rolling update | Replacing pods with a new image version gradually, waiting for new pods to pass readiness before removing old ones. |
| Rollback | Returning a Deployment to a previous revision (`kubectl rollout undo`) when an update needs to be reverted. |

### Cluster setup and validation

```text
$ minikube start
* minikube v1.39.0 on Ubuntu 24.04 (docker/amd64)
* Done! kubectl is now configured to use "minikube" cluster and "default" namespace by default

$ kubectl cluster-info
Kubernetes control plane is running at https://192.168.49.2:8443
CoreDNS is running at https://192.168.49.2:8443/api/v1/namespaces/kube-system/services/kube-dns:dns/proxy

$ kubectl get nodes
NAME       STATUS   ROLES           AGE   VERSION
minikube   Ready    control-plane   11h   v1.37.0

$ kubectl apply --dry-run=client -f k8s/
deployment.apps/notes-app created (dry run)
service/notes-app created (dry run)
```

### Deploy and open the app

```text
$ kubectl apply -f k8s/
deployment.apps/notes-app created
service/notes-app created

$ kubectl rollout status deployment/notes-app
deployment "notes-app" successfully rolled out

$ kubectl get deployments
NAME        READY   UP-TO-DATE   AVAILABLE   AGE
notes-app   3/3     3            3           18s

$ kubectl get pods -o wide
NAME                        READY   STATUS    RESTARTS   AGE   IP           NODE       NOMINATED NODE   READINESS GATES
notes-app-8897fb7f5-769wg   1/1     Running   0          18s   10.244.0.5   minikube   <none>           <none>
notes-app-8897fb7f5-npgs2   1/1     Running   0          18s   10.244.0.4   minikube   <none>           <none>
notes-app-8897fb7f5-x7mb9   1/1     Running   0          18s   10.244.0.3   minikube   <none>           <none>

$ kubectl get service notes-app
NAME        TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)   AGE
notes-app   ClusterIP   10.109.218.149   <none>        80/TCP    19s
```

Port-forwarding through the Service (`kubectl port-forward service/notes-app 8080:80`):

```text
$ curl http://localhost:8080/version
{"version":"v1.1.0"}

$ curl http://localhost:8080/health
{"redis":"not configured","status":"ok"}
```

Home page and notes CRUD were also verified (`POST /api/notes` created note `1`, `GET /api/notes` returned `[{"created":"2027-01-02T05:49:39+00:00","id":1,"text":"k8s test"}]`, and `DELETE /api/notes/1` returned HTTP `204`).

### Scale and self-healing

```text
$ kubectl scale deployment notes-app --replicas=5
deployment.apps/notes-app scaled

$ kubectl get deployments
NAME        READY   UP-TO-DATE   AVAILABLE   AGE
notes-app   5/5     5            5           32s

$ kubectl get pods
NAME                        READY   STATUS    RESTARTS   AGE
notes-app-8897fb7f5-48wqz   1/1     Running   0          7s
notes-app-8897fb7f5-769wg   1/1     Running   0          31s
notes-app-8897fb7f5-npgs2   1/1     Running   0          31s
notes-app-8897fb7f5-q9kbf   1/1     Running   0          7s
notes-app-8897fb7f5-x7mb9   1/1     Running   0          31s
```

Deleting one real pod (`notes-app-8897fb7f5-48wqz`):

```text
$ kubectl delete pod notes-app-8897fb7f5-48wqz --wait=false
pod "notes-app-8897fb7f5-48wqz" deleted from default namespace

$ kubectl get pods
NAME                        READY   STATUS        RESTARTS   AGE
notes-app-8897fb7f5-48wqz   1/1     Terminating   0          9s
notes-app-8897fb7f5-769wg   1/1     Running       0          33s
notes-app-8897fb7f5-npgs2   1/1     Running       0          33s
notes-app-8897fb7f5-q9kbf   1/1     Running       0          9s
notes-app-8897fb7f5-x7mb9   1/1     Running       0          33s
notes-app-8897fb7f5-zmb69   0/1     Running       0          2s

# After replacement passed readiness:
notes-app-8897fb7f5-zmb69   1/1     Running       0          11s
NAME        READY   UP-TO-DATE   AVAILABLE   AGE
notes-app   5/5     5            5           43s
```

The ReplicaSet immediately detected that only 4 non-terminating pods remained and created replacement pod `notes-app-8897fb7f5-zmb69`. After the demonstration, `kubectl apply -f k8s/` restored the cluster to `3/3` ready replicas.

### Rolling update and rollback

`watcher.yaml` (in the repository root, using `busybox:1.37`) polled `http://notes-app/version` every second and showed `{"version":"v1.1.0"}` before the update.

```text
$ kubectl apply -f watcher.yaml
pod/watcher created

$ kubectl set image deployment/notes-app notes-app=ghcr.io/mraadrsh45/workora-devops-task:v1.2.0
deployment.apps/notes-app image updated

$ kubectl annotate deployment/notes-app kubernetes.io/change-cause="Update to v1.2.0" --overwrite
deployment.apps/notes-app annotated

$ kubectl rollout status deployment/notes-app
deployment "notes-app" successfully rolled out

$ kubectl get replicasets
NAME                  DESIRED   CURRENT   READY   AGE
notes-app-8897fb7f5   0         0         0       80s
notes-app-b79fcb646   3         3         3       23s

$ kubectl logs watcher --tail=30
{"version":"v1.1.0"}
{"version":"v1.1.0"}
{"version":"v1.2.0"}
{"version":"v1.1.0"}
{"version":"v1.2.0"}
{"version":"v1.2.0"}
```

Rollout history and rollback to `v1.1.0`:

```text
$ kubectl rollout history deployment/notes-app
deployment.apps/notes-app
REVISION  CHANGE-CAUSE
1         Initial deployment v1.1.0
2         Update to v1.2.0

$ kubectl rollout undo deployment/notes-app
deployment.apps/notes-app rolled back

$ kubectl rollout status deployment/notes-app
deployment "notes-app" successfully rolled out

$ kubectl rollout history deployment/notes-app
deployment.apps/notes-app
REVISION  CHANGE-CAUSE
2         Update to v1.2.0
3         Initial deployment v1.1.0

$ curl http://localhost:8080/version
{"version":"v1.1.0"}

$ curl http://localhost:8080/health
{"redis":"not configured","status":"ok"}
```

Watcher logs showed responses returning from `{"version":"v1.2.0"}` back to `{"version":"v1.1.0"}` with no errors in between. The watcher pod was then removed with `kubectl delete pod watcher --now`.

### Local checks

- `pytest`: `17 passed in 1.45s`
- `flake8`: passed with no issues
- `kubectl apply --dry-run=client -f k8s/`: valid

### What this task taught me

The readiness probe kept traffic away from newly started pods until `/health` responded on port `8000`, so the rolling update from `v1.1.0` to `v1.2.0` and the rollback back to `v1.1.0` both completed while the watcher kept receiving valid responses from the Service. Keeping `replicas: 3` and explicit version tags in Git ensured the cluster stayed reproducible and easy to audit.

### Screenshots

Genuine browser/terminal screenshots were not captured automatically in this headless Codespace SSH session; attach screenshots manually if required by your reviewer:

- [ ] Three pods running and Service details
- [ ] `/version` showing `v1.1.0` before update
- [ ] Five pods after scaling
- [ ] Deleted pod and replacement pod
- [ ] Rolling update to `v1.2.0` and watcher logs
- [ ] Rollout history and final `/version` showing `v1.1.0` after rollback

---

## Infrastructure as code with Terraform

### What infrastructure as code means

Infrastructure as code (IaC) means describing the networks, images, containers, and other resources an application needs in version-controlled configuration files instead of creating them manually with CLI commands. Terraform reads these `.tf` files through a provider plugin (here `kreuzwerker/docker` `~> 4.7`), compares the desired configuration to what currently exists in its state file, shows a preview (`terraform plan`), and creates, replaces, or destroys resources (`terraform apply` / `terraform destroy`) so reality matches the code. Because the configuration lives in Git, infrastructure changes go through Pull Requests with peer review and automated CI checks just like application code.

### Key Terraform terms

| Term | What it means |
|:-----|:--------------|
| Provider | A plugin that lets Terraform talk to a platform or service (here `kreuzwerker/docker` for Docker). |
| Resource | A single infrastructure object managed by Terraform (for example `docker_network.notes` or `docker_container.app`). |
| Variable | A configurable input parameter with a type, description, default value, and optional validation rules. |
| Output | A value printed after `terraform apply` (and shown with `terraform output`), such as the running image and app URL. |
| Plan | A dry-run preview of every create, update, replace, or destroy action Terraform would perform. |
| Apply | Executes the approved plan after explicit `yes` confirmation. |
| State | Terraform's JSON record (`terraform.tfstate`) mapping resource blocks to real Docker objects. |
| Lock file | `.terraform.lock.hcl`, which pins the exact provider version and checksums so everyone uses the same provider. |

### My files

| File | What it holds |
|:-----|:--------------|
| `terraform/main.tf` | Provider config (`kreuzwerker/docker` `~> 4.7`), `notes-tf` Docker network, `redis:8-alpine` and `ghcr.io/mraadrsh45/workora-devops-task:v1.2.0` images (`keep_locally = true`), `notes-redis-tf` container, and `notes-app-tf` container wired to `REDIS_URL=redis://${docker_container.redis.name}:6379/0` on port `var.app_port:8000`. |
| `terraform/variables.tf` | Alphabetically ordered input variables: `app_image` (`ghcr.io/mraadrsh45/workora-devops-task`), `app_port` (number, default `8080`, validated `1024–65535`), and `app_tag` (`v1.2.0`). |
| `terraform/outputs.tf` | Outputs `app_image` (`docker_image.app.name`) and `app_url` (`http://localhost:${var.app_port}/version`). |
| `terraform/.terraform.lock.hcl` | Exact locked provider version and hashes generated by `terraform init` (committed to Git). |
| `.gitignore` | Ignores `.terraform/`, `*.tfstate`, `*.tfstate.*`, `.terraform.tfstate.lock.info`, `crash.log`, `crash.*.log`, `*.tfvars`, and `*.tfvars.json`. |

### Init, format, and validate

Verified in GitHub Codespaces (`verbose-engine-wrr6qxx5j5xgf94gw`) with **Terraform `v1.17.3`** (`linux_amd64`), **`kreuzwerker/docker v4.7.0`**, and **Docker `29.9.2-2`**:

```text
$ terraform init
Initializing the backend...
Initializing provider plugins...
- Finding kreuzwerker/docker versions matching "~> 4.7"...
- Installing kreuzwerker/docker v4.7.0...
Terraform has created a lock file .terraform.lock.hcl to record the provider selections it made above.
Terraform has been successfully initialized!

$ terraform fmt -check
(no changes needed)

$ terraform validate
Success! The configuration is valid.
```

### Plan and apply

```text
$ terraform plan
Plan: 5 to add, 0 to change, 0 to destroy.

Changes to Outputs:
  + app_image = "ghcr.io/mraadrsh45/workora-devops-task:v1.2.0"
  + app_url   = "http://localhost:8080/version"
```

```text
$ terraform apply
docker_network.notes: Creation complete after 2s [id=5f804372827abd5e2db07d0f228e9d7c0830a22a3647a5c65f72ed59dce9ea43]
docker_image.app: Creation complete after 0s [id=sha256:614d39274778cc6a170a1bbdc20b7952f78bc23db1b358f043f4e6a422e38866ghcr.io/mraadrsh45/workora-devops-task:v1.2.0]
docker_image.redis: Creation complete after 5s [id=sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2redis:8-alpine]
docker_container.redis: Creation complete after 5s [id=75ccde7c813ff7da30ffd880d9811aad1948500350360d6c9c8cbed1b18bd1b6]
docker_container.app: Creation complete after 0s [id=c8de61b1ab23db771e1467a0cd71a4b3f117d19a014686b63776725927370f51]

Apply complete! Resources: 5 added, 0 changed, 0 destroyed.

Outputs:

app_image = "ghcr.io/mraadrsh45/workora-devops-task:v1.2.0"
app_url = "http://localhost:8080/version"
```

Verified endpoints and managed resources on port `8080`:

```text
$ curl -s http://localhost:8080/version
{"version":"v1.2.0"}

$ curl -s http://localhost:8080/health
{"redis":"connected","status":"ok"}

$ curl -s http://localhost:8080/visits   # called 3 times
{"storage":"redis","visits":1}
{"storage":"redis","visits":2}
{"storage":"redis","visits":3}

$ terraform output
app_image = "ghcr.io/mraadrsh45/workora-devops-task:v1.2.0"
app_url = "http://localhost:8080/version"

$ terraform state list
docker_container.app
docker_container.redis
docker_image.app
docker_image.redis
docker_network.notes

$ docker ps
CONTAINER ID   IMAGE          COMMAND                  CREATED         STATUS         PORTS                    NAMES
c8de61b1ab23   614d39274778   "python app.py"          4 minutes ago   Up 4 minutes   0.0.0.0:8080->8000/tcp   notes-app-tf
75ccde7c813f   7c001f908c1f   "docker-entrypoint.s…"   4 minutes ago   Up 4 minutes   6379/tcp                 notes-redis-tf
```

> Browser screenshots were not captured automatically in the headless Codespaces SSH session; attach screenshots manually if required by your reviewer.

### Changing the port

Changing `app_port` in `terraform/variables.tf` from `8080` to `8081` causes Terraform to **replace** (`-/+`) only `docker_container.app`, while `docker_network.notes`, both `docker_image` resources, and `docker_container.redis` remain unchanged. Docker does not allow updating a container's published host port in place, so Terraform removes the old app container and creates a new one with the same name mapped to port `8081`. Because the visit counter is stored in Redis (`notes-redis-tf`), which is untouched, visits continue from `3` to `4`.

```text
$ terraform plan
  # docker_container.app must be replaced
-/+ resource "docker_container" "app" {
      ...
      ~ ports {
          ~ external = 8080 -> 8081 # forces replacement
            # (3 unchanged attributes hidden)
        }
    }

Plan: 1 to add, 0 to change, 1 to destroy.

Changes to Outputs:
  ~ app_url   = "http://localhost:8080/version" -> "http://localhost:8081/version"
```

```text
$ terraform apply
docker_container.app: Destroying... [id=c8de61b1ab23db771e1467a0cd71a4b3f117d19a014686b63776725927370f51]
docker_container.app: Destruction complete after 0s
docker_container.app: Creating...
docker_container.app: Creation complete after 1s [id=7825bc7974b3927f82e9baccaa3b4566d8e0a90f08bd3c0b2d1ec8c6efde833c]

Apply complete! Resources: 1 added, 0 changed, 1 destroyed.

Outputs:

app_image = "ghcr.io/mraadrsh45/workora-devops-task:v1.2.0"
app_url = "http://localhost:8081/version"

$ curl -s http://localhost:8081/version
{"version":"v1.2.0"}

$ curl -s http://localhost:8081/health
{"redis":"connected","status":"ok"}

$ curl -s http://localhost:8081/visits
{"storage":"redis","visits":4}
```

### Variable validation

```text
$ terraform plan -var app_port=80800
Error: Invalid value for variable

  on variables.tf line 9:
   9: variable "app_port" {
    ├────────────────
    │ var.app_port is 80800

Choose a port from 1024 to 65535.

This was checked by the validation rule at variables.tf:14,3-13.
```

### State inspection and destroy

```text
$ terraform state show docker_container.app
# id     = "7825bc7974b3927f82e9baccaa3b4566d8e0a90f08bd3c0b2d1ec8c6efde833c"
# name   = "notes-app-tf"
# image  = "sha256:614d39274778cc6a170a1bbdc20b7952f78bc23db1b358f043f4e6a422e38866"
# env    = ["REDIS_URL=redis://notes-redis-tf:6379/0"]
# ports  = { external = 8081, internal = 8000, ip = "0.0.0.0", protocol = "tcp" }
# network_name = "notes-tf"

$ terraform destroy
Plan: 0 to add, 0 to change, 5 to destroy.
Destroy complete! Resources: 5 destroyed.

$ docker ps
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
```

Both `ghcr.io/mraadrsh45/workora-devops-task:v1.2.0` and `redis:8-alpine` remained cached locally because `keep_locally = true`.

### Local checks

- `terraform fmt -check`: passed
- `terraform validate`: `Success! The configuration is valid.`
- `python -m pytest`: `17 passed in 0.28s`
- `flake8`: passed with no issues
- `git check-ignore -v terraform/terraform.tfstate`: ignored by `.gitignore:12:*.tfstate`

### The state file

- **What `terraform.tfstate` holds and how Terraform uses it:** It is a JSON file next to the `.tf` files that records every managed resource's real ID, attributes, and metadata (container ID, image, `REDIS_URL`, ports, network). Terraform uses it to know which real Docker objects correspond to each resource block in code and to compute accurate plans. Never edit it by hand.
- **Why it is not in this repository:** State files can contain sensitive values (passwords, tokens, API keys) in plain text, and Git does not provide state locking—concurrent applies from two clones could overwrite and corrupt state.
- **Where a team keeps it instead:** A shared remote backend (such as HCP Terraform or cloud object storage with state locking and restricted access).

### Docker Compose vs Terraform

| Point | Docker Compose (Task 3) | Terraform (Task 6) |
|:------|:------------------------|:-------------------|
| What it manages | Containers, networks, and volumes for one app on one Docker host | Anything a provider supports: Docker, cloud VMs, networks, DNS, GitHub, and more |
| When a file changes | `docker compose up` stops and recreates what changed | `terraform plan` previews the exact diff first; `terraform apply` waits for `yes` |
| Start order | Explicit `depends_on` (can wait for health checks) | Inferred from resource references (e.g. `REDIS_URL` referencing `docker_container.redis.name`) |
| Best suited for | Running an app and its services locally during development | Provisioning and updating infrastructure in repeatable, reviewed Pull Requests |
