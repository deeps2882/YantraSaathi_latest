"""Restricted staging authentication for YantraSaathi.

No SMS is sent by this module. A fixed test OTP is permitted only when
YS_AUTH_MODE=staging and only for explicitly allow-listed staging accounts.
Production must use a separately reviewed delivery/identity provider.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import time
import datetime as dt
import re

# Resolve the running server module so API exceptions are caught by its handler
# whether started as "python server.py" or imported by the unit test suite.
try:
    import __main__ as _server
    if not hasattr(_server, "ApiError"):
        raise ImportError
except ImportError:
    import server as _server

ApiError = _server.ApiError
audit = _server.audit
def now():
    return _server.now()
public_user = _server.public_user
check = _server.check


def _accounts():
    raw = os.environ.get("YS_STAGING_ACCOUNTS_JSON", "")
    try:
        accounts = json.loads(raw or "{}")
    except json.JSONDecodeError:
        raise ApiError("Staging account configuration is invalid", 503)
    check(isinstance(accounts, dict), "Staging account configuration is invalid", 503)
    normalized = {}
    for mobile, account in accounts.items():
        check(isinstance(mobile, str) and re.fullmatch(r"[6-9]\d{9}", mobile),
              "Staging account configuration is invalid", 503)
        check(isinstance(account, dict), "Staging account configuration is invalid", 503)
        role = account.get("role")
        check(role in ("customer", "owner", "admin"), "Staging account role is invalid", 503)
        normalized[mobile] = {
            "role": role,
            "name": str(account.get("name") or ("Staging " + role))[:100],
            "approved": bool(account.get("approved", False)) if role == "owner" else True,
        }
    return normalized


def _totp_counter(secret, supplied, at=None):
    if not secret or not isinstance(supplied, str) or not re.fullmatch(r"\d{6}", supplied):
        return None
    try:
        key = base64.b32decode(secret.upper() + "=" * ((8 - len(secret) % 8) % 8))
    except Exception:
        return None
    counter = int((at if at is not None else now().timestamp()) // 30)
    for offset in (-1, 0, 1):
        candidate = counter + offset
        msg = struct.pack(">Q", candidate)
        digest = hmac.new(key, msg, hashlib.sha1).digest()
        index = digest[-1] & 0x0F
        value = (struct.unpack(">I", digest[index:index + 4])[0] & 0x7fffffff) % 1000000
        if hmac.compare_digest(f"{value:06d}", supplied):
            return candidate
    return None

def request_otp(db, data):
    check(os.environ.get("YS_AUTH_MODE") == "staging", "Staging authentication is disabled", 503)
    mobile = data.get("mobile", "")
    check(isinstance(mobile, str) and re.fullmatch(r"[6-9]\d{9}", mobile),
          "Enter a valid 10-digit mobile number")
    account = _accounts().get(mobile)
    # Do not reveal whether a phone number is registered.
    if account is None:
        return {"message": "If this number is enrolled for staging, a test code is available"}
    otp_config = os.environ.get("YS_STAGING_OTP", "")
    check(re.fullmatch(r"\d{6}", otp_config), "Staging test code must be exactly six digits", 503)
    cutoff = (now() - dt.timedelta(minutes=15)).isoformat()
    db.execute("DELETE FROM auth_challenges WHERE created<?", ((now() - dt.timedelta(days=1)).isoformat(),))
    count = db.execute("SELECT COUNT(*) FROM auth_challenges WHERE mobile=? AND created>?",
                       (mobile, cutoff)).fetchone()[0]
    check(count < 3, "Too many code requests. Try again later.", 429)
    challenge_id = secrets.token_urlsafe(24)
    otp = os.environ["YS_STAGING_OTP"]
    pepper = os.environ.get("YS_AUTH_PEPPER", "")
    check(len(pepper) >= 32, "Authentication pepper must be at least 32 characters", 503)
    digest = hmac.new(pepper.encode(), (challenge_id + ":" + mobile + ":" + otp).encode(),
                      hashlib.sha256).hexdigest()
    db.execute("""INSERT INTO auth_challenges
        (id,mobile,otp_hash,created,expires,attempts,consumed)
        VALUES(?,?,?,?,?,0,0)""",
        (challenge_id, mobile, digest, now().isoformat(),
         (now() + dt.timedelta(minutes=5)).isoformat()))
    result = {"challenge_id": challenge_id, "expires_in_seconds": 300,
              "message": "Staging test code issued to an enrolled test account"}
    if os.environ.get("YS_EXPOSE_TEST_OTP") == "1":
        result["test_otp"] = otp
    return result


def verify_otp(db, data):
    check(os.environ.get("YS_AUTH_MODE") == "staging", "Staging authentication is disabled", 503)
    challenge_id = data.get("challenge_id", "")
    otp = data.get("otp", "")
    mobile = data.get("mobile", "")
    check(isinstance(challenge_id, str) and 10 <= len(challenge_id) <= 100,
          "Invalid or expired sign-in challenge", 401)
    check(isinstance(mobile, str) and re.fullmatch(r"[6-9]\d{9}", mobile),
          "Invalid or expired sign-in challenge", 401)
    check(isinstance(otp, str) and re.fullmatch(r"\d{6}", otp),
          "Invalid or expired sign-in challenge", 401)
    row = db.execute("SELECT * FROM auth_challenges WHERE id=? AND mobile=?",
                     (challenge_id, mobile)).fetchone()
    check(row is not None and not row["consumed"] and
          row["expires"] > now().isoformat() and row["attempts"] < 5,
          "Invalid or expired sign-in challenge", 401)
    pepper = os.environ.get("YS_AUTH_PEPPER", "")
    supplied = hmac.new(pepper.encode(), (challenge_id + ":" + mobile + ":" + otp).encode(),
                        hashlib.sha256).hexdigest()
    if not hmac.compare_digest(supplied, row["otp_hash"]):
        db.execute("UPDATE auth_challenges SET attempts=attempts+1 WHERE id=?", (challenge_id,))
        raise ApiError("Invalid or expired sign-in challenge", 401)
    accounts = _accounts()
    account = accounts.get(mobile)
    check(account is not None, "Account is not enrolled for staging", 403)
    if account["role"] == "owner":
        check(account["approved"], "Owner account is awaiting approval", 403)
    if account["role"] == "admin":
        try:
            admin_secrets = json.loads(os.environ.get("YS_ADMIN_TOTP_SECRETS_JSON", "{}"))
        except json.JSONDecodeError:
            raise ApiError("Administrator MFA configuration is invalid", 503)
        check(isinstance(admin_secrets, dict), "Administrator MFA configuration is invalid", 503)
        counter = _totp_counter(admin_secrets.get(mobile, ""), data.get("totp", ""))
        check(counter is not None, "Administrator MFA code is required or invalid", 401)
        try:
            db.execute("INSERT INTO admin_totp_uses(user_id,counter,used) VALUES(?,?,?)",
                       ("staging-" + mobile, counter, now().isoformat()))
        except Exception:
            raise ApiError("Administrator MFA code has already been used", 401)
    db.execute("UPDATE auth_challenges SET consumed=1 WHERE id=?", (challenge_id,))
    uid = "staging-" + mobile
    db.execute("""INSERT INTO users(id,role,name,mobile,profile,deleted)
        VALUES(?,?,?,?,?,0)
        ON CONFLICT(id) DO UPDATE SET role=excluded.role,name=excluded.name,
        mobile=excluded.mobile,deleted=0""",
        (uid, account["role"], account["name"], mobile, "{}"))
    user = dict(db.execute("SELECT * FROM users WHERE id=? AND deleted=0", (uid,)).fetchone())
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires<=?", (now().isoformat(),))
    db.execute("INSERT INTO sessions VALUES(?,?,?)",
               (hashlib.sha256(token.encode()).hexdigest(), uid,
                (now() + dt.timedelta(hours=8)).isoformat()))
    audit(db, uid, "staging_login", account["role"])
    return {"token": token, "user": public_user(user)}
