"""Staging authentication security tests (no real SMS is sent)."""
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest

import server as s
import auth as a


def totp(secret, at):
    key = base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8))
    counter = int(at // 30)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 15
    value = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7fffffff) % 1000000
    return f"{value:06d}"


class StagingAuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_db, self.old_now = s.DB_PATH, s.now
        s.DB_PATH = str(Path(self.tmp.name) / "staging.sqlite3")
        s.now = lambda: dt.datetime(2026, 12, 30, 12, 0, tzinfo=s.IST)
        self.env = {
            "YS_AUTH_MODE": "staging",
            "YS_AUTH_PEPPER": "p" * 48,
            "YS_STAGING_OTP": "246810",
            "YS_ADMIN_TOTP_SECRETS_JSON": json.dumps({"9000000004": "JBSWY3DPEHPK3PXP"}),
            "YS_STAGING_ACCOUNTS_JSON": json.dumps({
                "9000000001": {"role": "customer", "name": "Staging Farmer"},
                "9000000002": {"role": "owner", "name": "Staging Owner", "approved": True},
                "9000000003": {"role": "owner", "name": "Pending Owner", "approved": False},
                "9000000004": {"role": "admin", "name": "Staging Admin"}
            })
        }
        self.old_env = {k: os.environ.get(k) for k in self.env}
        os.environ.update(self.env)
        s.initialize()
        self.db = s.connect()

    def tearDown(self):
        self.db.close()
        for key, value in self.old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        s.DB_PATH, s.now = self.old_db, self.old_now
        self.tmp.cleanup()

    def challenge(self, mobile):
        return a.request_otp(self.db, {"mobile": mobile})["challenge_id"]

    def test_legacy_demo_sessions_are_rejected_in_staging(self):
        legacy = s.login(self.db, {"role": "customer", "pin": "old-demo"}, "old-demo")
        with self.assertRaises(s.ApiError):
            s.authenticate(self.db, legacy["token"])

    def test_legacy_demo_login_route_is_disabled_in_staging(self):
        with self.assertRaises(s.ApiError):
            s.route(self.db, "POST", "/demo/login",
                {"role": "admin", "pin": "old-demo"}, "", "old-demo")

    def test_role_is_server_assigned_not_client_selected(self):
        challenge = self.challenge("9000000001")
        result = a.verify_otp(self.db, {"mobile": "9000000001",
            "challenge_id": challenge, "otp": "246810", "role": "admin"})
        self.assertEqual(result["user"]["role"], "customer")

    def test_admin_requires_independent_totp(self):
        challenge = self.challenge("9000000004")
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, {"mobile": "9000000004",
                "challenge_id": challenge, "otp": "246810"})
        # Failed MFA does not consume the OTP challenge.
        code = totp("JBSWY3DPEHPK3PXP", s.now().timestamp())
        result = a.verify_otp(self.db, {"mobile": "9000000004",
            "challenge_id": challenge, "otp": "246810", "totp": code})
        self.assertEqual(result["user"]["role"], "admin")

    def test_unapproved_owner_is_denied(self):
        challenge = self.challenge("9000000003")
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, {"mobile": "9000000003",
                "challenge_id": challenge, "otp": "246810"})

    def test_challenge_is_single_use(self):
        challenge = self.challenge("9000000001")
        payload = {"mobile": "9000000001", "challenge_id": challenge, "otp": "246810"}
        a.verify_otp(self.db, payload)
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, payload)

    def test_wrong_codes_are_limited(self):
        challenge = self.challenge("9000000001")
        payload = {"mobile": "9000000001", "challenge_id": challenge, "otp": "000000"}
        for _ in range(5):
            with self.assertRaises(s.ApiError):
                a.verify_otp(self.db, payload)
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, {"mobile": "9000000001",
                "challenge_id": challenge, "otp": "246810"})

    def test_request_rate_limit(self):
        for _ in range(3):
            self.challenge("9000000001")
        with self.assertRaises(s.ApiError):
            self.challenge("9000000001")

    def test_unknown_number_gets_indistinguishable_decoy_challenge(self):
        result = a.request_otp(self.db, {"mobile": "9000000099"})
        self.assertIn("challenge_id", result)
        self.assertEqual(result["expires_in_seconds"], 300)
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, {"mobile": "9000000099",
                "challenge_id": result["challenge_id"], "otp": "246810"})

    def test_expired_challenge_is_rejected(self):
        challenge = self.challenge("9000000001")
        s.now = lambda: dt.datetime(2026, 12, 30, 12, 6, tzinfo=s.IST)
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, {"mobile": "9000000001",
                "challenge_id": challenge, "otp": "246810"})

    def test_admin_totp_cannot_be_replayed(self):
        code = totp("JBSWY3DPEHPK3PXP", s.now().timestamp())
        first = self.challenge("9000000004")
        a.verify_otp(self.db, {"mobile": "9000000004",
            "challenge_id": first, "otp": "246810", "totp": code})
        second = self.challenge("9000000004")
        with self.assertRaises(s.ApiError):
            a.verify_otp(self.db, {"mobile": "9000000004",
                "challenge_id": second, "otp": "246810", "totp": code})


if __name__ == "__main__":
    unittest.main()
