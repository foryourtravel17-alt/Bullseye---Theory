# Bullseye Theory — current product and release policy

**Last aligned: 3 December 2026**

## Current commercial priority

Bullseye Theory is currently focused on one product:

| Product | Price | Access |
|---|---:|---|
| Complete Trading Education Course | ₹999 | 85 days after independently verified enrolment and administrator activation |

The course contains 11 interactive lessons, available study PDFs and selected slide decks, 11 illustrative chart drills with answer reviews, knowledge checks and student progress tracking.

Enrolment is manual. The website does not collect payments, create payment orders, verify transfers or automatically activate access. The administrator must independently confirm the agreed enrolment and then activate the student's 85-day course access. Do not tell customers to transfer money until the administrator has confirmed current availability, exact contents and written cancellation/refund terms.

## Media disclosure

The 11-lesson video pipeline produces technical review drafts only. Draft narration may use local synthetic speech and chart cards are illustrative, synthetic and not live market data. No video is part of the current customer offer until every lesson has passed human audio, content, visual, subtitle, duration and playback review and an administrator has explicitly approved publication. Do not describe the course as including a finished recorded-video library.

## Indicator — on hold

The Bullseye indicator, analyzer, subscriptions, alerts and any indicator payment flow are not part of the current offer. Do not advertise, sell, activate, collect payment for, or deploy new indicator commerce. Keep indicator work parked until course revenue is established and a separate owner decision authorizes a new phase. Historical indicator code and draft migrations are not a launch commitment.

## Budget and data policy

- Zero-cost tools and existing infrastructure only.
- No paid APIs, subscriptions, media services, or additional spending without explicit approval.
- No live/recent exchange data or redistribution unless the applicable provider/exchange rights and compliance requirements have been verified.
- Synthetic examples must be labelled as illustrative and not live market data.
- No profit, accuracy or outcome guarantees; educational content only.

## Security and release blockers

The GitHub repository is intentionally still public at the owner's instruction. The current main branch contains 16 PDF/PPTX course assets. Public GitHub file URLs and repository history are outside the Cloudflare Worker entitlement boundary; a site-side login gate cannot prevent direct retrieval from public GitHub. Treat these files as exposed until the owner chooses a secure private asset-storage/migration plan or changes repository visibility. Do not claim the source assets are confidential while the repository remains public.

The production site has a Cloudflare Worker entitlement gate for protected site routes and checks, but this does not remove copies available from public GitHub. Do not attempt a destructive history rewrite, remove course assets, or change repository visibility without a reviewed migration plan and explicit owner decision.

## Release gates

1. Keep the public course offer truthful: ₹999, 11 lessons, 85-day access, manual enrolment, no website checkout.
2. Verify the enquiry route and admin activation path with test accounts; do not inspect or modify real customer records.
3. Keep all 11 videos in administrator-only review until human approval is recorded for each.
4. Resolve public source-asset exposure before claiming course PDFs/PPTX are private.
5. Verify the production Cloudflare deployment and protected-route behavior after relevant code changes.
6. Keep the indicator and paid alert automation disabled/on hold.
