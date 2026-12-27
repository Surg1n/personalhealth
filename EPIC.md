# Connecting Epic medical records

Coach can add a user's Epic record (conditions, medications, allergies, labs,
vital signs, imaging reports, immunizations) to their wearable, mood and meal
data. It uses **SMART on FHIR**, the standard way patient apps connect to Epic
(and to Cerner/Oracle, athena and most other US health systems).

## How it works

1. In the app, the user picks their health system and ticks what to share.
2. The app asks our server for a sign-in link (`POST /records/epic/start`).
3. The user signs in on **their hospital's own MyChart page**. Coach never sees
   their password. (OAuth 2 with PKCE: SMART App Launch, standalone patient launch.)
4. MyChart sends the user back to `GET /records/epic/callback`. The server swaps
   the one-time code for a short-lived, **read-only** token, reads the chosen
   FHIR resources, and then drops the token.
5. `healthbench/fhir.py` turns the record into a small summary with no names,
   record numbers, addresses or birth dates. The coach gets that summary, and
   the rules safety net uses the labs, conditions and allergies.

`POST /records/fhir` imports a FHIR Bundle directly (for testing, sandboxes or
an exported record). `GET /records` shows what is connected and
`DELETE /records` disconnects.

## Setup

1. Create a developer account at **https://fhir.epic.com** and register a
   *patient-facing* app (SMART on FHIR, R4). Request these read-only APIs:
   Patient, Condition, FamilyMemberHistory, MedicationRequest,
   AllergyIntolerance, Observation (labs and vital signs), DiagnosticReport,
   ImagingStudy and Immunization. Set the redirect URI to
   `https://<your-server>/records/epic/callback`.
2. Test against Epic's sandbox with its test patients:
   ```powershell
   $env:EPIC_FHIR_BASE = "https://fhir.epic.com/interconnect-fhir-oauth/api/FHIR/R4"
   $env:EPIC_CLIENT_ID = "<non-production client id>"
   $env:EPIC_REDIRECT_URI = "https://<your-server>/records/epic/callback"
   python healthbench/server.py
   ```
3. For real patients, each health system has its own FHIR base URL (Epic
   publishes the list), and the app must be activated for production. A
   confidential client also sets `EPIC_CLIENT_SECRET`.

## Before real patients

- HTTPS only, and a signed BAA with every vendor that stores or processes the
  record (hosting and the Claude API in HIPAA mode).
- Store any refresh token encrypted on the server, never on the phone. The
  prototype stores none and drops the access token after the import.
- Keep a consent record (what the user shared, and when) and an audit log of
  every import.
- Lab "goal" ranges in the demo are general adult targets. A clinician should
  review them, and the coach must never contradict the user's own doctor.

The laptop demo (`demo/index.html`) simulates this flow with a made-up record
for Alex. `demo/sim_alex.py` generates that record and 14 days of daily data.
