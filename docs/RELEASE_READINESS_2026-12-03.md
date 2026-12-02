# Bullseye Theory — release readiness checklist

**Snapshot date:** 3 December 2026  
**Release posture:** course-first; manual enrolment; not yet an unconditional all-clear.

## Confirmed by repository/workflow inspection

- Main course site has 11 lesson pages and an 85-day course-access model.
- The public offer is ₹999 and describes manual enrolment; the site does not collect payment or auto-activate access.
- The latest inspected Launch Page Checks (#552), Cloudflare Predeploy Safety Validation (#78), Manual Course Activation Checks (#114), Course Video Pipeline Checks (#33), and Cloudflare production deployment (#320) completed successfully.
- Chart drills and study resources are linked from the student dashboard and protected by the site entitlement gate.
- The video pipeline validates all 11 scripts and creates technical drafts, not owner-approved final recordings.

## Must remain open before calling the course fully launch-ready

- [ ] **Public asset exposure:** the repository is public and contains 16 PDF/PPTX course assets. The Cloudflare Worker does not protect direct GitHub raw URLs or public Git history. Keep this explicitly flagged until private storage migration or a repository visibility decision is made.
- [ ] **Video editorial review:** all 11 videos need human audio, content, visual, subtitle and playback review. Admin approval is required per lesson; CI success is not editorial approval.
- [ ] **Live operational acceptance:** test enquiry submission and manual admin activation with non-customer test accounts; do not read or alter real customer data.
- [ ] **Post-change deployment:** after any production-facing code change, verify Cloudflare deploy and smoke tests.
- [ ] **Payment/customer terms:** confirm the current offer, availability, access duration, and written cancellation/refund terms before separately arranging payment.


- **Supabase migration-history drift:** production records `20261201195333_add_secure_course_lead_capture`, while the current repository source is named `20261202010000_add_secure_course_lead_capture.sql`. Production also records indicator-entitlement versions `20261126102658` and `20261126103054`, while the current main source contains `20261126110000_manual_indicator_entitlements.sql`. Do not run `supabase db push` or deploy indicator migrations until these source/ledger differences are reconciled against a reviewed migration plan. The production `course_leads` table is present with RLS enabled; the admin lead-list RPC is not executable by `anon` and is executable by `authenticated` (the function performs its admin check).

## Explicitly out of scope

- Indicator sales, subscriptions, automatic indicator payments, paid Telegram alerts and indicator deployment.
- Paid APIs or new spending.
- Unlicensed live/recent market data or trading recommendations.
- Publishing unreviewed course videos.

## Owner constraints

- Keep both GitHub repositories public until the owner explicitly changes this instruction.
- Do not delete or rewrite public repository history as a shortcut for asset security.
- Keep the ₹999 course as the sole commercial priority.
