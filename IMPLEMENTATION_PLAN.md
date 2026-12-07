# VoiceCart implementation plan

The current scope is the private 2,000-product demo and the disposable reference merchant integration.

## Next engineering work

1. Expand deterministic parsing for common read-only category, attribute and price requests. Use descriptive wording as search text while retaining explicit filters. Ask for clarification when a critical amount or unit is ambiguous. Keep list, offer and receipt checks on cart actions.
2. Use the [intent benchmark](scripts/benchmark_nlu.py) and frozen cases to compare speed and correctness. Include new paraphrases, negation and ambiguous quantities. Report cold and warm runs, provider fallbacks and failed turns. Promote a change only when it preserves critical-field accuracy and action safety.
3. Measure speech to usable transcript, reviewed submission to results, and readback to meaningful audible output separately. The 1.5-second audible-response target remains open. See the [measured baseline](docs/audit/IMPLEMENTATION_AUDIT.md#follow-up-on-demo-and-release-checks).

## Manual acceptance after implementation

Use the [testing guide](docs/TESTING_GUIDE.md#2-rehearse-real-voice-and-cart-behavior) and
[demo runbook](docs/DEMO_RUNBOOK.md). Recheck the professor-demo sequence on the fixed
build, including list confirmation, the numbered add and matching cart readback.
Check transcript review and control announcements with NVDA and the keyboard. Record
outcomes using the [acceptance template](docs/templates/ACCEPTANCE_RESULTS.csv).

## Later release gates

The [audit roadmap](docs/audit/IMPLEMENTATION_AUDIT.md#sprint-roadmap) covers catalogue
scale and public operations. A merchant pilot also needs a
[sandbox acceptance run](docs/MERCHANT_INTEGRATION_SPEC.md#sandbox-acceptance-plan-not-run-externally).
Review [policy facts](docs/POLICY_FACT_SHEET.md) and [distribution decisions](docs/LICENSING_DECISIONS.md)
before public release.
