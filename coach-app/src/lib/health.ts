// Default implementation (web preview): sample data, clearly labeled.
// On phones, Metro loads health.ios.ts (Apple Health) or health.android.ts (Health Connect) instead.
import type { HealthSnapshot } from './types';

export const healthSourceName = 'Sample data (web preview)';

export async function requestHealthAccess(): Promise<boolean> {
  return true;
}

export async function readToday(): Promise<HealthSnapshot> {
  const jitter = (base: number, spread: number) => Math.round((base + (Math.random() - 0.5) * spread) * 10) / 10;
  return {
    source: healthSourceName,
    sleep_hours: jitter(6.8, 1.2),
    steps: Math.round(jitter(7200, 3000)),
    resting_hr: jitter(62, 4),
    hrv_ms: jitter(45, 10),
    weight_kg: jitter(70, 0.6),
    body_fat_pct: jitter(24, 0.6),
  };
}
