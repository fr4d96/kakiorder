# Prioritised roadmap - proposals, not implemented features

This carries forward the prior research discussion. It is not permission to ship
all features or spend money. Validate priorities with actual small-kitchen operators.

## Phase 0: establish the development baseline

Run the current project and tests; inspect real mobile flows; resolve reproducible
blocking defects; record environment/setup; preserve data; establish a reviewable
Git workflow with the owner's approval. Keep existing phone-first navigation.

Acceptance: an owner can publish a menu, a customer can place an order, the owner
can verify/collect payment and fulfil it, and feedback appears in analytics. Test
real API-backed behaviour, not only demo simulations.

## Phase 1: reliable payments and launch foundations

| Proposal | Why | Minimum acceptance |
| --- | --- | --- |
| Separate payment transaction records | Retries and refunds must not overwrite history | Multiple attempts map safely to one order; money/status history is auditable |
| One approved gateway integration | Reduce manual transaction checking | Authenticated confirmation, idempotency, mismatch/late-payment handling, labelled manual fallback |
| Payment exception view | Surface unresolved money issues | Duplicate/late/mismatched/refund cases have visible resolution status |
| Refund/cancellation workflow | Resolve paid cancellations truthfully | Full/partial amounts, requested/processing/completed/failed states, stock policy |
| Payout reconciliation | Separate paid orders from bank deposits | Gross, fees, refunds and net payout can be reconciled against provider/bank records |
| Recovery/staff/security foundations | Reduce account lockout and shared passwords | Safe reset flow, role-scoped access, named audit records and sensitive-setting protections |
| Hosting/backups/privacy | Avoid silent data loss or unsafe launches | HTTPS, persistence, monitoring, tested restore, privacy/retention operations |

See PAYMENTS.md before designing provider-dependent work. Launch foundations may be
implemented in smaller independent slices. Do not block useful local work on live
credentials, but do not label mocked integration as finished.

## Phase 2: everyday owner convenience

Pickup windows should have configurable preparation time, cutoffs and capacity,
preferably measured in portions as well as orders. Reject over-capacity requests
atomically. A prep list already exists; extend it to selected pickup windows later.

A master dish library needs stable identifiers across menu dates while preserving
historical price/name snapshots. Add recurring menu templates and structured priced
add-ons. Imports/copying/publishing should remain explicit and phone-friendly.

Allow counter/phone orders to draw from the same stock as online orders, with a
recorded source and payment method. Provide ageing-reservation visibility rather
than automatically deleting pending payment claims.

Add owner alerts and customer status messages. Configure a reliable provider,
consent and applicable messaging-template rules before automated WhatsApp messages.
A supplied order phone number is not blanket consent for marketing.

## Phase 3: better business decisions and repeat orders

Separate reserved/confirmed/prepared/collected portions and service/payment/payout
dates. Track offered stock, sell-through, sold-out time and actual leftovers. Show
response counts for feedback; do not infer dislike from missing votes or low sales.

Capture optional ingredient/packaging costs before reporting estimated contribution.
Do not call it net profit without accounting for the relevant overheads.

Later convenience: end-of-day digest, favourites/reorder, bundles, office group
orders, loyalty, labels, ingredient shopping lists and demand forecasting after
clean historical data exist. Delivery and multiple branches are scope expansions.
Tax/e-Invoice obligations are conditional launch requirements for affected merchants,
not something automatically deferred for every business.

## Explicitly avoid as initial priorities

A full framework rewrite, native mobile apps, AI screenshot-based payment approval,
a chatbot, a delivery fleet, speculative demand forecasting, or unapproved central
collection of merchants' funds.

## Measure whether changes help

Observe time spent preparing a menu and checking payments; count missed/duplicate
orders, stock discrepancies, pickup delays and unresolved refunds. These measures
are proposed pilot criteria, not results already demonstrated by this project.
