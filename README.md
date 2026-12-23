# Grantdesk – Web Application Security Lab

[![Grantdesk checks](https://github.com/tushar4820/grantdesk-appsec-lab/actions/workflows/checks.yml/badge.svg)](https://github.com/tushar4820/grantdesk-appsec-lab/actions/workflows/checks.yml)

Grantdesk is a local access request app built with Python, FastAPI and SQLite. Employees request access to a resource, and a reviewer records a decision. Reviewers need a second person to decide their own requests. All accounts are fictional.

**What happens if someone asks twice?** The first version let an employee request the same resource again after approval. That could leave reviewers with conflicting decisions. The server now checks for both pending requests and existing approvals before saving a new request. A decline or cancellation still lets the employee try again.

[Before and after](docs/remediation.md) · [Verification report (PDF)](docs/Grantdesk-Verification.pdf) · [Regression tests](tests/) · [CI runs](https://github.com/tushar4820/grantdesk-appsec-lab/actions/workflows/checks.yml)

![Reviewer inbox with a pending request and a decision form](docs/reviewer.png)

## What the tests cover

The [recorded local run](docs/verified.xml) passed all 31 tests. The badge above shows the latest GitHub Actions result.

| Question | Tests |
| --- | --- |
| Who can see, cancel or decide a request? | [Roles and ownership](tests/test_roles.py) |
| Can two reviewers record different outcomes for the same request? | [Request history and concurrent decisions](tests/test_history.py) |
| What happens when a session expires or a user signs out? | [Sessions](tests/test_sessions.py) |
| What happens to incomplete forms and stale browser tabs? | [Form validation](tests/test_forms.py) |

## Run locally

Use Python 3.12. Open a terminal in the folder that contains `run.py`. The first install needs an internet connection.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe run.py
```

**Linux or macOS**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python run.py
```

Open [127.0.0.1:8000](http://127.0.0.1:8000). The terminal prints four temporary demo passwords. Choose the matching name in the browser. Keep the terminal open. Press Ctrl+C to stop.

The program seeds five fictional requests on the first launch. Requests persist in `data/lab.sqlite3`. Every restart rotates demo passwords and ends all sessions. For a fresh demo, stop the process and move the database to a backup location. The next run creates a new one.

### Try the workflow on a fresh database

1. Sign in as **Asha Roy** and choose **New request**. Select **Design library**, enter “Review the new sign-in components” and submit. Note the request number.
2. Sign out and sign in as **Mira Shah**. Open **Mine** to see her own staging request. She can cancel it, but only a different reviewer can decide it.
3. Select **Pending** and open Asha’s new request. Add a note and choose **Approve**.
4. Sign back in as **Asha**. Read the decision and its timestamp. Open **New request** again. Design library now shows “approved” and cannot be selected.
5. Sign in as **Kabir Das**. His history is separate. His example design request was declined, so he can request that resource again.

Use a private browser window for a second account if you want both views open. Tabs in the same browser profile share a session. Use **Refresh** to pick up another person's changes.

## Run the regression suite

Run in a second terminal from the project folder. Each test uses a temporary database. The demo requests are separate.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=artifacts/results.xml
```

```bash
.venv/bin/python -m pytest -q --junitxml=artifacts/results.xml
```

## Continuous integration

The [workflow](.github/workflows/checks.yml) runs on pushes and pull requests. Open [Grantdesk checks](https://github.com/tushar4820/grantdesk-appsec-lab/actions/workflows/checks.yml) and choose a run to see the test totals. The run saves the JUnit XML as `regression-results` and checks that the Docker image builds after the tests pass. The image stays on the temporary runner. Nothing is deployed.

### Optional Docker run

```bash
docker build -t grantdesk .
docker run --rm -p 127.0.0.1:8000:8000 -v grantdesk-data:/opt/grantdesk/data grantdesk
```

Use one process per database. The named Docker volume has its own history. The local run and Docker use the same port, so stop one before starting the other.

## How it works

```mermaid
flowchart TD
    UI["Browser"] --> API["FastAPI routes"]
    API --> Auth["Session lookup"]
    Auth --> Policy["Role and ownership checks"]
    Policy --> Records["SQLite requests and outcomes"]
    API --> Forms["Form validation"]
    Forms --> Policy
    Tests["Pytest"] --> API
```

| File | Responsibility |
| --- | --- |
| [run.py](run.py) | Generate per-run demo passwords and start one local server |
| [app/main.py](app/main.py) | Validate forms, handle sessions and expose the request workflow |
| [app/sessions.py](app/sessions.py) | Verify Argon2 password hashes and manage 30-minute sessions |
| [app/access.py](app/access.py) | Enforce ownership, reviewer permissions and final decisions |
| [app/static/desk.js](app/static/desk.js) | Display the queue, account filters and activity |
| [tests/](tests/) | Exercise permissions, history, sessions and data validation |

An employee sees only their own requests. Reviewers see the full queue. Ownership comes from the server session. The browser sends a viewer name only to detect stale forms across tabs. It cannot assign an owner or grant a role. Browser writes require a custom header and an origin check when the browser supplies an origin. The application permits only localhost and 127.0.0.1 as host names.

The request remains in its original row. One separate outcome row records who decided, when and why. SQLite serializes competing writes. The outcome's primary key is the request ID, so a second reviewer cannot overwrite a decision. The application records approvals locally and has no connection to a real identity provider.

## Scope

This is a single-machine teaching app with synthetic identities. Anyone who can read the launch terminal can use the demo accounts. Use fictional information. The browser runs over local HTTP. Public hosting, account enrolment, access expiry, revocation and actual permission provisioning are outside this exercise.

The interface bundles Inter under its [SIL Open Font License](app/static/OFL.txt).
