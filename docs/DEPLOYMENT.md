# Hosting and production preparation

## Architecture

The FastAPI server serves both the same-origin JSON API and the HTML/CSS/JavaScript client. SQLite and image files live on local persistent disk. The browser needs no external JavaScript, fonts, food-image CDN or QR-generation service. Money is represented as integer sen in storage and API calculations.

Start with one application process on one persistent host behind a TLS reverse proxy. This release has a process-local rate limiter and no schema migration framework. Keep a tested backup before upgrades; do not assume a future release can alter an existing database without migration planning.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `KAKIORDER_DATA` | `data/` in the project | Durable, private database/image directory. |
| `PUBLIC_BASE_URL` | Current request origin | Public origin for customer links and QR codes; use HTTPS with no path prefix. |
| `KAKIORDER_ENV` | Unset / local | Set to `production` for production guards and HSTS. |
| `DEMO_MODE` | `0` | Set to `1` only for a synthetic demonstration server. |
| `TRUSTED_PROXY_IPS` | Empty | Explicit comma-separated proxy IPs trusted by the runner for forwarded client IP/scheme. **Required behind a reverse proxy**: without it every customer appears to share the proxy's IP, so per-IP rate limits apply to all of them together. Production mode logs a startup warning when it is empty. Never trust arbitrary clients. |

A `.env.example` is supplied for reference. The Python runner does **not** automatically read `.env` files. Export these variables in the service manager or pass them with Docker's `--env-file` option.

An example local process behind a same-host HTTPS reverse proxy:

```sh
export KAKIORDER_DATA=/var/lib/kakiorder
export PUBLIC_BASE_URL=https://orders.example.com
export KAKIORDER_ENV=production
export DEMO_MODE=0
export TRUSTED_PROXY_IPS=127.0.0.1
python run.py --host 127.0.0.1 --port 8000
```

Replace the example domain and directory. Provision the data directory for the non-root service user. Configure TLS on the reverse proxy, forward to the local service, preserve the public host, overwrite forwarded headers with trustworthy values and limit upload bodies to 5 MB. The runner trusts no forwarded headers unless `TRUSTED_PROXY_IPS` is set. Only use addresses actually belonging to your proxy, and restrict direct access to the application port. Configure edge rate limiting as well.

Production mode refuses to start without an HTTPS `PUBLIC_BASE_URL` or with demo access enabled. HTTPS configuration enables Secure session cookies; sessions are HttpOnly and SameSite=Lax. Production mode adds HSTS and disables the OpenAPI endpoint. The app does not provision certificates itself.

Serve the app at the root of its domain, not under a URL path prefix. Test ordering links and both types of QR from a real customer phone. An HTTPS domain in a variable does not make the host publicly reachable or configure TLS by itself.

## Optional Docker build

```sh
docker build -t kakiorder .
docker volume create kakiorder-data
docker run --rm --name kakiorder \
  -p 127.0.0.1:8000:8000 \
  -v kakiorder-data:/app/data \
  -e PUBLIC_BASE_URL=https://orders.example.com \
  -e KAKIORDER_ENV=production \
  -e DEMO_MODE=0 \
  kakiorder
```

Use a reverse proxy outside or alongside this container and configure its exact trusted address if forwarded client IPs are needed. A bind-mounted directory must be writable by container UID 10001. The Dockerfile is included as a deployment starting point; an image build and public HTTPS deployment were not performed during implementation.

## Backups and restore

Treat the following as a single private backup set: `kakiorder.sqlite3`, `.secret`, `uploads/` and `receipts/`. The signing secret makes existing private order links valid. Losing it invalidates those links; leaking it weakens receipt access. Protect backups with access controls and encryption and test restoration regularly.

For a simple consistent backup, stop the server, copy the whole data directory including hidden files, then restart. For online backups, use SQLite's backup API and a coordinated snapshot of associated files; copying only a live database file while WAL writes are occurring is not a reliable backup strategy. Maintain copies outside the host. Never place the data directory in the public static directory.

## Security and operational work before broad launch

The implementation includes salted scrypt passwords, hashed session tokens, business-scoped queries, custom-request-header and origin checks, image validation/re-encoding, no-store API responses, a content security policy, integer currency, transactional stock checks, idempotent checkout and a manual-payment audit log. Those safeguards do not constitute an independent penetration test or compliance certification.

Before broad public use, obtain a security review; set up monitoring, safe error reporting, tested backups and incident procedures; assess abuse of guest ordering and account registration; and establish merchant verification and onboarding policies. The current registration endpoint is public. Add email verification, recovery, MFA, role separation, shared rate limiting and bot mitigation as appropriate. Basic IP limits can affect several customers on one shared network, so monitor and tune them responsibly. Limits are set in `RATE_LIMITS` in `server/app.py`: checkout 20/hour, payment claim 20/hour and feedback 40/hour per client IP *per business* (one busy kitchen does not block another; a retried checkout that already created its order is not counted; invalid receipt tokens share one per-IP bucket); sign-in/registration 12 per 15 minutes per IP across the platform; uploads 30/hour per IP per business.

No automatic purge of expired sessions, old uploads, abandoned idempotency records, screenshots or historical personal data is implemented. Establish a retention and deletion procedure and disk-space monitoring. Do not expose owner sessions, private links, screenshots or database contents in logs or third-party analytics.

For multiple replicas, replace process-local limits and local file storage with shared services and use a suitable transactional database. Do not place the SQLite WAL database on an unsupported shared/network filesystem or launch several unrelated app hosts against it. SQLite is a conscious initial-deployment choice, not a promise of unlimited concurrency.

## Payment automation boundary

Real payment processing requires a registered merchant/acquirer relationship. The current QR is an uploaded static merchant image, and confirmation is performed by the owner. There is no direct TNG SDK, OAuth flow, dynamic payment QR, bank poller or authenticated acquirer webhook.

A future gateway integration must verify webhook signatures, tolerate retries/out-of-order messages, check merchant/account/currency/amount, reconcile server-to-server state, enforce unique transaction IDs and implement refunds and dispute handling. Never let a browser callback, screenshot or customer-supplied reference automatically mark an order as paid.

## Testing delivered

The backend regression suite exercises synthetic transactions and file uploads through FastAPI's test client. The browser regression exercises the standalone UI's ordering and owner workflow on desktop and a 390-pixel mobile viewport. These are separate layers: they do not claim a real bank transfer, hosted cross-device test, independent security audit, load test or device-lab coverage.
