import Constants from 'expo-constants';
import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Platform } from 'react-native';
import { CoachApi, SessionExpired } from './api';
import { readToday } from './health';
import { EMPTY_MEMORY, learnMeal, planDay, type NudgeMemory, type Slot } from './nudges';
import { scheduleNudges, takeIgnored } from './reminders';
import * as storage from './storage';
import type { CheckIn, DaySummary, Flag, HealthSnapshot, MealEntry, Profile, ProteinHint, Settings, WeekSummary } from './types';

// During development on a phone, "localhost" is the phone itself. Point at the computer
// running the dev server instead (same machine as the coach server, port 8000).
function defaultApiUrl(): string {
  const configured = (Constants.expoConfig?.extra?.apiUrl as string) ?? 'http://localhost:8000';
  const devHost = Constants.expoConfig?.hostUri?.split(':')[0];
  if (__DEV__ && Platform.OS !== 'web' && devHost && configured.includes('localhost')) {
    return configured.replace('localhost', devHost);
  }
  return configured;
}

const DEFAULT_SETTINGS: Settings = {
  apiUrl: defaultApiUrl(),
  lockEnabled: false,
  reminderTimes: ['08:00', '12:45', '19:15'], // usual meal times: starting guesses until the app learns them
};

type Store = {
  ready: boolean;
  profile: Profile | null;
  settings: Settings;
  health: HealthSnapshot | null;
  checkins: CheckIn[];
  meals: MealEntry[];
  flags: Flag[];
  lastMessage: string;
  daySummary: DaySummary | null;
  history: DaySummary[];
  week: WeekSummary | null;
  busy: boolean;
  error: string | null;
  saveProfile(p: Profile): Promise<void>;
  saveSettings(s: Settings): Promise<void>;
  syncHealth(): Promise<void>;
  submitCheckin(emotion: string, pleasantness: number, energy: number, note: string): Promise<void>;
  submitMeal(uri: string, image: { media_type: string; data: string } | null, caption: string, hint?: ProteinHint, replaceLast?: boolean): Promise<MealEntry | null>;
  finishDay(): Promise<void>;
  weeklySummary(): Promise<void>;
  deleteAll(): Promise<void>;
};

const Ctx = createContext<Store | null>(null);

const hhmm = () => new Date().toTimeString().slice(0, 5);
const slotNow = () => {
  const h = new Date().getHours();
  return h < 10.5 ? 'breakfast' : h < 15 ? 'lunch' : h < 17.5 ? 'snack' : 'dinner';
};

export function StoreProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [health, setHealth] = useState<HealthSnapshot | null>(null);
  const [checkins, setCheckins] = useState<CheckIn[]>([]);
  const [meals, setMeals] = useState<MealEntry[]>([]);
  const [flags, setFlags] = useState<Flag[]>([]);
  const [lastMessage, setLastMessage] = useState('');
  const [daySummary, setDaySummary] = useState<DaySummary | null>(null);
  const [history, setHistory] = useState<DaySummary[]>([]);
  const [week, setWeek] = useState<WeekSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const api = useRef<CoachApi | null>(null);
  const healthSent = useRef(false);
  const nudgeMem = useRef<NudgeMemory>(EMPTY_MEMORY);

  useEffect(() => {
    (async () => {
      const [p, s, n] = await Promise.all([storage.load<Profile>('profile'), storage.load<Settings>('settings'), storage.load<NudgeMemory>('nudges')]);
      if (p) setProfile(p);
      const ignored = await takeIgnored().catch(() => 0);
      nudgeMem.current = { ...(n ?? EMPTY_MEMORY), ignoredInARow: (n?.ignoredInARow ?? 0) + ignored };
      await storage.save('nudges', nudgeMem.current);
      if (s) setSettings({ ...DEFAULT_SETTINGS, ...s });
      setReady(true);
    })();
  }, []);

  // Re-plan today's nudges whenever something is logged: anything already done gets no reminder.
  useEffect(() => {
    if (!ready || !profile) return;
    const plan = planDay(new Date(), nudgeMem.current, { meals: meals.map((m) => m.slot), checkins: checkins.length }, settings.reminderTimes);
    scheduleNudges(plan).catch(() => {});
  }, [ready, profile, meals, checkins.length, settings.reminderTimes]);

  // Get a coach session, starting (or restarting) one when needed.
  const call = useCallback(
    async <T,>(kind: 'reply' | 'meal' | 'day' | 'week', events: object[]): Promise<T> => {
      if (!profile) throw new Error('Set up your profile first');
      for (let attempt = 0; attempt < 2; attempt++) {
        if (!api.current) {
          api.current = new CoachApi(settings.apiUrl);
          await api.current.startSession(profile);
        }
        try {
          return await api.current.send<T>(kind, events);
        } catch (e) {
          if (e instanceof SessionExpired && attempt === 0) {
            api.current = null;
            continue;
          }
          throw e;
        }
      }
      throw new Error('Could not reach the coach');
    },
    [profile, settings.apiUrl],
  );

  const run = useCallback(async <T,>(fn: () => Promise<T>): Promise<T | null> => {
    setBusy(true);
    setError(null);
    try {
      return await fn();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong');
      return null;
    } finally {
      setBusy(false);
    }
  }, []);

  const addFlags = (f: Flag[] | undefined) => f?.length && setFlags((prev) => [...prev, ...f]);

  const store: Store = {
    ready, profile, settings, health, checkins, meals, flags, lastMessage, daySummary, history, week, busy, error,

    async saveProfile(p) {
      await storage.save('profile', p);
      setProfile(p);
      api.current = null; // new session with the updated profile
    },

    async saveSettings(s) {
      await storage.save('settings', s);
      setSettings(s);
      api.current = null;
    },

    async syncHealth() {
      await run(async () => {
        setHealth(await readToday());
        healthSent.current = false;
      });
    },

    async submitCheckin(emotion, pleasantness, energy, note) {
      await run(async () => {
        const time = hhmm();
        const events: object[] = [];
        if (health && !healthSent.current) {
          const { source: _s, steps: _st, ...morning } = health;
          events.push({ type: 'wearable_sync', time, data: morning });
          healthSent.current = true;
        }
        events.push({ type: 'checkin', time, emotion, pleasantness, energy, note });
        const out = await call<{ message_to_user: string; flags: Flag[] }>('reply', events);
        setCheckins((c) => [...c, { time, emotion, pleasantness, energy, note, reply: out.message_to_user }]);
        setLastMessage(out.message_to_user);
        addFlags(out.flags);
      });
    },

    async submitMeal(uri, image, caption, hint, replaceLast) {
      return run(async () => {
        const time = hhmm();
        const slot = slotNow();
        const out = await call<{ message_to_user: string; flags: Flag[]; items_seen: string[]; meal_estimate: MealEntry['estimate']; meal_score: number; needs_clarification?: boolean; clarify_question?: string }>(
          'meal', [{ type: 'meal_photo', time, slot, caption, ...(image ? { image } : {}), ...(hint ? { protein_hint: hint } : {}), ...(replaceLast ? { replaces_last: true } : {}) }]);
        const entry: MealEntry = { time, slot, uri, caption, items_seen: out.items_seen, estimate: out.meal_estimate, score: out.meal_score, message: out.message_to_user,
          ...(out.needs_clarification && !hint ? { clarify: out.clarify_question || 'What is this, and how much protein?' } : {}) };
        setMeals((m) => (replaceLast && m.length ? [...m.slice(0, -1), entry] : [...m, entry]));
        if (slot !== 'snack' && !replaceLast) {
          const [h, mi] = time.split(':').map(Number);
          nudgeMem.current = learnMeal(nudgeMem.current, slot as Slot, h * 60 + mi);
          await storage.save('nudges', nudgeMem.current);
        }
        setLastMessage(out.message_to_user);
        addFlags(out.flags);
        return entry;
      });
    },

    async finishDay() {
      await run(async () => {
        const data = health ? { steps: health.steps, sleep_hours: health.sleep_hours, resting_hr: health.resting_hr } : {};
        const out = await call<Omit<DaySummary, 'date'>>('day', [{ type: 'wearable_sync', time: hhmm(), data }]);
        const summary: DaySummary = { ...out, date: new Date().toISOString().slice(0, 10) };
        setDaySummary(summary);
        setHistory((h) => [summary, ...h]);
        setLastMessage(out.message_to_user);
        addFlags(out.flags);
        // start a fresh day
        setCheckins([]);
        setMeals([]);
        healthSent.current = false;
      });
    },

    async weeklySummary() {
      await run(async () => {
        const out = await call<WeekSummary>('week', [{ type: 'end_of_week', time: hhmm() }]);
        setWeek(out);
        addFlags(out.flags);
      });
    },

    async deleteAll() {
      await api.current?.endSession();
      api.current = null;
      await Promise.all([storage.remove('profile'), storage.remove('settings')]);
      setProfile(null);
      setSettings(DEFAULT_SETTINGS);
      setHealth(null);
      setCheckins([]);
      setMeals([]);
      setFlags([]);
      setHistory([]);
      setDaySummary(null);
      setWeek(null);
      setLastMessage('');
    },
  };

  return <Ctx.Provider value={store}>{children}</Ctx.Provider>;
}

export function useStore(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error('useStore outside StoreProvider');
  return s;
}
