# YantraSaathi staging API

JSON request and response bodies. In `YS_AUTH_MODE=staging`, only health and the two staging-authentication routes are public. All other routes require `Authorization: Bearer <opaque-session-token>`. Sessions expire after eight hours; the server stores only token hashes.

Staging authentication uses a fixed test code for explicitly allow-listed fictional accounts. **No SMS is sent and this is not real phone verification.** The shared-PIN demo login is disabled in staging and remains available only when `YS_AUTH_MODE=demo` for local legacy testing. Never run demo mode on a hosted service.

No network requests to third-party services are made by the Python backend. Call, email and Google Maps links are opened by the device. Location permission is requested on the device; search coordinates go to the configured API.

## Routes

| Method | Route | Role / purpose |
|---|---|---|
| GET | `/health` | Public; reports configured mode |
| POST | `/auth/request-otp` | Staging only; requests a test code for an allow-listed mobile |
| POST | `/auth/verify-otp` | Staging only; verifies test code and admin TOTP, returns session |
| POST | `/demo/login` | Legacy local demo mode only; disabled in staging |
| GET | `/me` | Own user/profile |
| PUT | `/me` | Customer profile update |
| DELETE | `/me` | Customer demo deletion; blocked by active bookings |
| POST | `/logout` | Revoke current token |
| GET | `/machines` | Approved active listings, optional spatial/time filters |
| GET | `/machines?own=1` | Owner's listings, or all for admin |
| POST | `/machines` | Owner creates a pending listing |
| PATCH | `/machines/{id}` | Owner edits own listing; admin changes approval/active flags |
| POST | `/quote` | Customer server-computed rental estimate |
| POST | `/bookings` | Customer creates an atomic reservation request |
| GET | `/bookings` | Authorized bookings, newest first, maximum 500 |
| PATCH | `/bookings/{id}` | Role-checked booking state transition/rating |
| GET | `/admin` | Admin counts, masks, policy and recent audit |
| PUT | `/admin/policy` | Admin updates demo pricing assumptions |

## Staging sign-in

Request a test code:

```json
{"mobile":"<allow-listed-10-digit-test-mobile>"}
```

The response contains `challenge_id` and a five-minute expiry. When `YS_EXPOSE_TEST_OTP=1` is set, the response also contains `test_otp` so internal testers can sign in without an SMS provider. Keep this enabled only on restricted staging with fictional test accounts. The code is fixed by `YS_STAGING_OTP`; it is not a delivered OTP and must never be used for production or real users.

Verify the code:

```json
{"mobile":"<allow-listed-10-digit-test-mobile>","challenge_id":"<challenge-id>","otp":"<six-digit-test-code>"}
```

Administrators must also provide a six-digit authenticator-app TOTP in `totp`. Admin TOTP secrets are individually provisioned in `YS_ADMIN_TOTP_SECRETS_JSON`, keyed by each admin test mobile. The server assigns the role from `YS_STAGING_ACCOUNTS_JSON`; a client-supplied role is ignored. Owners must have `"approved":true` in that server-side allow-list.

Controls: maximum three code requests per mobile per 15 minutes; five verification attempts per challenge; five-minute challenge expiry; one successful use; hashed/HMAC-protected code storage; eight-hour revocable bearer sessions; and replay prevention for admin TOTP counters. The staging code is shared among the configured staging test accounts, so it is not suitable for real identity verification.

## Legacy local demo login

```json
{"role":"customer","pin":"YOUR_SERVER_TEST_PIN","mobile":"9000000001"}
```

Omit/blank mobile to use the shared seeded customer or owner. A fictional mobile selects a separate reusable demo customer/owner record. Admin cannot be created via a mobile field. Anyone knowing the shared demo PIN can enter another demo mobile; never use this model for real users. Login returns `token` and `user`.

## Customer profile

```json
{
  "name":"Fictional farmer",
  "mobile":"9000000001",
  "address":"Fictional farm address",
  "pin":"560001",
  "state":"Karnataka",
  "district":"Bengaluru Urban",
  "land_acres":3,
  "aadhaar4":"",
  "income":"",
  "category":"Not disclosed",
  "gender":"Not disclosed",
  "fpo":false,
  "consent":true
}
```

Category codes: `General`, `OBC`, `SC`, `ST`, `Not disclosed`. Gender values: `Woman`, `Man`, `Other`, `Not disclosed`. Optional values can remain blank or undisclosed. Full Aadhaar values are rejected; suffix length must be four if supplied. Mobile and PIN validation checks format only, not verification or address deliverability.

## Search

`GET /machines?lat=12.9716&lng=77.5946&radius=50&date=2026-12-30&hour=9&hours=2&type=tractor`

Use a future IST date inside the server's current 14-day window; the example date is illustrative. Optional `centre` is an exact centre-name filter. Distances are haversine straight-line kilometres. Without a date, response lists approved active machines without promising a slot. With a date, busy assets are filtered out.

## Quote and booking

```json
{
  "machine_id":"demo-machine-1",
  "date":"2026-12-30",
  "hour":9,
  "hours":2,
  "acres":1,
  "mode":"pickup",
  "address":""
}
```

`mode` is `pickup` or `delivery`; delivery requires an address. The quote response contains `quote`, `machine`, `start`, `end`, `hours`, `acres`, `mode` and `address`. Price fields are integer paise; `sample_only=true`, `payment_status=not_collected` and `tax_included=false` deliberately prevent treating the quote as a payment receipt.

For `POST /bookings`, use the same payload plus:

```json
{"request_key":"stable-unique-key-for-this-submit","expected_total_paise":144000}
```

The server revalidates machine approval, interval availability, profile and current policy inside `BEGIN IMMEDIATE`, checks the expected price, then creates one reference. Retrying the same request key for the same customer returns the original reservation rather than creating another. Do not reuse a request key for a different intended booking.

## Booking state machine

- Customer creates `requested`.
- Owning machine owner: `accept` to `accepted`, or `reject` to `rejected`.
- Owning owner: `start` from `accepted` to `in_use`.
- Booking customer: `return` from `in_use` to `return_requested`.
- Owning owner: `complete` from `return_requested` to `completed` after physical return.
- Customer: `cancel` while `requested` or `accepted`, before scheduled start.
- Customer: `rate` once after completion, integer 1–5.

Action example: `{"action":"rate","rating":5}`. Admin can inspect bookings but deliberately cannot impersonate either party to complete or cancel via these transitions. A real support override workflow needs explicit scoped permissions and audit.

## Machine listing

```json
{
  "type":"tractor",
  "title":"Fictional 45HP tractor",
  "centre":"Fictional hiring centre",
  "lat":12.98,
  "lng":77.60,
  "hourly_inr":800,
  "delivery_inr":300,
  "active":true,
  "details":"Confirm operator, fuel, condition and capacity before use."
}
```

Owner cannot set approval. New or edited owner listings have `approved=0` until administrator approval. Editing does not rewrite historical booking prices. Admin listing PATCH accepts boolean `approved` and/or `active` only.

## Deletion and data exposure

A customer sees only their bookings and own profile. An owner sees jobs for their own assets and relevant farmer contact/address, not caste, income or Aadhaar suffix. Admin counts/list views mask phone numbers; profile fields are not returned in those account lists. Native devices cache only token, API base and language via SecureStore; other working state is held in memory, not a designed offline database.

Demo deletion strips profile fields, mobile and booking delivery addresses and revokes sessions. Operational IDs, past rental amounts and audit entries are retained and potentially linkable. Do not equate this with verified irreversible anonymization or a finalized production retention policy.

## Errors and limitations

Responses include `{"error":"English validation message"}` with appropriate HTTP status. No OpenAPI-generated client, pagination UI, rate limiter, TLS, SMS delivery, payment API, refunds, real-time socket updates, government verification, inventory integration or production server hardening is supplied.
