// Smart nudges: when to remind the user to log a meal photo or a mood, using simple behavioural rules.
// - Timing: ~25 minutes after the user's usual meal time (learned from their own logs), when the meal is
//   fresh in memory and they're no longer busy eating. Prompts anchored to an existing habit work best.
// - Bundling: one ping can ask for a meal photo and a mood together, so at most 3 a day.
// - Respect: nothing if it's already logged, nothing in quiet hours, fewer pings if they're being ignored.
// - Low effort: mood answers are one tap from the notification itself (no need to open the app).
// - Privacy: the text never mentions health details, because it shows on the lock screen.

export type Slot = 'breakfast' | 'lunch' | 'dinner';
export type NudgeMemory = { mealMinutes: Record<Slot, number[]>; ignoredInARow: number };
export type Nudge = { at: Date; slot: Slot | 'mood'; kind: 'meal' | 'mood' | 'meal+mood'; title: string; body: string };

export const EMPTY_MEMORY: NudgeMemory = { mealMinutes: { breakfast: [], lunch: [], dinner: [] }, ignoredInARow: 0 };
const DEFAULT_MIN: Record<Slot, number> = { breakfast: 8 * 60, lunch: 12 * 60 + 45, dinner: 19 * 60 + 15 };
const QUIET_START = 21 * 60 + 30;
const QUIET_END = 7 * 60 + 30;
const LINES: Record<Nudge['kind'], [string, string][]> = {
  'meal+mood': [['Morning! ☀️', 'Snap breakfast and tap how you feel.'], ['Dinner time 🍽️', 'Last photo of the day, plus your mood.']],
  meal: [['Lunch done? 🥗', 'Snap it before it’s a memory.'], ['Quick photo?', 'One snap keeps your day complete.']],
  mood: [['Quick vibe check', 'One tap. That’s it.'], ['How’s it going?', 'Tap a face to check in.']],
};

const median = (xs: number[]) => { const s = [...xs].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : NaN; };

/** Remember when a meal was logged (minutes since midnight), keeping the last 10 per meal. */
export function learnMeal(mem: NudgeMemory, slot: Slot, minutes: number): NudgeMemory {
  return { ignoredInARow: 0, mealMinutes: { ...mem.mealMinutes, [slot]: [...mem.mealMinutes[slot], minutes].slice(-10) } };
}

const SLOTS: Slot[] = ['breakfast', 'lunch', 'dinner'];
const toMin = (hhmm?: string) => { const [h, m] = (hhmm ?? '').split(':').map(Number); return Number.isFinite(h) && Number.isFinite(m) ? h * 60 + m : NaN; };

/** Usual meal time: learned from the user's own logs, else their meal times from settings, else a typical time. */
export function usualMinute(mem: NudgeMemory, slot: Slot, guesses: string[] = []): number {
  const m = median(mem.mealMinutes[slot]);
  if (Number.isFinite(m)) return m;
  const g = toMin(guesses[SLOTS.indexOf(slot)]);
  return Number.isFinite(g) ? g : DEFAULT_MIN[slot];
}

/** Today's remaining nudges, given what is already logged. */
export function planDay(now: Date, mem: NudgeMemory, logged: { meals: string[]; checkins: number }, guesses: string[] = []): Nudge[] {
  const at = (min: number) => { const d = new Date(now); d.setHours(Math.floor(min / 60), min % 60, 0, 0); return d; };
  const pick = (k: Nudge['kind'], i: number) => LINES[k][i % LINES[k].length];
  const ok = (min: number) => min >= QUIET_END && min < QUIET_START;
  const out: Nudge[] = [];
  const b = usualMinute(mem, 'breakfast', guesses) + 25, l = usualMinute(mem, 'lunch', guesses) + 25, d = usualMinute(mem, 'dinner', guesses) + 25;
  if (!logged.meals.includes('breakfast') || logged.checkins < 1) out.push({ at: at(b), slot: 'breakfast', kind: logged.checkins < 1 ? 'meal+mood' : 'meal', ...t(pick(logged.checkins < 1 ? 'meal+mood' : 'meal', 0)) });
  if (!logged.meals.includes('lunch')) out.push({ at: at(l), slot: 'lunch', kind: 'meal', ...t(pick('meal', 0)) });
  // afternoon mood check only when the morning one was missed, halfway between lunch and dinner
  if (logged.checkins < 1) out.push({ at: at(Math.round((l + d) / 2)), slot: 'mood', kind: 'mood', ...t(pick('mood', 0)) });
  if (!logged.meals.includes('dinner') || logged.checkins < 2) out.push({ at: at(d), slot: 'dinner', kind: logged.checkins < 2 ? 'meal+mood' : 'meal', ...t(pick('meal+mood', 1)) });
  const max = mem.ignoredInARow >= 4 ? 1 : mem.ignoredInARow >= 2 ? 2 : 3; // back off when ignored
  // a late usual time moves to just before quiet hours instead of being dropped
  for (const n of out) if (n.at.getHours() * 60 + n.at.getMinutes() >= QUIET_START) n.at = at(QUIET_START - 15);
  let due = out.filter((n) => n.at > now && ok(n.at.getHours() * 60 + n.at.getMinutes()));
  // over the cap: the optional afternoon mood check goes first, then the latest ones
  if (due.length > max) due = due.filter((n) => n.kind !== 'mood');
  return due.slice(0, max);
}
function t([title, body]: [string, string]) { return { title, body }; }
