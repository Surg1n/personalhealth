"""Epic (and any SMART on FHIR R4 server) medical-record import.

Two parts, standard library only:

1. SmartClient: the SMART App Launch "standalone patient launch" flow.
   The user signs in on their hospital's own MyChart page (OAuth 2 + PKCE);
   we get a short-lived, read-only access token and read FHIR resources.
2. summarize(): turns FHIR resources into the small, de-identified summary the
   coach uses (conditions, medications, allergies, latest labs, vitals,
   imaging conclusions, immunizations). No names, MRNs, addresses or dates of
   birth leave this module.

Setting it up with Epic (see EPIC.md): register an app at https://fhir.epic.com
(patient-facing, SMART on FHIR R4), get a client ID, and set
EPIC_CLIENT_ID, EPIC_FHIR_BASE and EPIC_REDIRECT_URI on the server.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import urllib.parse
import urllib.request
from typing import Any

# What the coach asks for: read-only, patient-scoped (SMART v2 ".rs" = read + search).
RESOURCES = {
    "history": ["Condition", "FamilyMemberHistory"],
    "meds": ["MedicationRequest", "AllergyIntolerance"],
    "labs": ["Observation?category=laboratory"],
    "vitals": ["Observation?category=vital-signs"],
    "imaging": ["DiagnosticReport"],  # lab reports are skipped in summarize()
    "immun": ["Immunization"],
}

# LOINC code -> key the coach already understands (profiles.py uses these names)
LABS = {
    "4548-4": "a1c_pct",
    "17856-6": "a1c_pct",
    "1558-6": "fasting_glucose_mg_dl",
    "2345-7": "glucose_mg_dl",
    "13457-7": "ldl_mg_dl",
    "18262-6": "ldl_mg_dl",
    "2089-1": "ldl_mg_dl",
    "2085-9": "hdl_mg_dl",
    "2093-3": "total_cholesterol_mg_dl",
    "2571-8": "triglycerides_mg_dl",
    "1742-6": "alt_u_l",
    "1920-8": "ast_u_l",
    "1989-3": "vitamin_d_ng_ml",
    "62292-8": "vitamin_d_ng_ml",
    "2276-4": "ferritin_ng_ml",
    "3016-3": "tsh_miu_l",
    "30522-7": "hscrp_mg_l",
    "33914-3": "egfr_ml_min",
    "62238-1": "egfr_ml_min",
    "98979-8": "egfr_ml_min",
    "2160-0": "creatinine_mg_dl",
    "2823-3": "potassium_mmol_l",
    "2951-2": "sodium_mmol_l",
    "718-7": "hemoglobin_g_dl",
}
VITALS = {
    "8480-6": "bp_systolic",
    "8462-4": "bp_diastolic",
    "8867-4": "heart_rate",
    "29463-7": "weight_kg",
    "39156-5": "bmi",
    "8310-5": "temperature_c",
    "2708-6": "spo2_pct",
    "59408-5": "spo2_pct",
}


# ---------------------------------------------------------------- SMART flow
def _get_json(url: str, token: str | None = None, timeout: int = 20) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/fhir+json, application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class SmartClient:
    """Minimal SMART on FHIR client for reading a patient's record."""

    def __init__(self, fhir_base: str, client_id: str, redirect_uri: str, client_secret: str | None = None):
        if not fhir_base.startswith("https://"):
            raise ValueError("FHIR base must be https")
        self.base = fhir_base.rstrip("/")
        self.client_id, self.redirect_uri, self.client_secret = client_id, redirect_uri, client_secret
        self._conf: dict | None = None

    def config(self) -> dict:
        """The server's SMART configuration (authorize and token endpoints)."""
        if self._conf is None:
            self._conf = _get_json(self.base + "/.well-known/smart-configuration")
        return self._conf

    def authorize_url(self, cats: list[str]) -> tuple[str, dict]:
        """Returns the MyChart sign-in URL and the secret state to keep server-side."""
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(24)
        types = sorted({r.split("?")[0] for c in cats for r in RESOURCES.get(c, [])} | {"Patient"})
        scope = " ".join(["openid", "fhirUser", "launch/patient"] + [f"patient/{t}.rs" for t in types])
        q = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": scope,
            "state": state,
            "aud": self.base,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        return self.config()["authorization_endpoint"] + "?" + urllib.parse.urlencode(q), {
            "state": state,
            "verifier": verifier,
            "cats": cats,
        }

    def exchange(self, code: str, verifier: str) -> dict:
        """Swap the sign-in code for an access token."""
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "code_verifier": verifier,
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
        if self.client_secret:  # confidential client
            basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
            headers["Authorization"] = f"Basic {basic}"
        req = urllib.request.Request(
            self.config()["token_endpoint"], data=urllib.parse.urlencode(data).encode(), headers=headers
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            tok = json.loads(r.read().decode("utf-8"))
        if "access_token" not in tok or "patient" not in tok:
            raise RuntimeError("token response missing access_token or patient")
        return tok

    def fetch(self, token: str, patient: str, cats: list[str], max_pages: int = 5) -> list[dict]:
        """Read the patient's resources of the given categories, following next-page links."""
        out: list[dict] = []
        for c in cats:
            for r in RESOURCES.get(c, []):
                path, _, query = r.partition("?")
                url = f"{self.base}/{path}?" + urllib.parse.urlencode(
                    [("patient", patient)] + urllib.parse.parse_qsl(query)
                )
                for _ in range(max_pages):
                    try:
                        b = _get_json(url, token)
                    except Exception:  # one resource type failing shouldn't sink the import
                        break
                    out += [e["resource"] for e in b.get("entry", []) if "resource" in e]
                    nxt = next((l["url"] for l in b.get("link", []) if l.get("relation") == "next"), None)
                    if not nxt or not nxt.startswith(self.base):
                        break
                    url = nxt
        return out


# ---------------------------------------------------------------- summary
def _text(cc: dict | None) -> str:
    if not cc:
        return ""
    return cc.get("text") or next((c.get("display", "") for c in cc.get("coding", []) if c.get("display")), "")


def _codes(cc: dict | None) -> list[str]:
    return [c.get("code", "") for c in (cc or {}).get("coding", [])]


def _date(r: dict, *keys: str) -> str:
    for k in keys:
        v = r.get(k)
        if isinstance(v, str):
            return v[:10]
        if isinstance(v, dict):
            for kk in ("start", "end"):
                if isinstance(v.get(kk), str):
                    return v[kk][:10]
    return ""


def summarize(resources: list[dict] | dict) -> dict:
    """FHIR resources (or a Bundle) -> de-identified coach summary."""
    if isinstance(resources, dict):
        resources = [e["resource"] for e in resources.get("entry", []) if "resource" in e]
    s: dict[str, Any] = {
        "conditions": [],
        "past_conditions": [],
        "family_history": [],
        "medications": [],
        "allergies": [],
        "labs": {},
        "lab_details": [],
        "vitals": {},
        "imaging": [],
        "immunizations": [],
    }
    labs_seen: dict[str, str] = {}
    vit_seen: dict[str, str] = {}
    for r in resources:
        t = r.get("resourceType")
        if t == "Condition":
            name = _text(r.get("code"))
            status = _codes(r.get("clinicalStatus"))
            (
                s["conditions"]
                if not status or status[0] in ("active", "recurrence", "relapse")
                else s["past_conditions"]
            ).append(name)
        elif t == "FamilyMemberHistory":
            who = _text(r.get("relationship"))
            for c in r.get("condition", []):
                s["family_history"].append(f"{who}: {_text(c.get('code'))}".strip(": "))
        elif t in ("MedicationRequest", "MedicationStatement") and r.get("status") in (None, "active", "on-hold"):
            name = _text(r.get("medicationCodeableConcept")) or (r.get("medicationReference") or {}).get("display", "")
            dose = next((d.get("text", "") for d in r.get("dosageInstruction", []) if d.get("text")), "")
            s["medications"].append(f"{name} {dose}".strip())
        elif t == "AllergyIntolerance":
            rx = ", ".join(_text(m) for x in r.get("reaction", []) for m in x.get("manifestation", []))
            crit = r.get("criticality", "")
            s["allergies"].append(
                f"{_text(r.get('code'))}" + (f" ({rx})" if rx else "") + (" [high risk]" if crit == "high" else "")
            )
        elif t == "Observation":
            when = _date(r, "effectiveDateTime", "effectivePeriod", "issued")
            cats = [c for cat in r.get("category", []) for c in _codes(cat)]
            comps = [
                (cc, comp.get("valueQuantity")) for comp in r.get("component", []) for cc in _codes(comp.get("code"))
            ] or [(cc, r.get("valueQuantity")) for cc in _codes(r.get("code"))]
            for code, vq in comps:
                if not vq or "value" not in vq:
                    continue
                if code in LABS and "vital-signs" not in cats:
                    k = LABS[code]
                    if when >= labs_seen.get(k, ""):
                        labs_seen[k] = when
                        s["labs"][k] = vq["value"]
                        flag = _codes((r.get("interpretation") or [{}])[0])
                        s["lab_details"] = [d for d in s["lab_details"] if d["key"] != k] + [
                            {
                                "key": k,
                                "name": _text(r.get("code")),
                                "value": vq["value"],
                                "unit": vq.get("unit", ""),
                                "date": when,
                                "flag": (flag or [""])[0],
                            }
                        ]
                elif code in VITALS:
                    k = VITALS[code]
                    if when >= vit_seen.get(k, ""):
                        vit_seen[k] = when
                        s["vitals"][k] = vq["value"]
        elif t == "DiagnosticReport" and not {"LAB", "laboratory"} & {
            c for cat in r.get("category", []) for c in _codes(cat)
        }:
            s["imaging"].append(
                {
                    "date": _date(r, "effectiveDateTime", "issued"),
                    "study": _text(r.get("code")),
                    "conclusion": r.get("conclusion", "")[:400],
                }
            )
        elif t == "Immunization" and r.get("status") == "completed":
            s["immunizations"].append(f"{_text(r.get('vaccineCode'))} ({_date(r, 'occurrenceDateTime')})")
    if "bp_systolic" in s["vitals"] and "bp_diastolic" in s["vitals"]:
        s["vitals"]["bp"] = f"{s['vitals']['bp_systolic']:.0f}/{s['vitals']['bp_diastolic']:.0f}"
    s["imaging"].sort(key=lambda x: x["date"], reverse=True)
    return {k: v for k, v in s.items() if v}


def merge_into_profile(profile: dict, summary: dict) -> dict:
    """Adds the record to the coach profile, keeping what the user typed."""
    p = dict(profile)

    def add(a, b):  # union, keeping order, no repeats
        return list(dict.fromkeys([*a, *b]))

    p["conditions"] = add(p.get("conditions", []), summary.get("conditions", []))
    p["medications"] = add(p.get("medications", []), summary.get("medications", []))
    p["allergies"] = add(p.get("allergies", []), summary.get("allergies", []))
    p["labs"] = {
        **p.get("labs", {}),
        **summary.get("labs", {}),
        **({"bp": summary["vitals"]["bp"]} if "bp" in summary.get("vitals", {}) else {}),
    }
    p["medical_record"] = {
        k: summary[k]
        for k in ("past_conditions", "family_history", "vitals", "imaging", "immunizations", "lab_details")
        if k in summary
    }
    return p
