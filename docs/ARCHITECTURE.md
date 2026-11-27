# Architecture

The current [system architecture](codebase/SYSTEM_ARCHITECTURE.md),
[data flows](codebase/DATA_FLOW.md), [dependency map](codebase/DEPENDENCY_MAP.md)
and [feature/test walkthroughs](codebase/FEATURE_WALKTHROUGHS.md) are the maintained
source map. [Merchant contracts](MERCHANT_SDK.md) explain replacement seams.

Keep deterministic eligibility and authoritative cart receipts separate from
model output. PostgreSQL is the reference authority and core state store;
merchant adapters can own product facts and cart effects without local mirroring.
One backend process is the accepted demo topology. Full minimum proofs and some
retrieval paths still scan the catalogue; no universal capacity claim is made.

The consolidated [audit](../VOICECART_FINAL_AUDIT_AND_PLAN.md) preserves the
component review, original findings and performance rationale. Its execution
banner and [current status](IMPLEMENTATION_STATUS.md) distinguish fixed defects
from external acceptance and future scaling work.
