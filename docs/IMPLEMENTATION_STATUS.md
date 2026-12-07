# Implementation and verification status

The private demo uses 2,000 image-backed listings with simulated INR offers.
The [demo runbook](DEMO_RUNBOOK.md) covers setup and the separate nine-product fallback.
The [merchant SDK](MERCHANT_SDK.md) is verified against a disposable reference merchant.

## Latest application verification

| Check | Result at `f994dde` |
| --- | --- |
| GitHub Actions | [Verify VoiceCart passed](https://github.com/LakshayKapur06/VoiceCart/actions/runs/47561574452). |
| Local automated suites | 264 Python tests from source and the installed wheel. 19 Chromium tests and five SDK tests. |
| Structured expanded demo | Three reviewed synthetic lamp searches produced the expected second-item receipt, with one cart effect after replay. |
| General local intent | The same descriptive query exceeded a 40-second test budget twice after transcript review. |
| Mixed local workload | Eight concurrent synthetic sessions passed, including stale-offer rejection after publication. |

For stage timings, test scope and audited changes, see the
[remediation ledger](audit/IMPLEMENTATION_AUDIT.md#remediation-status-for-the-private-demo)
and [follow-up results](audit/IMPLEMENTATION_AUDIT.md#follow-up-on-demo-and-release-checks).
The professor demo exposed the original list-confirmation and numbered-add failures.
The focused post-fix physical-device retest and NVDA acceptance remain open.
External merchant and public deployment acceptance are later milestones.
See the [implementation plan](../IMPLEMENTATION_PLAN.md).

Selected [dated evidence](evidence/README.md) supports historical comparisons.
