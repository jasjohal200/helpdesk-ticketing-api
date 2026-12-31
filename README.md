# HelpDesk Ticketing API

> **Project contributors:** Jas Johal (@jasjohal200) and Earlier Contributor (@earlier-contributor). **Original repository:** [earlier-contributor/HelpDeskCloud-App](https://github.com/earlier-contributor/HelpDeskCloud-App).

A support-ticketing web application: an ASP.NET Core (.NET 10) REST API with a
small browser dashboard, backed by PostgreSQL 17. It is packaged as a non-root
Docker container and ships with Helm charts for running on GKE (Google
Kubernetes Engine) behind an HTTPS gateway protected by Google
Identity-Aware Proxy (IAP).

This repository is the application half of a two-part project. The companion
repository, helpdesk-cloud-infrastructure, holds the Terraform that provisions
the cloud foundation (VPC, GKE cluster, private Cloud SQL, IAM, certificates).

## What it does

- Create, list, search, update, and delete support tickets through a dashboard
  and a REST API (`/api/tickets`, `/api/tickets/stats`, `/api/info`).
- Ticket fields are validated in the API (title length, category, priority,
  status) and again by database constraints. SQL is parameterized.
- Separate liveness (`/health/live`) and readiness (`/health/ready`) endpoints,
  so a database outage does not trigger a pod restart loop.
- Rate limiting, browser security headers, and application-side validation of
  the signed IAP identity assertion (signature, issuer, audience, approved
  email) as a second boundary behind the gateway.
- GitHub Actions workflows for CI, protected image publication, GKE delivery,
  and a separately gated database migration.

## Architecture

```text
Browser
  -> HTTPS Gateway (Google-managed certificate, IAP enabled)
  -> internal ClusterIP Service
  -> ASP.NET Core pods (2 replicas, Helm chart in helm/helpdesk)
       + Cloud SQL Auth Proxy sidecar (Workload Identity, no static keys)
  -> private Cloud SQL PostgreSQL 17 (no public IP)
```

Locally, Docker Compose runs the same app image against a local PostgreSQL
container, bound to loopback only. The database connection string comes from
an environment variable locally, or from a mounted secret file on GKE
(Secret Manager via the CSI driver). No secrets are committed; see
`.env.example` for the local-only template.

## Run it locally

Requirements: Docker with Compose. That is the supported local path.

```bash
cp .env.example .env        # then set a unique local password in .env
docker compose up --build -d
docker compose ps
```

Open http://localhost:8081, create a sample ticket, then verify the service
with the smoke-test script added in this adaptation:

```bash
python3 scripts/smoke_test.py --base-url http://localhost:8081
docker compose logs -f app  # follow logs
docker compose down         # stop (add -v to also delete local data)
```

The smoke test checks liveness, readiness, API info, and ticket stats, prints
a pass or fail line per endpoint, and exits non-zero on any failure, so it can
gate a deployment step or a runbook checklist. It uses only the Python
standard library.

A direct .NET run is also possible if you have the .NET 10 SDK and a local
PostgreSQL: set `ConnectionStrings__Default` and run
`dotnet run --project src/HelpDeskCloud --urls http://localhost:8081`.

## Tests and validation

```bash
# Python support-tooling tests (standard library only)
python3 -m unittest tests.test_smoke_test -v

# Existing Python workflow, policy, and chart checks
python3 -m unittest discover -s tests -p 'test_*.py' -v

# .NET security and application checks (needs the .NET 10 SDK)
dotnet run --project tests/HelpDeskCloud.Tests -c Release
```

Honest limits of this adaptation pass: the machine used here has Python 3.12
and Node 24, but no .NET SDK, Helm, or Docker daemon. So the new Python tests
were run and pass here, while the .NET build, the Helm chart rendering, and
the Compose stack were not re-verified in this pass. Some existing Python
chart tests need the `helm` binary and error without it; that is an
environment gap, not a code change. CI (`.github/workflows/app-ci.yml` plus
the lightweight `ci.yml` for the Python tooling) is where those checks run.

## Skills demonstrated

Relevant to application support, production support, cloud support, and junior
DevOps roles:

- Reading and operating a real service: health endpoints, structured logs,
  rate limits, and clear failure modes at startup.
- Incident triage basics: separating "process is alive" from "dependencies
  are ready", and checking stats before digging into logs.
- Containers and Kubernetes delivery: Dockerfile, Compose for local work,
  Helm charts, HPA, RBAC manifests, and gated delivery workflows.
- Cloud security habits: IAP at the edge plus in-app assertion checks,
  Workload Identity instead of static keys, secrets from a secret manager.
- Automation for support work: a dependency-free smoke test with unit tests
  and CI, written to be run by whoever is on call.

## Repository map

- `src/HelpDeskCloud/` - API, data access, IAP middleware, dashboard assets.
- `scripts/smoke_test.py` - endpoint smoke test (added in this adaptation).
- `tests/` - .NET tests plus Python workflow, policy, and chart tests.
- `database/` - local initial schema and migration-client image.
- `helm/helpdesk/`, `helm/https-edge-access/` - app and HTTPS gateway charts.
- `k8s/` - namespace-scoped delivery and migration RBAC manifests.
- `.github/workflows/` - CI and protected delivery pipelines.
- `docs/` - architecture, deployment, operations, rebuild, and demo notes.
  Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md),
  [docs/OPERATIONS.md](docs/OPERATIONS.md), and
  [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Troubleshooting

Common local and deployment failures, with the first checks to run, are in
[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Repository notes

This copy preserves earlier commit history untouched. Changes in this
portfolio copy, as new commits on top:

- This README, rewritten for a support and junior DevOps audience, with honest
  notes on what was and was not verified locally.
- `scripts/smoke_test.py`, its unit tests, and a lightweight CI workflow
  for the Python tooling.
- `docs/TROUBLESHOOTING.md`.
- The `docs/history/` notes (superseded phase write-ups) are removed. They remain
  available in the original repository and in this repo's earlier commits.

The deployed Dev environment described in earlier versions of the README
is not operated from this copy. Workflow
repository guards and signer identities in this copy point at the adapted
repository; configure your own deployment identity (cloud project, Workload
Identity, IAP user, and environment approvals) before enabling any delivery
workflow.
