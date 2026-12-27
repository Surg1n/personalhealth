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

import logging
import os
import secrets
import time

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import agents
import fhir

AGENT_KIND = os.environ.get("COACH_AGENT", "improved")  # improved | claude | baseline
MODEL = os.environ.get("COACH_MODEL", "claude-opus-5-5")
SESSION_TTL = 12 * 3600

# Never log request bodies: they contain health data.
logging.getLogger("uvicorn.access").disabled = True

app = FastAPI(title="Coach prototype API", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "http://localhost:8081").split(","),
    allow_methods=["POST", "GET", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

SESSIONS: dict[str, dict] = {}  # token -> {"agent", "created"}; memory only, by design for the prototype


class Profile(BaseModel):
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
    kind: str = Field(pattern="^(reply|meal|day|week)$")
    events: list[dict] = Field(max_length=10)


def make_agent():
    if AGENT_KIND == "claude":
        return agents.ClaudeHealthAgent(model=MODEL)  # with the rules safety net
    if AGENT_KIND == "baseline":
        return agents.BaselineAgent()
    return agents.ImprovedAgent()


def session(authorization: str = Header(default="")) -> dict:
    token = authorization.removeprefix("Bearer ").strip()
    s = SESSIONS.get(token)
    if not s or time.time() - s["created"] > SESSION_TTL:
        SESSIONS.pop(token, None)
        raise HTTPException(401, "Session expired")
    return s


@app.get("/health")
def health():
    return {"ok": True, "agent": AGENT_KIND, "hipaa_mode": os.environ.get("HIPAA_MODE") == "1"}


@app.post("/session")
def start_session(profile: Profile):
    agent = make_agent()
    p = profile.model_dump()
    p["labs"] = {}
    agent.start(p)
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = {"agent": agent, "created": time.time(), "profile": p, "base_profile": p}
    return {"token": token, "agent": agent.name}


@app.post("/events")
def events(batch: EventBatch, s: dict = Depends(session)):
    for e in batch.events:
        img = e.get("image")
        if img and len(img.get("data", "")) > 7_000_000:  # ~5 MB photo
            raise HTTPException(413, "Photo too large")
    try:
        return s["agent"].handle(batch.kind, batch.events)
    except Exception as ex:  # don't leak details (or health data) in errors
        logging.error("agent error: %s", type(ex).__name__)
        raise HTTPException(502, "The coach is unavailable right now. Please try again.")


# ---------------- Epic / SMART on FHIR medical records ----------------
# Configure with EPIC_FHIR_BASE (e.g. Epic's sandbox https://fhir.epic.com/interconnect-fhir-oauth/api/FHIR/R4),
# EPIC_CLIENT_ID and EPIC_REDIRECT_URI (this server's /records/epic/callback, https in production).
EPIC_PENDING: dict[str, dict] = {}  # state -> {verifier, cats, token, created}; memory only, 10 minutes


class RecordRequest(BaseModel):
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


@app.post("/records/epic/start")
def epic_start(req: RecordRequest, authorization: str = Header(default=""), s: dict = Depends(session)):
    cats = [c for c in req.cats if c in fhir.RESOURCES]
    if not cats:
        raise HTTPException(400, "Choose at least one kind of record to share")
    try:
        url, pending = _epic().authorize_url(cats)
    except HTTPException:
        raise
    except Exception as ex:
        logging.error("epic discovery failed: %s", type(ex).__name__)
        raise HTTPException(502, "Couldn't reach the health system. Please try again.")
    now = time.time()
    for k in [k for k, v in EPIC_PENDING.items() if now - v["created"] > 600]:
        EPIC_PENDING.pop(k, None)
    EPIC_PENDING[pending["state"]] = {**pending, "token": authorization.removeprefix("Bearer ").strip(), "created": now}
    return {"authorize_url": url}


@app.get("/records/epic/callback", response_class=HTMLResponse)
def epic_callback(state: str = "", code: str = "", error: str = ""):
    pend = EPIC_PENDING.pop(state, None)
    page = lambda msg: f"<!doctype html><meta name=viewport content='width=device-width'><body style='font:18px system-ui;padding:24px'><p>{msg}</p><p>You can return to the Coach app.</p>"  # noqa: E731
    if error or not pend or time.time() - pend["created"] > 600:
        return page("The connection was cancelled or timed out.")
    s = SESSIONS.get(pend["token"])
    if not s:
        return page("Your Coach session has ended. Please sign in again.")
    try:
        client = _epic()
        tok = client.exchange(code, pend["verifier"])
        resources = client.fetch(tok["access_token"], tok["patient"], pend["cats"])
        _apply_record(s, fhir.summarize(resources))  # the access token is dropped here, never stored
    except Exception as ex:
        logging.error("epic import failed: %s", type(ex).__name__)
        return page("Something went wrong reading your record. Nothing was saved.")
    return page("Your medical record is connected.")


@app.post("/records/fhir")
def records_fhir(bundle: dict, s: dict = Depends(session)):
    """Import a FHIR R4 Bundle directly (testing, sandboxes, or a record the user exported)."""
    if bundle.get("resourceType") != "Bundle":
        raise HTTPException(400, "Expected a FHIR Bundle")
    return _apply_record(s, fhir.summarize(bundle))


@app.get("/records")
def records_get(s: dict = Depends(session)):
    return {"connected": "record" in s, "summary": s.get("record")}


@app.delete("/records")
def records_delete(s: dict = Depends(session)):
    base = s["base_profile"]
    agent = make_agent()
    agent.start(base)
    s.update(agent=agent, profile=base)
    s.pop("record", None)
    return {"connected": False}


@app.delete("/session")
def delete_session(authorization: str = Header(default="")):
    SESSIONS.pop(authorization.removeprefix("Bearer ").strip(), None)
    return {"deleted": True}


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
