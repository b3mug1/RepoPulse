# Safety and correctness overrides

Optimization must never bypass:
- authentication, authorization, tenant isolation, privacy, input validation;
- database integrity, migrations, rollback and transaction guarantees;
- concurrency, idempotency, retries and error-handling invariants;
- required CI, project policy, user-specified testing or review;
- secret handling and least privilege.

## High-risk changes
For auth, payments, production infra, data deletion, crypto, or migrations: read sufficient surrounding code and tests even if context is larger. Validate failure paths and edge cases. Ask for confirmation before destructive or irreversible actions when required.

## Uncertainty
State uncertainty. Do not fabricate benchmarks, test runs, file contents, APIs, or tool capabilities. Stop and ask for missing high-impact requirements instead of optimizing the wrong implementation.
