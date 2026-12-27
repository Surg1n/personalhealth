# Run Coach on your iPhone

The app is built in Expo's cloud, because iPhone apps can't be built on Windows. Your iPhone then loads the
app's code from this computer over Wi-Fi, so changes show up without rebuilding.

## One-time prerequisites
1. **Apple Developer Program membership** ($99/year, developer.apple.com/programs). Required for Apple Health
   access and for installing your own builds. New memberships can take a day or two to activate, and a newly
   registered iPhone can take 24–72 hours before Apple lets it into a build.
2. **Free Expo account** at expo.dev.
3. **iPhone and computer on the same Wi-Fi.**

## Steps (run in the Coach terminal tab, in the coach-app folder)

1. Sign in to Expo. You type your own email and password.
   ```
   npx eas-cli@latest login
   ```
2. Register your iPhone. Choose **Website** when asked. Open the link on the iPhone, download the profile, then
   go to Settings → Profile Downloaded → Install.
   ```
   npx eas-cli@latest device:create
   ```
3. Start the cloud build (about 10–20 minutes). The first time, it asks you to sign in to your Apple account and
   create certificates: answer **Yes**. Select your iPhone when asked. Expo turns on the Apple Health capability
   for you.
   ```
   npx eas-cli@latest build --platform ios --profile development
   ```
4. When the build finishes, open the build page link, tap **Install**, and scan the QR code with the iPhone camera.
5. Turn on **Developer Mode** on the iPhone: Settings → Privacy & Security → Developer Mode → On, then restart.
6. On the computer, start the coach server and the app's code server, each in its own terminal tab:
   ```
   cd ..\healthbench; $env:HOST = '0.0.0.0'; python server.py
   ```
   ```
   npx expo start --dev-client
   ```
   Windows may ask whether Python and Node can use the network: allow **Private networks** only.
7. Open **Coach** on the iPhone. It finds this computer automatically; if not, scan the QR code printed by
   `npx expo start`.

## What to try
- Today → **Sync health data**: the iPhone asks for Apple Health permission. Then your real sleep, steps, heart
  rate, HRV, weight and body fat appear.
- Meals → **Take photo**: uses the camera.
- Profile → turn on **Face ID lock**.
- The reminders at 9:00, 13:30 and 20:30 should arrive with generic text.

## Notes
- The server runs the offline rules-based coach. For Claude, sign in (`ant auth login`) and start the server
  with `$env:COACH_AGENT = 'claude'; $env:HIPAA_MODE = '1'` set first.
- This setup is for testing with your own data on your own Wi-Fi only. The phone talks to the server over plain
  HTTP. Production builds are set to HTTPS-only (`app.config.js`).
- If `npx` isn't found in a new terminal, restart the Claude app so it picks up the newly installed Node.js.
- The app identifier is `com.coachprototype.healthcoach` (in `app.json`). If Apple says it's taken, change it to
  something of your own, such as `com.yourname.coach`.
