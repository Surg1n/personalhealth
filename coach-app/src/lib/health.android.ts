// Android: Health Connect. Covers Samsung Health, Fitbit, Wear OS, Oura and others that write to it.
// Needs a development build (not Expo Go) and Google Play's Health Connect declaration for release.
import { aggregateRecord, getSdkStatus, initialize, readRecords, requestPermission, SdkAvailabilityStatus } from 'react-native-health-connect';
import { estimateRestingHr } from './restingHr';
import type { HealthSnapshot } from './types';

export const healthSourceName = 'Health Connect';

const READ = ['Steps', 'SleepSession', 'RestingHeartRate', 'HeartRate', 'HeartRateVariabilityRmssd', 'Weight', 'BodyFat'] as const;

export async function requestHealthAccess(): Promise<boolean> {
  if ((await getSdkStatus()) !== SdkAvailabilityStatus.SDK_AVAILABLE) return false;
  if (!(await initialize())) return false;
  const granted = await requestPermission(READ.map((recordType) => ({ accessType: 'read' as const, recordType })));
  return granted.length > 0;
}

async function latest<T>(recordType: (typeof READ)[number], startTime: string, endTime: string): Promise<T | undefined> {
  try {
    const r = await readRecords(recordType, { timeRangeFilter: { operator: 'between', startTime, endTime }, ascendingOrder: false, pageSize: 1 });
    return r.records[0] as T | undefined;
  } catch {
    return undefined;
  }
}

export async function readToday(): Promise<HealthSnapshot> {
  if (!(await requestHealthAccess())) return { source: `${healthSourceName} (unavailable)` };
  const now = new Date();
  const midnight = new Date(now);
  midnight.setHours(0, 0, 0, 0);
  const lastEvening = new Date(midnight.getTime() - 6 * 3600 * 1000).toISOString();
  const monthAgo = new Date(now.getTime() - 30 * 24 * 3600 * 1000).toISOString();
  const end = now.toISOString();

  const steps = await aggregateRecord({ recordType: 'Steps', timeRangeFilter: { operator: 'between', startTime: midnight.toISOString(), endTime: end } }).catch(() => null);
  const sleep = await readRecords('SleepSession', { timeRangeFilter: { operator: 'between', startTime: lastEvening, endTime: end } }).catch(() => null);
  const sleepMs = (sleep?.records ?? []).reduce((ms, s) => ms + (new Date(s.endTime).getTime() - new Date(s.startTime).getTime()), 0);
  const rhr = await latest<{ beatsPerMinute: number }>('RestingHeartRate', lastEvening, end);
  // Some wearables (Garmin, e.g. the Cirqa) share heart rate but no resting value: work it out overnight.
  let restingHr = rhr?.beatsPerMinute;
  if (restingHr == null) {
    const hr = await readRecords('HeartRate', { timeRangeFilter: { operator: 'between', startTime: lastEvening, endTime: end }, pageSize: 1000 }).catch(() => null);
    restingHr = estimateRestingHr((hr?.records ?? []).flatMap((r) => r.samples.map((x) => ({ t: new Date(x.time).getTime(), bpm: x.beatsPerMinute }))));
  }
  const hrv = await latest<{ heartRateVariabilityMillis: number }>('HeartRateVariabilityRmssd', lastEvening, end);
  const weight = await latest<{ weight: { inKilograms?: number; value?: number } }>('Weight', monthAgo, end);
  const fat = await latest<{ percentage: number }>('BodyFat', monthAgo, end);

  return {
    source: healthSourceName,
    sleep_hours: sleepMs ? Math.round((sleepMs / 3.6e6) * 10) / 10 : undefined,
    steps: steps?.COUNT_TOTAL,
    resting_hr: restingHr,
    hrv_ms: hrv ? Math.round(hrv.heartRateVariabilityMillis) : undefined,
    weight_kg: weight ? Math.round(((weight.weight.inKilograms ?? weight.weight.value) ?? 0) * 10) / 10 : undefined,
    body_fat_pct: fat?.percentage,
  };
}
