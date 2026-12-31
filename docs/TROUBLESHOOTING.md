# Troubleshooting

First checks for the failures a support engineer is most likely to see.
Start with the smoke test; it tells you which layer is unhappy:

```bash
python3 scripts/smoke_test.py --base-url http://localhost:8081
```

## Smoke test: connection refused on every check

The app is not listening at that address.

- Local Compose: `docker compose ps` - is `app` running, or restarting?
  Then `docker compose logs app` for the startup error.
- Check the port: Compose binds `127.0.0.1:8081` to container port 8080.
  A direct `dotnet run` needs `--urls http://localhost:8081` to match.
- Something else may already own port 8081. Stop it or change the Compose
  port mapping, then point `--base-url` at the new port.

## Liveness passes, readiness fails (HTTP 503)

The process is up but PostgreSQL is not reachable. This split is deliberate:
liveness does not depend on the database, so Kubernetes will not restart-loop
the pod during a database outage.

- Local: `docker compose ps` - is `db` healthy? `docker compose logs db`.
- Check `.env` exists and the password matches what the database volume was
  first initialized with. Changing `POSTGRES_PASSWORD` after first init does
  not change the stored password; either revert it or reset the local volume
  with `docker compose down -v` (this deletes local data).
- On GKE: check the Cloud SQL Auth Proxy sidecar logs and Workload Identity
  binding before touching the app container.

## App exits at startup: "Database connection configuration is missing"

Neither `ConnectionStrings__Default` / `DATABASE_URL` nor the mounted secret
file (`DATABASE_CONNECTION_STRING_FILE`) was provided. Locally, confirm
`.env` was copied from `.env.example`. On GKE, confirm the Secret Manager CSI
mount exists in the pod; the app fails fast rather than starting half-configured.

## App exits at startup: IAP configuration error

If IAP enforcement is enabled, the expected audience and approved email must
both be set. The app refuses to start with a half-configured second security
boundary. Check the Helm values for the environment you deployed; do not
"fix" this by disabling IAP outside local development.

## HTTP 401 or 403 through the HTTPS gateway

- Anonymous requests are denied by IAP at the gateway. Sign in with an
  approved Google account.
- If an approved account is still denied, the app-side assertion check may be
  rejecting it: check app logs for the audience or email mismatch. The fix is
  in the Helm values / IAP backend grant, not in user data.

## HTTP 429 Too Many Requests

The API rate-limits per client IP (120 requests per minute). Wait for the
window to reset. If a health checker or load test is tripping it, that is
expected behavior; do not raise the limit just to make a test pass.

## Ticket create returns HTTP 400

Validation failed. The response body names the field: title must be 4 to 120
characters, description at most 2000, and category, priority, and status must
be one of the allowed values listed in
`src/HelpDeskCloud/Validation/TicketValidation.cs`.

## Existing Python chart tests error with "helm: No such file or directory"

Those tests render Helm charts and need the `helm` binary on PATH. Install
Helm, or run just the dependency-free tests:

```bash
python3 -m unittest tests.test_smoke_test -v
```
