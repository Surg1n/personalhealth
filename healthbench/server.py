"""Prototype backend for the phone app.

The phone never holds an AI key: it sends events here, and this server runs the
coach agent. The agent's interface is the same one the benchmark tests.

Run:
  python server.py                          # offline rules agent, no key needed
  COACH_AGENT=claude HIPAA_MODE=1 python server.py

PROTOTYPE ONLY. Before real health data, this needs: TLS, real user accounts,
an encrypted database instead of memory, audit logging, hosting on
HIPAA-eligible services under a BAA, and a signed BAA for the AI provider.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import time

import agents
import fhir
import garmin
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

AGENT_KIND = os.environ.get("COACH_AGENT", "improved")  # improved | claude | baseline
MODEL = os.environ.get("COACH_MODEL", "claude-opus-5-5")
SESSION_TTL = 12 * 3600

# Never log request bodies: they contain health data.
logging.getLogger("uvicorn.access").disabled = True
log = logging.getLogger("bam.server")

app = FastAPI(title="BAM! prototype API", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "http://localhost:8081").split(","),
    allow_methods=["POST", "GET", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

SESSIONS: dict[str, dict] = {}  # token -> {"agent", "created"}; memory only, by design for the prototype


class Profile(BaseModel):
    """The user's profile, sent when a session starts."""

    # Minimum necessary: no name, email or birth date.
    age: int = Field(ge=13, le=110)
    sex: str = Field(pattern="^(F|M|X)$")
    height_cm: float = Field(gt=100, lt=250)
    weight_kg: float = Field(gt=25, lt=350)
    body_fat_pct: float | None = None
    goals: list[str] = []
    conditions: list[str] = []
    medications: list[str] = []
    allergies: list[str] = []


class EventBatch(BaseModel):
    """A batch of app events for the coach."""

    kind: str = Field(pattern="^(reply|meal|day|week)$")
    events: list[dict] = Field(max_length=10)


def make_agent():
    """A new coach agent, using Claude when available."""
    if AGENT_KIND == "claude":
        return agents.ClaudeHealthAgent(model=MODEL)  # with the rules safety net
    if AGENT_KIND == "baseline":
        return agents.BaselineAgent()
    return agents.ImprovedAgent()


def session(authorization: str = Header(default="")) -> dict:
    """The signed-in session for this request's token."""
    token = authorization.removeprefix("Bearer ").strip()
    s = SESSIONS.get(token)
    if not s or time.time() - s["created"] > SESSION_TTL:
        SESSIONS.pop(token, None)
        raise HTTPException(401, "Session expired")
    return s


@app.get("/health")
def health():
    """Health check."""
    return {"ok": True, "agent": AGENT_KIND, "hipaa_mode": os.environ.get("HIPAA_MODE") == "1"}


@app.post("/session")
def start_session(profile: Profile):
    """Start a session and return its token."""
    agent = make_agent()
    p = profile.model_dump()
    p["labs"] = {}
    agent.start(p)
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = {"agent": agent, "created": time.time(), "profile": p, "base_profile": p}
    return {"token": token, "agent": agent.name}


@app.post("/events")
def events(batch: EventBatch, s: dict = Depends(session)):
    """Send events to the coach and return its reply."""
    for e in batch.events:
        img = e.get("image")
        if img and len(img.get("data", "")) > 7_000_000:  # ~5 MB photo
            raise HTTPException(413, "Photo too large")
    events_in = batch.events
    g = s.get("garmin_days") or {}
    if g:  # newest Garmin day not yet given to the coach goes first; the phone's own readings can still update it
        day = max(g)
        if s.get("garmin_sent") != (day, json.dumps(g[day], sort_keys=True)):
            events_in = [{"type": "wearable_sync", "time": "", "source": "garmin", "data": g[day]}, *events_in]
            s["garmin_sent"] = (day, json.dumps(g[day], sort_keys=True))
    try:
        return s["agent"].handle(batch.kind, events_in)
    except Exception as ex:  # don't leak details (or health data) in errors
        log.error("agent error: %s", type(ex).__name__)
        raise HTTPException(502, "The coach is unavailable right now. Please try again.") from None


# ---------------- Epic / SMART on FHIR medical records ----------------


def _page(msg: str) -> str:
    """The small page shown in the browser after an Epic or Garmin sign-in."""
    return (
        "<!doctype html><meta name=viewport content='width=device-width'>"
        f"<body style='font:18px system-ui;padding:24px'><p>{msg}</p><p>You can return to the BAM! app.</p>"
    )


# Configure with EPIC_FHIR_BASE (e.g. Epic's sandbox https://fhir.epic.com/interconnect-fhir-oauth/api/FHIR/R4),
# EPIC_CLIENT_ID and EPIC_REDIRECT_URI (this server's /records/epic/callback, https in production).
EPIC_PENDING: dict[str, dict] = {}  # state -> {verifier, cats, token, created}; memory only, 10 minutes


class RecordRequest(BaseModel):
    """Which health system to connect to."""

    cats: list[str] = Field(default_factory=lambda: list(fhir.RESOURCES), max_length=10)


def _epic() -> fhir.SmartClient:
    base, cid, redirect = (os.environ.get(k, "") for k in ("EPIC_FHIR_BASE", "EPIC_CLIENT_ID", "EPIC_REDIRECT_URI"))
    if not (base and cid and redirect):
        raise HTTPException(503, "Epic connection isn't configured on this server")
    return fhir.SmartClient(base, cid, redirect, os.environ.get("EPIC_CLIENT_SECRET") or None)


def _apply_record(s: dict, summary: dict) -> dict:
    """Restart the coach with the record merged into the profile (the app keeps its own history)."""
    p = fhir.merge_into_profile(s["base_profile"], summary)
    agent = make_agent()
    agent.start(p)
    s.update(agent=agent, profile=p, record=summary)
    return {"connected": True, "summary": summary}


@app.post("/records/epic/start", dependencies=[Depends(session)])  # must be signed in
def epic_start(req: RecordRequest, authorization: str = Header(default="")):
    """Start the Epic (SMART on FHIR) sign-in."""
    cats = [c for c in req.cats if c in fhir.RESOURCES]
    if not cats:
        raise HTTPException(400, "Choose at least one kind of record to share")
    try:
        url, pending = _epic().authorize_url(cats)
    except HTTPException:
        raise
    except Exception as ex:
        log.error("epic discovery failed: %s", type(ex).__name__)
        raise HTTPException(502, "Couldn't reach the health system. Please try again.") from None
    now = time.time()
    for k in [k for k, v in EPIC_PENDING.items() if now - v["created"] > 600]:
        EPIC_PENDING.pop(k, None)
    EPIC_PENDING[pending["state"]] = {**pending, "token": authorization.removeprefix("Bearer ").strip(), "created": now}
    return {"authorize_url": url}


@app.get("/records/epic/callback", response_class=HTMLResponse)
def epic_callback(state: str = "", code: str = "", error: str = ""):
    """Finish the Epic sign-in and import the record."""
    pend = EPIC_PENDING.pop(state, None)
    if error or not pend or time.time() - pend["created"] > 600:
        return _page("The connection was cancelled or timed out.")
    s = SESSIONS.get(pend["token"])
    if not s:
        return _page("Your BAM! session has ended. Please sign in again.")
    try:
        client = _epic()
        tok = client.exchange(code, pend["verifier"])
        resources = client.fetch(tok["access_token"], tok["patient"], pend["cats"])
        _apply_record(s, fhir.summarize(resources))  # the access token is dropped here, never stored
    except Exception as ex:
        log.error("epic import failed: %s", type(ex).__name__)
        return _page("Something went wrong reading your record. Nothing was saved.")
    return _page("Your medical record is connected.")


@app.post("/records/fhir")
def records_fhir(bundle: dict, s: dict = Depends(session)):
    """Import a FHIR R4 Bundle directly (testing, sandboxes, or a record the user exported)."""
    if bundle.get("resourceType") != "Bundle":
        raise HTTPException(400, "Expected a FHIR Bundle")
    return _apply_record(s, fhir.summarize(bundle))


@app.get("/records")
def records_get(s: dict = Depends(session)):
    """The imported medical record summary."""
    return {"connected": "record" in s, "summary": s.get("record")}


@app.delete("/records")
def records_delete(s: dict = Depends(session)):
    """Remove the imported record and restore the original profile."""
    base = s["base_profile"]
    agent = make_agent()
    agent.start(base)
    s.update(agent=agent, profile=base)
    s.pop("record", None)
    return {"connected": False}


# ---------------- Garmin (Cirqa band, watches): Health API ----------------
# Switched off until GARMIN_CLIENT_ID, GARMIN_CLIENT_SECRET, GARMIN_REDIRECT_URI and GARMIN_PUSH_SECRET are set (GARMIN.md).
GARMIN_PENDING: dict[str, dict] = {}  # state -> {verifier, token, created}
GARMIN_LINKS: dict[
    str, dict
] = {}  # Garmin user id -> {session, access, refresh, expires}. Memory only in the prototype.


def _garmin_on():
    if not garmin.configured() or not os.environ.get("GARMIN_PUSH_SECRET"):
        raise HTTPException(503, "Garmin connection isn't configured on this server")


@app.post("/wearables/garmin/start", dependencies=[Depends(session)])  # must be signed in
def garmin_start(authorization: str = Header(default="")):
    """Start the Garmin sign-in."""
    _garmin_on()
    url, pend = garmin.authorize_url()
    now = time.time()
    for k in [k for k, v in GARMIN_PENDING.items() if now - v["created"] > 600]:
        GARMIN_PENDING.pop(k, None)
    GARMIN_PENDING[pend["state"]] = {**pend, "token": authorization.removeprefix("Bearer ").strip(), "created": now}
    return {"authorize_url": url}


@app.get("/wearables/garmin/callback", response_class=HTMLResponse)
def garmin_callback(state: str = "", code: str = "", error: str = ""):
    """Finish the Garmin sign-in and link the account."""
    pend = GARMIN_PENDING.pop(state, None)
    if error or not pend or time.time() - pend["created"] > 600 or pend["token"] not in SESSIONS:
        return _page("The Garmin connection was cancelled or timed out.")
    try:
        tok = garmin.exchange(code, pend["verifier"])
        uid = garmin.user_id(tok["access_token"])
    except Exception as ex:
        log.error("garmin connect failed: %s", type(ex).__name__)
        return _page("Couldn't connect to Garmin. Nothing was saved.")
    GARMIN_LINKS[uid] = {
        "session": pend["token"],
        "access": tok["access_token"],
        "refresh": tok.get("refresh_token"),
        "expires": time.time() + float(tok.get("expires_in", 0) or 0),
    }
    SESSIONS[pend["token"]]["garmin_user"] = uid
    return _page("Garmin is connected. New data arrives after your next sync.")


def _garmin_store(uid: str, day: str, metrics: dict):
    link = GARMIN_LINKS.get(uid)
    s = SESSIONS.get(link["session"]) if link else None
    if not s or not day:
        return
    days = s.setdefault("garmin_days", {})
    days[day] = {**days.get(day, {}), **metrics}
    for old in sorted(days)[:-14]:  # keep two weeks
        days.pop(old)


@app.post("/wearables/garmin/push/{secret}")
def garmin_push(secret: str, body: dict):
    """Garmin's push/ping notifications. The secret in the URL stops strangers posting fake data."""
    want = os.environ.get("GARMIN_PUSH_SECRET", "")
    if not want or not secrets.compare_digest(secret, want):
        raise HTTPException(404)
    rows, pings, gone = garmin.parse_push(body)
    for uid, day, m in rows:
        _garmin_store(uid, day, m)
    for uid, url, kind in pings:
        link = GARMIN_LINKS.get(uid)
        if not link:
            continue
        try:
            if link["refresh"] and time.time() > link["expires"] - 60:
                t = garmin.refresh(link["refresh"])
                link.update(
                    access=t["access_token"],
                    refresh=t.get("refresh_token", link["refresh"]),
                    expires=time.time() + float(t.get("expires_in", 0) or 0),
                )
            for it in garmin.fetch_callback(url, link["access"]):
                _garmin_store(uid, str(it.get("calendarDate", "")), garmin.to_metrics(kind, it))
        except Exception as ex:
            log.error("garmin ping fetch failed: %s", type(ex).__name__)
    for uid in gone:  # the user disconnected us inside Garmin Connect
        link = GARMIN_LINKS.pop(uid, None)
        if link and link["session"] in SESSIONS:
            SESSIONS[link["session"]].pop("garmin_user", None)
    return {"ok": True}  # always 200, or Garmin retries


@app.get("/wearables/garmin")
def garmin_status(s: dict = Depends(session)):
    """Whether Garmin is linked, and the latest day synced."""
    days = s.get("garmin_days") or {}
    return {
        "connected": "garmin_user" in s,
        "latest_day": max(days) if days else None,
        "latest": days[max(days)] if days else None,
    }


@app.delete("/wearables/garmin")
def garmin_disconnect(s: dict = Depends(session)):
    """Unlink Garmin and delete its data."""
    link = GARMIN_LINKS.pop(s.pop("garmin_user", ""), None)
    s.pop("garmin_days", None)
    s.pop("garmin_sent", None)
    if link:
        try:
            garmin.deregister(link["access"])  # also tell Garmin to stop sending
        except Exception as ex:
            log.error("garmin deregister failed: %s", type(ex).__name__)
    return {"connected": False}


@app.delete("/session")
def delete_session(authorization: str = Header(default="")):
    """End the session and delete its data."""
    s = SESSIONS.pop(authorization.removeprefix("Bearer ").strip(), None)
    if s and s.get("garmin_user"):  # "delete my data" also disconnects Garmin
        link = GARMIN_LINKS.pop(s["garmin_user"], None)
        if link:
            try:
                garmin.deregister(link["access"])
            except Exception as ex:
                log.error("garmin deregister failed: %s", type(ex).__name__)
    return {"deleted": True}


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
