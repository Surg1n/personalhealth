// Resting heart rate from raw heart-rate readings, for wearables that share heart rate but not a
// resting value (e.g. Garmin, including the Cirqa band, via Garmin Connect -> Apple Health / Health Connect).
// Method: the lowest 30-minute average overnight, the usual way resting heart rate is estimated.

export type HrSample = { t: number; bpm: number }; // t = milliseconds since 1970

export function estimateRestingHr(samples: HrSample[], windowMin = 30): number | undefined {
  const s = samples.filter((x) => x.bpm >= 30 && x.bpm <= 200 && Number.isFinite(x.t)).sort((a, b) => a.t - b.t);
  if (s.length < 20) return undefined; // too few readings to trust
  const w = windowMin * 60_000;
  let best = Infinity;
  let sum = 0;
  let start = 0;
  for (let end = 0; end < s.length; end++) {
    sum += s[end].bpm;
    while (s[end].t - s[start].t > w) sum -= s[start++].bpm;
    const n = end - start + 1;
    // only count windows that are mostly filled, so one low reading can't win on its own
    if (n >= 5 && s[end].t - s[start].t >= w * 0.6) best = Math.min(best, sum / n);
  }
  return Number.isFinite(best) ? Math.round(best) : undefined;
}
