# Deployment policy facts and unresolved decisions

This is an engineering fact sheet, not legal advice or published legal terms.
Facts checked against the November 17 working tree:

| Topic | Current behavior | Before public use |
|---|---|---|
| Purpose | Shopping discovery and local verified cart; no checkout/payment | Name operator, users and actual merchant relationship |
| Audio | Explicit bounded capture; sent to configured speech service; not normally saved | Explain microphone/cloud processing before recording |
| Text | Pending assistant recovery stores only request and turn IDs in tab storage. SQL stores the request fingerprint and response/context. | Review response content, access, retention and deletion |
| Sessions | Customer/admin signed capabilities; session default 1 hour, max 1 day | Decide account/auth model and cookie policy for actual deployment |
| SQL deletion | Expired sessions and admin sessions are cleaned periodically. Merchant-created reference sessions retain a separate committed receipt for seven days. | Test backup/WAL retention and erasure process. Approve any different merchant retention requirement before public use. |
| Events | Numeric kinds/outcomes/durations, no normal raw query/IP/key logging; 7-day default, configurable 1–30 | Name operator and authorized monitoring destination |
| Cloud | Explicit hybrid profile; fixed Groq/Deepgram HTTPS APIs; file-based keys | Check provider terms, region, retention and permitted data |
| Deepgram | Requests opt out of model improvement (`mip_opt_out=true`) | Verify opt-out pricing/terms and account setting; do not assume zero retention |
| Images | Shopper opt-in to external product images, no-referrer | Confirm source/media rights and disclose external host |
| SEO | Shopper/admin app pages are noindex/nofollow | A separate approved public landing page can have indexed product copy |
| Analytics/cookies | Essential session capability cookies; no added advertising/third-party analytics | Assess actual trackers and applicable consent rules if introduced |
| Rights | Historical dataset provenance preserved; no redistribution clearance invented | Approve source/media/model/runtime/project distribution rights |

Unknowns requiring owner decisions: legal entity/contact, target countries,
customer ages, controller/processor responsibilities, privacy contact, provider
agreements/regions, data subject requests, incident owner, accessibility target,
published terms and actual catalogue freshness SLA. Do not fill these with an
invented entity or claim compliance because the code has no tracker.

For a private demo use labelled test fixtures or an owner-authorized source,
avoid personal data and retain local fallback. Public launch remains gated by
the owner/manual checklist in the implementation plan.
