# Production and acceptance checklist

## Release blockers — not implemented in this demo

- Replace `/demo/login`, all shared test accounts, and the demo PIN with real independently verified mobile accounts, OTP abuse controls, account recovery, session management and phone-change verification.
- Provision individual owner accounts and approval/KYC/business verification as appropriate. Use separately provisioned, least-privileged admin accounts with MFA. Never let public registration choose an admin role.
- Put the API behind a hardened HTTPS production service. Replace the Python demonstration HTTP server. Add request limits, monitoring, dependency maintenance, abuse controls, backups/restore drills, migrations, incident response and operational ownership.
- Design a production data model and scalable transactional reservation service. Load-test same-slot contention, multi-device booking, idempotency, retries and tenant/role isolation.
- Build a genuine hiring-centre and machine-owner supply network. Verify physical machines, locations, maintenance, availability and ownership. Seed listings are fictional.
- Add owner operating calendars, maintenance blocks, request expiry, no-show handling, cancellation/refund policy, delayed return and rescheduling support. Resolve active rentals before suspension; pausing a listing does not cancel bookings.
- Verify the discount programme, budget, approval authority, fair eligibility process and documentary requirements. Treat the requested 50% and assumed FPO discount as your business rules, not official subsidies.
- Replace all sample prices with locally contracted quotes, clearly defining tractor/implement bundles, operator, fuel, transport, deposit, minimum hours, taxes, overtime and damage liability. Some categories need daily, batch, weight or capacity pricing rather than hourly rates.
- Integrate an approved payment provider if taking money; implement signed webhook verification, reconciliation, tax invoices, receipts, refunds and owner payouts. Do not mark booking-value estimates as money collected.
- Add push/SMS notification delivery and retry tracking. Refresh polling alone is not a dispatch guarantee.
- Implement support case handling, disputes, safety procedures, training, insurance and commercial rental agreements. Support phone/email ownership must be confirmed.
- Decide whether Google Maps SDK/Places/Routes is actually needed; current app only opens external Google Maps URLs. No key or API integration is supplied. The booking database, not Google, is the availability source.

## Personal data and privacy

- Use only fictional data until a documented production privacy/security review is complete.
- Collect minimum necessary information. Caste category, gender, income and Aadhaar suffix are optional in the demo; do not make them mandatory without an appropriate basis and clear purpose. Never collect full Aadhaar in this form. Last-four collection is not identity verification.
- Obtain a suitable notice/consent flow and review requirements applicable to the actual deployment, vendors, locations and categories of information. This file is not legal advice or a compliance certification.
- Protect data at rest and in transit; define authorized staff access, retention, deletion, exports and backups. Demo SQLite is not encrypted at rest.
- The in-app demo deletion removes profile details, phone and booking delivery address and revokes sessions. Retained booking IDs and operational records can remain linkable; this is pseudonymization, not a certified irreversible anonymization process. Define a lawful production retention/deletion design before launch.
- Add an appropriate web deletion/contact route, privacy-policy URL, data-safety/privacy declarations and review-ready account-management flow for the actual stores and final features.
- User profile updates to a phone number in this demo are not verified. Real phone changes must reverify and preserve account identity safely.

## Language, reference data and accessibility

- Review every translation with speakers of Kannada, Tamil, Telugu, Malayalam and Hindi.
- Test scripts, wrapping, text enlargement, screen readers, contrast and 48dp-or-larger touch targets on small phones and tablets.
- Translate remaining technical validation messages and any permission prompts before claiming full six-language localization. Proper names and owner-provided content currently remain as entered.
- Reconcile the offline district list with a current authoritative district registry, including spellings, renamings, boundaries, new districts and Puducherry region semantics. Integrate a maintained source if district correctness is business-critical.

## Manual end-to-end acceptance

- Customer and owner can use separate devices against one HTTPS staging service; each can see only authorized records.
- New demo customer must complete a profile; mandatory fields, PIN code, mobile format and optional Aadhaar suffix are validated.
- Denying location leaves manual-coordinate search usable. Default seed supply exists only around Bengaluru.
- Radius/type/centre/date/hour filters return the intended assets; route distance is not misrepresented as straight-line distance.
- Requests outside the 14-day IST window, past start hours, invalid durations and changed prices are rejected.
- Two simultaneous requests for one overlapping slot cannot both commit; run the included thread-based test on a normal workstation and conduct HTTP load testing separately.
- Quote shows tier rate, one best discount, delivery charge and total before confirming. Discounts do not stack or affect delivery.
- Farmer cannot accept, start, complete or edit another person's booking. Owner cannot access another owner's machines/bookings. Admin policy changes require admin authorization.
- Cancelled/rejected slots become available; active/in-use machines remain blocked until confirmed return.
- Farmer return request does not complete the rental until owner confirms. Rating is accepted only once after completion.
- Owner edits reset approval; admin can approve, withdraw approval, pause and activate listings. Existing booking obligations remain visible.
- Account deletion with an active booking is blocked; sessions are revoked on completed deletion.
- Counts match the database. Estimated booking value is never displayed as settled revenue.
- App behaves sensibly offline, on timeout, on expired sessions, after duplicate taps, after app restart and with large data volumes.
- Stress-test more than 500 bookings; current booking responses deliberately cap at 500 and have no pagination UI.
- Test signed Android and iOS builds, permissions, external map/call/email links, privacy disclosures and app-store review access.

## Explicitly absent

No production identity, payment settlement, insurance underwriting, government approval, government API, live inventory feed, embedded map, route ETA, background GPS tracking, automated delivery dispatch, offline booking queue, message chat, document uploads, comprehensive fraud controls, tax calculation, refund engine, owner payouts, production dashboard pagination or native binary is included.
