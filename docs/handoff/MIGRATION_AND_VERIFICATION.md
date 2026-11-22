# Migration notes and verification

Prepared 22 November 2026. Application source: the previously delivered
`kakiorder-mobile-first.zip`. Original source provenance is retained under
`docs/qa/handoff/source-comparison.json` and in the parent reference directory.

## What changed for this handoff

Added Claude Code context/prompt files, handoff documents, fresh verification reports
and `pytest.ini`. Existing application runtime and UI files were not changed.
Original releases remain unmodified in `reference/original-releases/`.

The original release's `MANIFEST.sha256` is preserved as
`docs/handoff/original-release-MANIFEST.sha256`; the project's manifest is regenerated
to include handoff additions. The outer bundle also has a complete checksum list.
These manifests detect changes; they are not an independent signature.

## Why pytest.ini was added

On a clean extraction, `python -m pytest -q` accidentally collected
`scripts/mobile_layout_test.py`, whose top-level code starts a browser and loads
`../kakiorder-demo.html`. The command failed when that generated sibling file did
not exist. It also coupled basic backend testing to optional Playwright setup.

The added configuration sets `testpaths = tests` and `python_files = test_*.py`.
The browser checks remain available through their explicit documented commands.
No backend assertion, frontend logic or payment behaviour was altered.

## Fresh verification in the handoff environment

| Check | Observed result |
| --- | --- |
| `python -m pytest -q` | 28 passed |
| `python scripts/make_demo.py` | Generated standalone mobile-first HTML |
| `python scripts/ui_regression.py` | 13 interaction scenarios passed; zero observed JS errors |
| `python scripts/mobile_layout_test.py` | 80 screen/width combinations plus dialog/height/touch checks passed; zero observed JS errors |
| `python scripts/ui_api_smoke.py` | 25 real FastAPI calls through the in-process bridge passed; zero observed JS errors |
| Original release file comparison | All 53 original files identical before refreshing the manifest |

Actual logs and JSON reports are in `docs/qa/handoff/`. Environment: Python 3.13.5,
Playwright 1.57.0, system Chromium, Linux. See `environment.json` for exact details.
This does not establish a fresh physical-Mac, Safari, iOS or Android test.
No live payment, refund, provider webhook, public hosting, Docker build, load test,
security audit or legal-compliance certification was performed for this handoff.

## Preserve data from a previous installation

The delivered ZIP contains no real business database, private uploads, credentials,
accounts, customer details, or earlier Git history. Data you created on your Mac
remains there. Moving only the source ZIP does not transfer it.

Stop the previous server. Back up the complete old `data/` directory, including
hidden `.secret`, database/WAL files and the `uploads/` and `receipts/` subfolders.
Use a consistent stopped backup or a proper SQLite-aware backup procedure; do not
copy just the main database while a process is writing to it. Keep the backup private.

After verifying the new source with separate synthetic data, either carefully copy
the complete data directory to the new location, or point the server to its original
absolute location. For example, with a verified real path:

```sh
export KAKIORDER_DATA="/absolute/path/to/existing/kakiorder/data"
python run.py
```

Do not start with `--demo` on the real data directory. Do not run old and new server
processes against it simultaneously. Do not regenerate `.secret`: existing private
receipt tokens depend on it. This packaging handoff changes no database schema.
Future schema changes need explicit migrations, backup and rollback planning.

## Configuration and deployment caveats

`run.py` does not load `.env` automatically. Use explicit shell/service environment
configuration or the documented Docker environment mechanism. Do not copy the
example `/app/data` path blindly into a local Mac configuration.

Localhost links only work on their own machine. Same-Wi-Fi previews need the Mac's
local IP and sample data; they are not public HTTPS deployments. Real customer use
requires the work in `docs/DEPLOYMENT.md`, an approved merchant QR/provider, an
appropriate public URL and operational ownership.

## Starting source control

Inspect whether a Git repository already exists. Preserve its history and unrelated
changes. For a new repository, establish a reviewed baseline with the owner's
approval. Before any commit or push, verify `.gitignore` coverage and exclude data,
secrets, virtual environments and private customer/payment evidence. No remote is
configured by this handoff, and nothing has been published.

## Schema change: delivery columns (22 November 2026)

The delivery feature adds four columns: `businesses.allow_delivery`, `businesses.delivery_info`,
`orders.fulfilment` and `orders.delivery_address`. `server/core.py` `migrate()` adds them on
startup with `ALTER TABLE ... ADD COLUMN` when missing. It is additive and idempotent: existing
rows keep their values, old orders become `fulfilment='pickup'` with an empty address, and
delivery stays off until a business enables it. A test covers an old-schema database.

Still back up the complete data directory (including `.secret`) before the first start with
this version, as for any upgrade. There is no automatic downgrade: an older release ignores the
new columns, but do not run old and new versions against the same data at the same time.

## Schema change: pre-order deadlines (22 November 2026)

Adds `menu_days.cutoff_days_before` (0-7, default 0) and `businesses.default_cutoff` /
`businesses.default_cutoff_days_before` (default 20:00, 1 day before), through the same additive
`migrate()`. Existing menu dates keep their same-day cutoff. New dates created after upgrading
use the kitchen default, which for existing kitchens also becomes "the day before at 20:00": an
owner who wants same-day ordering should change it in Kitchen & payment settings.

## Schema change: delivery/pickup time window (22 November 2026)

Adds `businesses.service_start` and `businesses.service_end` (defaults 11:00 and 13:00) through the
same additive `migrate()`. Existing kitchens get the default window until they change it.
