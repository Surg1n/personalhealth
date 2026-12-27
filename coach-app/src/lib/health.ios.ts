// iPhone: Apple Health (HealthKit). Covers Apple Watch and most wearables that sync to Apple Health.
// Needs a development build (not Expo Go) and the HealthKit capability.
import AppleHealthKit, { HealthInputOptions, HealthKitPermissions, HealthValue } from 'react-native-health';
import { estimateRestingHr } from './restingHr';
import type { HealthSnapshot } from './types';

export const healthSourceName = 'Apple Health';

const P = AppleHealthKit.Constants.Permissions;
const permissions: HealthKitPermissions = {
  permissions: {
    read: [P.SleepAnalysis, P.StepCount, P.RestingHeartRate, P.HeartRate, P.HeartRateVariability, P.Weight, P.BodyFatPercentage],
    write: [],
  },
};

function call<T>(fn: (cb: (err: string, res: T) => void) => void): Promise<T | null> {
  return new Promise((resolve) => fn((err, res) => resolve(err ? null : res)));
}

export async function requestHealthAccess(): Promise<boolean> {
  const ok = await call<HealthValue>((cb) => AppleHealthKit.initHealthKit(permissions, cb));
  return ok !== null;
}

export async function readToday(): Promise<HealthSnapshot> {
  await requestHealthAccess();
  const now = new Date();
  const midnight = new Date(now);
  midnight.setHours(0, 0, 0, 0);
  const lastEvening = new Date(midnight.getTime() - 6 * 3600 * 1000); // 6 pm yesterday
  const since: HealthInputOptions = { startDate: lastEvening.toISOString(), endDate: now.toISOString() };

  const [sleep, steps, rhr, hrv, weight, fat] = await Promise.all([
    call<HealthValue[]>((cb) => AppleHealthKit.getSleepSamples(since, cb)),
    call<HealthValue>((cb) => AppleHealthKit.getStepCount({ date: now.toISOString() }, cb)),
    call<HealthValue>((cb) => AppleHealthKit.getRestingHeartRate(since, cb)),
    call<HealthValue[]>((cb) => AppleHealthKit.getHeartRateVariabilitySamples({ ...since, limit: 1, ascending: false }, cb)),
    call<HealthValue>((cb) => AppleHealthKit.getLatestWeight({ unit: 'gram' as never }, cb)),
    call<HealthValue>((cb) => AppleHealthKit.getLatestBodyFatPercentage({}, cb)),
  ]);

  // Sleep samples carry a stage name in `value`; count time asleep, not time in bed or awake.
  const asleepMs = (sleep ?? [])
    .filter((s) => !['INBED', 'AWAKE'].includes(String((s as unknown as { value: string }).value)))
    .reduce((ms, s) => ms + (new Date(s.endDate).getTime() - new Date(s.startDate).getTime()), 0);
  const hrvValue = hrv?.[0]?.value;

  // Some wearables (Garmin, e.g. the Cirqa) share heart rate but no resting value: work it out overnight.
  let restingHr = rhr?.value;
  if (restingHr == null) {
    const hr = await call<HealthValue[]>((cb) => AppleHealthKit.getHeartRateSamples({ ...since, ascending: true, limit: 5000 }, cb));
    restingHr = estimateRestingHr((hr ?? []).map((x) => ({ t: new Date(x.startDate).getTime(), bpm: x.value })));
  }

  return {
    source: healthSourceName,
    sleep_hours: asleepMs ? Math.round((asleepMs / 3.6e6) * 10) / 10 : undefined,
    steps: steps?.value != null ? Math.round(steps.value) : undefined,
    resting_hr: restingHr,
    hrv_ms: hrvValue != null ? Math.round(hrvValue < 1 ? hrvValue * 1000 : hrvValue) : undefined,
    weight_kg: weight?.value != null ? Math.round(weight.value / 100) / 10 : undefined,
    body_fat_pct: fat?.value,
  };
}
