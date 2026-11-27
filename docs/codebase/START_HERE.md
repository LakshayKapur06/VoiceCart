# Learning VoiceCart

Verified against the working tree based on `2815758`, 17 November 2026. Changes
are not committed. Read these in order:

1. [Project overview](PROJECT_OVERVIEW.md): what this product adds.
2. [Architecture](SYSTEM_ARCHITECTURE.md): components and authority.
3. [Directories](DIRECTORY_STRUCTURE.md): where to make a change.
4. [Dependencies](DEPENDENCY_MAP.md): imports, runtimes and replacement seams.
5. [Data flow](DATA_FLOW.md): inputs, transformations and state.
6. [Feature walkthroughs](FEATURE_WALKTHROUGHS.md): follow actual functions/tests.
7. [Module reference](MODULE_REFERENCE.md): source-derived symbol inventory.

For execution use [Docker setup](../DOCKER_SETUP.md), for remaining acceptance
use [next steps](../../IMPLEMENTATION_PLAN.md), and for measured evidence use
[implementation status](../IMPLEMENTATION_STATUS.md). The consolidated
[audit and performance review](../../VOICECART_FINAL_AUDIT_AND_PLAN.md) preserves
the original defects and historical measurements; its execution banner takes
precedence over its pre-implementation observations.

Attach `PROJECT_OVERVIEW.md`, `SYSTEM_ARCHITECTURE.md`, `DATA_FLOW.md`,
`../MERCHANT_SDK.md` and the README when another project needs integration
context. Add the consolidated audit and implementation status when requesting
resume bullets. Implemented capabilities and future improvements must stay
separate; never copy an old benchmark without its workload and limitations.
