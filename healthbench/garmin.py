"""Garmin (Cirqa band, Garmin watches) through the Garmin Connect Developer Program's Health API.

Garmin Connect only shares some data with Apple Health / Health Connect (no HRV, stress or Body Battery).
With the Health API, the user signs in on Garmin's own page once (OAuth 2.0 with PKCE), and Garmin then
sends their daily summaries to our server ("push"), or a link we fetch them from ("ping").

Standard library only. Needs an approved Garmin developer account: see GARMIN.md.
Endpoint URLs come from environment variables, with defaults to check against Garmin's current docs.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import urllib.parse
import urllib.request

AUTH_URL = os.environ.get("GARMIN_AUTH_URL", "https://connect.garmin.com/oauth2Confirm")
TOKEN_URL = os.environ.get("GARMIN_TOKEN_URL", "https://diauth.garmin.com/di-oauth2-service/oauth/token")
API_BASE = os.environ.get("GARMIN_API_BASE", "https://apis.garmin.com/wellness-api/rest")


def configured() -> bool:
    """True when the Garmin client ID, secret and redirect address are all set."""
    return all(os.environ.get(k) for k in ("GARMIN_CLIENT_ID", "GARMIN_CLIENT_SECRET", "GARMIN_REDIRECT_URI"))


def authorize_url() -> tuple[str, dict]:
    """Garmin sign-in link, plus the secret state to keep on the server until the callback."""
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)
    q = {
        "response_type": "code",
        "client_id": os.environ["GARMIN_CLIENT_ID"],
        "redirect_uri": os.environ["GARMIN_REDIRECT_URI"],
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return AUTH_URL + "?" + urllib.parse.urlencode(q), {"state": state, "verifier": verifier}


def _post_form(url: str, data: dict) -> dict:
    req = urllib.request.Request(
        url,
        data=urllib.parse.urlencode(data).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def _get(url: str, token: str, method: str = "GET") -> dict | list | None:
    req = urllib.request.Request(
        url, method=method, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read().decode("utf-8")
    return json.loads(body) if body.strip() else None


def exchange(code: str, verifier: str) -> dict:
    """Swap the sign-in code for Garmin access and refresh tokens."""
    tok = _post_form(
        TOKEN_URL,
        {
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": verifier,
            "client_id": os.environ["GARMIN_CLIENT_ID"],
            "client_secret": os.environ["GARMIN_CLIENT_SECRET"],
            "redirect_uri": os.environ["GARMIN_REDIRECT_URI"],
        },
    )
    if "access_token" not in tok:
        raise RuntimeError("token response missing access_token")
    return tok


def refresh(refresh_token: str) -> dict:
    """Get a new access token with the refresh token."""
    return _post_form(
        TOKEN_URL,
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": os.environ["GARMIN_CLIENT_ID"],
            "client_secret": os.environ["GARMIN_CLIENT_SECRET"],
        },
    )


def user_id(token: str) -> str:
    """The Garmin user ID for this access token."""
    out = _get(API_BASE + "/user/id", token)
    if not isinstance(out, dict) or not out.get("userId"):
        raise RuntimeError("no Garmin user id")
    return str(out["userId"])


def deregister(token: str) -> None:
    """Tell Garmin to stop sending this user's data."""
    _get(API_BASE + "/user/registration", token, method="DELETE")


def fetch_callback(url: str, token: str) -> list[dict]:
    """A "ping" gives a link to the data instead of the data. Only Garmin's own API host is followed."""
    if not url.startswith(API_BASE.rsplit("/wellness-api", 1)[0] + "/"):
        return []
    out = _get(url, token)
    return out if isinstance(out, list) else []


# ---------------------------------------------------------------- summaries -> coach metrics
def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def to_metrics(kind: str, item: dict) -> dict:
    """One Health API summary -> the wearable fields the coach understands (unknown fields are ignored)."""
    m: dict = {}
    if kind == "dailies":
        m = {
            "steps": _num(item.get("steps")),
            "resting_hr": _num(item.get("restingHeartRateInBeatsPerMinute")),
            "stress_avg": _num(item.get("averageStressLevel")),
            "active_kcal": _num(item.get("activeKilocalories")),
            "body_battery_high": _num(item.get("bodyBatteryHighestValue")),
            "body_battery_low": _num(item.get("bodyBatteryLowestValue")),
        }
    elif kind == "sleeps":
        dur = _num(item.get("durationInSeconds"))
        awake = _num(item.get("awakeDurationInSeconds")) or 0
        score = item.get("overallSleepScore")
        m = {
            "sleep_hours": round((dur - awake) / 3600, 1) if dur else None,
            "sleep_score": _num(score.get("value")) if isinstance(score, dict) else _num(score),
        }
    elif kind == "hrv":
        m = {"hrv_ms": _num(item.get("lastNightAvg"))}
    elif kind == "stressDetails":
        bb = item.get("timeOffsetBodyBatteryValues") or {}
        if isinstance(bb, dict) and bb:
            m = {"body_battery": _num(bb[max(bb, key=lambda k: int(k) if str(k).lstrip("-").isdigit() else 0)])}
    elif kind == "bodyComps":
        g = _num(item.get("weightInGrams"))
        m = {"weight_kg": round(g / 1000, 1) if g else None, "body_fat_pct": _num(item.get("bodyFatInPercent"))}
    return {k: v for k, v in m.items() if v is not None}


KINDS = ("dailies", "sleeps", "hrv", "stressDetails", "bodyComps")


def parse_push(body: dict) -> tuple[list[tuple[str, str, dict]], list[tuple[str, str, str]], list[str]]:
    """Returns (user_id, date, metrics) rows, (user_id, callback url, kind) pings, and deregistered user ids."""
    rows: list[tuple[str, str, dict]] = []
    pings: list[tuple[str, str, str]] = []
    for kind in KINDS:
        for it in body.get(kind) or []:
            if not isinstance(it, dict) or "userId" not in it:
                continue
            if it.get("callbackURL"):
                pings.append((str(it["userId"]), str(it["callbackURL"]), kind))
                continue
            m = to_metrics(kind, it)
            if m:
                rows.append((str(it["userId"]), str(it.get("calendarDate", "")), m))
    gone = [str(d["userId"]) for d in body.get("deregistrations") or [] if isinstance(d, dict) and "userId" in d]
    return rows, pings, gone
