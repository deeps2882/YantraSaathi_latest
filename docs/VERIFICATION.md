# Actual verification report

Source version: 0.2.0 (security-hardening branch).

- GitHub Actions backend security/domain test workflow completed successfully on 2026-12-30.
- Python unit test suite: **49 tests run, all passed** (including staging OTP challenge expiry, request throttling, failed-attempt limits, single-use challenges, server-assigned roles, owner approval, admin TOTP and TOTP replay prevention, unknown-number response consistency, and rejection of legacy shared-PIN sessions in staging).
- Existing domain checks continue to cover booking idempotency, overlap prevention, role restrictions, profile validation, session expiry/revocation, pricing and account deletion.
- The workflow runs `python -m unittest discover -s . -p "test_*.py" -v` from the backend directory.
- This does not prove production security or deployment readiness. Staging uses a fixed shared test code and no SMS is sent.

## Not verified

No mobile JavaScript/JSX compilation, Expo bundling, EAS APK/AAB build, Android/iOS device testing, HTTP transport integration, full server startup/deployment on Render, concurrency load testing, PostgreSQL migration, backup/restore, penetration testing, real SMS delivery, production account recovery, or production identity verification has been performed.

The backend remains a Python standard-library HTTP server with SQLite. The staging code is for controlled test accounts only. Render services are internet-reachable by default; do not invite public users or enter real personal data. No APK, AAB, IPA, signing key or certificate is included in this branch.

Before release, complete the remaining items in `PRODUCTION_CHECKLIST.md`, replace the fixed test code with a real identity provider, migrate to a hardened API service and durable database, and perform independent security review and end-to-end mobile testing.
