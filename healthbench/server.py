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
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import agents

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
    SESSIONS[token] = {"agent": agent, "created": time.time()}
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


@app.delete("/session")
def delete_session(authorization: str = Header(default="")):
    SESSIONS.pop(authorization.removeprefix("Bearer ").strip(), None)
    return {"deleted": True}


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
