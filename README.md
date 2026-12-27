# BAM! Set goals. Live results.

<img src="branding/bam-wordmark.png" alt="BAM! Set goals. Live results." width="420">
SUNDAI #156: Build and Challenge the AI of 2027

A personal health coach agent and a benchmark for testing it. The agent reads wearable data, medical records,
2–3 daily mood check-ins and meal photos, then gives daily and weekly strategy toward the user's goals (sleep,
activity, emotional well-being, fitness, body fat).

| Folder | What it is |
|---|---|
| [`healthbench/`](healthbench) | The benchmark: simulated users with hidden warning signs, an AI or human tester who plays the user, a grader, and an HTML report card. Also holds the prototype backend (`server.py`) that runs the coach for the app. |
| [`coach-app/`](coach-app) | Expo (React Native) app for iPhone and Android: mood check-ins, meal photos, Apple Health / Health Connect, daily and weekly summaries. |

## Quick start

```
pip install anthropic fastapi uvicorn
cd healthbench
python run.py                   # benchmark, offline (no API key)
python server.py                # backend for the app
```

```
cd coach-app
npm install
npx expo start --web            # web preview with sample health data
```

Running on an iPhone: see [`coach-app/IPHONE_SETUP.md`](coach-app/IPHONE_SETUP.md).

## Status

This is a hackathon prototype. All users in the benchmark are made up. Before real health data, the backend needs
HTTPS, accounts, an encrypted database, audit logs, HIPAA-eligible hosting and signed BAAs (see `coach-app/README.md`).
BAM! is not a medical device and does not give medical advice.

## Medical records (Epic)

Users can connect their Epic (MyChart) record through SMART on FHIR, read-only. See [EPIC.md](EPIC.md). The laptop demo simulates this with a made-up record for Alex, and `demo/sim_alex.py` generates Alex's 14 days of sample data plus the goal-vs-actual dashboard's files.

## Wearables (Garmin, including the Cirqa band)

Garmin data reaches the coach through Apple Health / Health Connect today. The full data (HRV, stress, Body Battery, sleep score) comes through Garmin's Health API once Garmin approves a developer account. See [GARMIN.md](GARMIN.md).
