# YantraSaathi — source prototype, v0.2.0

**Status: security-hardening branch with test-only staging authentication. Not production-ready and not a signed APK/AAB/IPA.** Use fictional test accounts only. The staging OTP is fixed and is not delivered by SMS; this is not real phone verification.

## What is included

One shared React Native / Expo source codebase produces three separately identified Android/iOS app variants:

1. **Farmer/customer:** profile registration; location permission or manual coordinates; machine, centre, radius and date filters; hourly quotations; pickup/delivery; booking references; cancellation before start; return request; rating after owner confirms return; help and contact links.
2. **Machine owner:** add/edit listings, hourly rate, flat delivery charge, centre/location, service terms and active status; see booking details and farmer contact; accept/reject requests; mark in use; confirm return; view estimated booking value.
3. **Administrator:** registered-account and booking counts, status breakdown, estimated booking value, listing approvals/suspension, configurable tier/discount policy, masked account list, recent bookings and technical audit entries.

Shared backend: Python standard-library API, SQLite persistence, opaque expiring sessions, server-side role checks and quotations, booking overlap checks, transactional creation, idempotency keys and unit tests.

Six UI language dictionaries: English, Kannada, Tamil, Telugu, Malayalam and Hindi. All statically referenced UI keys and the 31 machine-type names have translations. User-written listing text, district/state proper names, technical audit actions and server validation errors remain in English. Translations require native-speaker review, font/layout testing and accessibility QA before launch.

Reference data covers the five southern states plus Puducherry regions, Lakshadweep, and Andaman and Nicobar districts. This is an editable offline reference, not a certified live administrative register. Puducherry entries include administrative regions rather than claiming four districts. See `docs/SOURCES_AND_ASSUMPTIONS.md`.

## Contents

- `mobile/App.js` — complete shared mobile UI source.
- `mobile/app.config.js` — app names, identifiers and permissions.
- `mobile/eas.json` — three APK preview profiles and three store-build profiles.
- `mobile/src/` — six-language dictionaries, machine catalogue and districts.
- `mobile/assets/` — original placeholder icon and splash artwork.
- `backend/server.py` — Python API and domain logic; no Python package install required.
- `backend/auth.py` — allow-listed staging test-code authentication and individual admin TOTP.
- `backend/test_server.py`, `backend/test_auth.py` — domain and staging-auth security tests.
- `backend/data/` — editable machine and district reference data.
- `setup-mobile.mjs` — creates a compatible official current Expo scaffold on your computer, then installs required Expo modules without replacing this UI.
- `docs/` — setup/build detail, API guide, pricing CSV, assumptions, launch checklist and actual verification results.

## 1. Start the demonstration API

Requires Python 3.10 or newer. There are no backend third-party dependencies.

macOS/Linux, from the extracted project root:

```sh
export YS_DEMO_PIN='replace-with-your-own-long-random-test-pin'
python3 backend/server.py
```

Windows PowerShell:

```powershell
$env:YS_DEMO_PIN='replace-with-your-own-long-random-test-pin'
python backend/server.py
```

The server binds to `127.0.0.1:8080` by default. `/health` returns its demo status.
The `.env.example` file is explanatory; the Python server does not load it automatically.

For a trusted isolated LAN phone demonstration, set `YS_HOST=0.0.0.0` and allow port 8080 only on that private network. Do not forward the port or expose it publicly. The demo HTTP server has no TLS, production rate limiting or production account recovery. Use HTTPS and a hardened service for any real deployment. Do not transmit real personal information over this demo.

SQLite file: `backend/yantrasaathi-demo.sqlite3`. Stop the server before backing it up or resetting it. Remove the database plus `-wal` and `-shm` companions only if you intentionally want to discard all test data and restore the seeds on next start.

## Staging authentication (current mobile sign-in)

The mobile app no longer asks users to choose a role or enter the shared demo PIN. The server assigns each role from `YS_STAGING_ACCOUNTS_JSON`.

Set these variables in the backend service (Render Environment), not in the mobile app:

- `YS_AUTH_MODE=staging`
- `YS_AUTH_PEPPER` — a random secret of at least 32 characters.
- `YS_STAGING_OTP` — a six-digit test code. Give it to internal testers out-of-band; the API never returns it and no SMS is sent.
- `YS_STAGING_ACCOUNTS_JSON` — allow-listed test mobile numbers mapped to `customer`, `owner`, or `admin`. Owners need `"approved":true`.
- `YS_ADMIN_TOTP_SECRETS_JSON` — a separate Base32 authenticator secret for each admin mobile.

See `backend/.env.example` for the JSON shape and `docs/API.md` for the endpoints and controls. OTP requests are limited to three per mobile per 15 minutes, each challenge expires in five minutes, verification is limited to five attempts, and a successful challenge is single-use. Admin sign-in additionally requires a time-based authenticator code with replay prevention.

**Important:** this is controlled test authentication, not a production OTP service. Render web services are internet-reachable by default. Do not enter real user data, invite the public, or treat the fixed test code as proof of phone ownership. Before real users, integrate a real SMS/identity provider, recovery and phone-change verification, generic abuse controls, a production database, and a hardened API service. Never set `YS_AUTH_MODE=demo` on a hosted service.

For the three mobile builds, set `EXPO_PUBLIC_API_URL` to the HTTPS staging API endpoint in the matching EAS environment. Each app variant must match the role assigned by the backend allow-list.

## 2. Initialize the mobile project on your computer

Requires a Node.js LTS version compatible with the current Expo release, npm, Internet access, and Expo Go or a native development build. These dependencies are not bundled or installed in this source ZIP.

```sh
node setup-mobile.mjs
cd mobile
```

Copy `.env.example` to `.env` and set `EXPO_PUBLIC_API_URL`:

- iOS simulator on the same Mac: normally `http://127.0.0.1:8080`.
- Android emulator: normally `http://10.0.2.2:8080`.
- Physical test device: your computer's private LAN IPv4 address, e.g. `http://192.168.1.20:8080`; both devices must share a trusted network.
- Signed preview/store builds: use an actual HTTPS API endpoint. HTTP exceptions are intentionally not enabled in the native app configuration.

Do not use a phone's `127.0.0.1` to refer to your computer. The login screen also lets you edit the API address. Never put the demo PIN in `.env` or in app source.

```sh
npx expo-doctor
npx expo start
```

The setup script uses `create-expo-app@latest --template blank` on your machine so that Expo, React and React Native versions come from one official compatible template rather than a guessed version combination. Run the dependency checks, then commit the generated `package.json` and `package-lock.json` for reproducible builds. No dependency resolution, JavaScript/JSX compilation or native build was performed in the delivery workspace.

If setup fails, it prints the exact failed command and retains its temporary scaffold. Fix the reported environment/dependency issue before retrying. Setup will not overwrite an existing initialized `mobile/package.json`.

## 3. Test all three roles

Use only mobile numbers listed in `YS_STAGING_ACCOUNTS_JSON`. The login screen accepts the enrolled test mobile and a fixed test code supplied out-of-band by the project administrator. It does not let the user select a role.

- Customer app: enroll the test mobile with role `customer`.
- Owner app: enroll a different test mobile with role `owner` and set `approved:true`.
- Admin app: enroll a separate test mobile with role `admin`, and provision that mobile's own authenticator secret in `YS_ADMIN_TOTP_SECRETS_JSON`. Admins enter both the test code and current authenticator code.
- A role mismatch between the signed app variant and server-assigned role is rejected.
- Customer test accounts must save a complete farmer profile before obtaining quotations.

Demo flow:

1. Farmer: save fictional profile; select tomorrow, start hour 9 IST, 2 hours and 1 acre; search near default Bengaluru coordinates; select tractor; calculate and confirm.
2. Sign out; owner: open bookings; accept; mark in use.
3. Farmer: mark returned; owner: confirm physical return; farmer: submit 1–5 stars.
4. Admin: inspect counts, approvals, masked accounts and activity. Add a machine as owner, then approve it as admin. Every owner edit requires re-approval.

Listings and centres are fictional. There is no real supply network, live GPS tracking, driver dispatch or push notification system. Use Refresh to fetch updated bookings across devices connected to the same API.

## Pricing and reservation rules

- Booking window: today plus the next 13 calendar days, India time; start must be in the future and the rental must end inside that window.
- Start hour: integer 0–23 IST. Duration: 0.5–12 hours, half-hour increments.
- The acreage for the job is recorded but hours, not acreage, determine rental cost. Total landholding selects the demo farmer tier.
- Default tiers: small up to 5 acres = base × 0.9; medium above 5 through 10 = base × 1.0; large above 10 = base × 1.1. These are configurable business assumptions, not official landholding classifications.
- Default priority discount: 50% off tier-adjusted rental if category is SC/ST OR the farmer identifies as a woman. FPO discount: assumed 10%. Only the highest applicable discount applies; no stacking.
- Delivery is a listing's flat charge, not discounted; seed delivery charge is ₹300. There is no real route-based delivery quotation or service-radius validation for the delivery address.
- Categories, FPO membership and gender are self-declared in the demo; no eligibility evidence is verified. Do not use these rules to promise a subsidy or charge customers until an approved, funded policy and verification workflow exist.
- Amounts are stored in paise. Server recalculates on confirmation and rejects changed prices. Quotation is an estimate, not a tax invoice. Taxes, deposits, cancellation penalties, overtime, fuel, operator charges and equipment insurance are not implemented as billing components; agree terms before a real booking.
- Pending/accepted reservations block overlapping intervals. In-use or return-awaiting-confirmation assets are conservatively unavailable for all new reservations until returned. Cancellation is allowed only for the customer's requested/accepted booking before start.
- There is no timed pending-request expiry or dispatch SLA. Abandoned requests need operational intervention. The owner confirms physical return; a customer cannot independently complete a rental.

`docs/sample_pricing_INR.csv` contains example rates for all 31 types. A few entries use an explicitly dated 2024 Karnataka study benchmark; others are clearly marked planning assumptions. **This package does not claim to contain verified December 2026 market prices.** Portable irrigation, storage, hand-tool, dryer and precision-kit hourly amounts are illustrative equivalents and may need daily, capacity, weight or batch pricing in practice.

## 4. Build APK, Google Play bundle and iOS app

See `docs/BUILD_AND_RELEASE.md`. APK = Android test installation. Google Play normally uses an AAB. iOS uses an Apple-signed build/TestFlight/App Store workflow, not an APK. Source profiles are included; binaries are **not** included or claimed to have been built. Store approval cannot be guaranteed.

## 5. Repeat the backend tests

```sh
cd backend
python -m unittest -v test_server.py
```

See the generated `docs/backend-test-results.txt` and `docs/verification.json` for what actually ran here. Domain logic and Python syntax were checked; the native UI, HTTP transport, real device integrations, external services and store submission were not tested. A concurrency test is included for a normal development machine; the delivery sandbox may skip it if operating-system thread creation is disabled.

## Contact and independence

Configured customer support: `+91 9845219722`, `srt@silverrupee.org` (provided by the requester; ownership and availability not verified).

Help links to the Karnataka Agriculture portal: https://raitamitra.karnataka.gov.in/ . This is a reference link only. No scheme API, government inventory, subsidy claim or official Krishi Yantra Dhare account is integrated. YantraSaathi is an independent prototype, not an endorsed government application.

Before real deployment, complete every item in `docs/PRODUCTION_CHECKLIST.md` with a qualified developer and appropriate operational/privacy review.
