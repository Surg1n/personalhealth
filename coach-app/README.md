# Coach: phone app prototype (iPhone + Android)

One Expo (React Native) codebase for iPhone and Android, talking to the coach backend in `../healthbench/server.py`.

## Screens
- **Onboarding:** not-medical-advice notice and consent, goals, body stats, conditions, medications and allergies. No name is collected.
- **Today:** health data (sleep, steps, resting HR, HRV, weight, body fat), progress for the day, coach messages, warning banner, "Finish my day" with the daily summary.
- **Check in:** mood meter with 24 emotion words (energy × pleasantness) and an optional note.
- **Meals:** take or choose a photo plus an optional caption. Shows the estimated calories, macros and score against your targets, and today's meals.
- **Progress:** weekly summary (averages, weight change, status for each goal) and past daily summaries.
- **Profile:** edit profile, reminder times, Face ID / fingerprint lock, server address, delete all data.

## Where health data comes from
| Platform | Source | File |
|---|---|---|
| iPhone | Apple Health (HealthKit) via `react-native-health` | `src/lib/health.ios.ts` |
| Android | Health Connect via `react-native-health-connect` | `src/lib/health.android.ts` |
| Web preview | Sample data, labeled as such | `src/lib/health.ts` |

## Security choices in the prototype
- The phone never holds an AI key. All AI calls go through the backend.
- Profile and settings are stored in the iOS Keychain / Android Keystore (`expo-secure-store`, this-device-only).
- Optional biometric lock on launch and after 5 minutes in the background.
- Reminders are local notifications with generic text: no health details on the lock screen and no push service involved.
- Meal photos are not saved to the camera roll, and location data (EXIF) is not read.
- Android cloud backup is turned off (`allowBackup: false`).
- The web preview keeps data in session storage. It's for demos only, not real users.

## Run
```
cd ../healthbench && python server.py           # backend (offline rules agent)
cd coach-app && npx expo start --web            # web preview at http://localhost:8081
```
The coach backend with Claude, in HIPAA mode (only HIPAA-eligible API features):
```
COACH_AGENT=claude HIPAA_MODE=1 python server.py
```

## On a real phone
Apple Health and Health Connect need a development build (Expo Go can't load them):
```
npx eas-cli@latest build --profile development --platform ios       # or android
```
- **iPhone:** needs an Apple Developer account and the HealthKit capability.
- **Android:** needs Android 8+ with Health Connect installed.
- **Server address:** set it in Profile to your computer's network address (for example `http://192.168.1.20:8000`) and run the server with `HOST=0.0.0.0`.

## Before real users (not done in the prototype)
- HTTPS everywhere, real accounts with MFA, and an encrypted database instead of server memory.
- Audit logs, hosting on HIPAA-eligible services under a BAA, and a signed BAA with the AI provider.
- Privacy policy, App Store / Google Play health-data declarations, and a security review.
- Today's check-ins and meals live in app memory and are lost when the app restarts. Store them encrypted on the device or server.
