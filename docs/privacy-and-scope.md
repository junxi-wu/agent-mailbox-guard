# Privacy and Scope Statement

This repository is a cleaned-up reference skeleton. It does **not** contain
the private operational system it was derived from. The following categories
were stripped before publication and must never be added back without review:

## Removed categories

- **Local absolute paths and usernames** — no home directory, machine name,
  user account, or fixed install path appears in code or docs. All storage
  locations are injected as parameters.
- **Personal data** — health records, biometric identifiers, contact details,
  and private communications are excluded.
- **Financial and account data** — holdings, balances, subscription tiers,
  credentials, API keys, tokens, tickets and session secrets are excluded.
- **Game or session specifics** — account identifiers, in-game coordinates,
  resource values and private session transcripts are excluded.
- **Internal agent identities** — real internal endpoint names, internal
  routing aliases and private domain labels are replaced with generic
  placeholders (`agent-a`, `supervisor`, `worker`, …).
- **Private decisions and internal logs** — internal ruling notes, live
  message bodies, heartbeat readings, ledger rows and operational alert
  snapshots are not included. Examples in the code are synthetic.

## What is kept

- Generic architecture and design patterns.
- Dependency-free Python skeleton modules with standard-library logic.
- Synthetic examples and documented interfaces.
- License and contribution hygiene files.

## Boundaries for future changes

- Any real path, secret, account number or personal fact must be redacted
  before commit.
- Demo data must remain synthetic; do not copy live records into examples.
- If you extend the skeleton with a storage backend, keep credentials out of
  the repository and load them from the environment at runtime.

## Attribution note

Commits may carry the author's configured git identity by choice; this does
not imply that any private system, account or personal data is published.
