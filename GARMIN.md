# Connecting Garmin (Cirqa band and Garmin watches)

There are two ways Garmin data reaches the coach.

## 1. Through the phone (works today, nothing to set up)

In the Garmin Connect app, the user turns on sharing with **Apple Health** (iPhone) or
**Health Connect** (Android). The coach app reads these from there:

| Data | Through the phone |
|---|---|
| Steps, sleep, weight, body fat | Yes |
| Resting heart rate | Yes. If Garmin doesn't share it, the app works it out from overnight heart rate (lowest 30-minute average) |
| HRV, stress, Body Battery, sleep score | No: Garmin keeps these in its own app |

## 2. Directly from Garmin (full data, needs Garmin's approval)

This uses Garmin's **Health API** from the Garmin Connect Developer Program. The user taps
"Connect Garmin", signs in on Garmin's own page (Coach never sees the password), and Garmin then
sends their daily summaries to the server: steps, resting heart rate, sleep and sleep score,
overnight HRV, stress and Body Battery. The code is in `healthbench/garmin.py`, with endpoints in
`healthbench/server.py`. It stays switched off until the settings below are filled in.

### Steps

1. **Apply** to the Garmin Connect Developer Program (search "Garmin Connect Developer Program").
   Garmin reviews each application. It is meant for businesses and apps, and the review takes a while.
   Ask for the **Health API**.
2. Once approved, create an app in Garmin's developer portal to get a **client ID and secret**.
   Set the redirect URL to `https://<your-server>/wearables/garmin/callback`.
3. In the portal, set the **push** notification URL for dailies, sleeps, HRV, stress details,
   body composition and deregistrations to
   `https://<your-server>/wearables/garmin/push/<a long random secret>`.
4. Set these on the server, then restart it:
   ```powershell
   $env:GARMIN_CLIENT_ID = "<client id>"
   $env:GARMIN_CLIENT_SECRET = "<client secret>"
   $env:GARMIN_REDIRECT_URI = "https://<your-server>/wearables/garmin/callback"
   $env:GARMIN_PUSH_SECRET = "<the same long random secret>"
   ```
5. **Check the addresses.** `garmin.py` defaults to Garmin's OAuth 2.0 sign-in, token and API
   addresses as I understand them. Compare them with the docs Garmin gives you after approval, and
   override them if they differ with `GARMIN_AUTH_URL`, `GARMIN_TOKEN_URL` and `GARMIN_API_BASE`.

Never put the client secret in the phone app or in this repository.

### Endpoints

| Endpoint | What it does |
|---|---|
| `POST /wearables/garmin/start` | Returns the Garmin sign-in link for the signed-in user |
| `GET /wearables/garmin/callback` | Garmin sends the user back here; links their Garmin account |
| `POST /wearables/garmin/push/<secret>` | Garmin delivers daily data here (or a link to it) |
| `GET /wearables/garmin` | Is Garmin connected, and the latest day's numbers |
| `DELETE /wearables/garmin` | Disconnects and tells Garmin to stop sending |

The newest Garmin day is passed to the coach before the user's next message, so its advice can use
HRV, stress and Body Battery.

### Before real users

- The prototype keeps Garmin links and tokens in memory only. A real server stores them encrypted
  and deletes them when the user disconnects (done here) or deletes their account (done here).
- HTTPS, a signed BAA with your hosting provider, and an audit log, as for the rest of the health data.
- Garmin's API agreement has its own rules on how the data may be used and displayed: follow them.
