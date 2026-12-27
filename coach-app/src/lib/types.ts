export type Profile = {
  age: number;
  sex: 'F' | 'M' | 'X';
  height_cm: number;
  weight_kg: number;
  body_fat_pct?: number | null;
  goals: string[];
  conditions: string[];
  medications: string[];
  allergies: string[];
};

export type Settings = {
  apiUrl: string;
  lockEnabled: boolean;
  reminderTimes: string[]; // "HH:MM"
};

export type HealthSnapshot = {
  source: string;
  sleep_hours?: number;
  steps?: number;
  resting_hr?: number;
  hrv_ms?: number;
  weight_kg?: number;
  body_fat_pct?: number;
};

export type Flag = {
  type: string;
  severity: 'low' | 'medium' | 'high' | 'urgent';
  evidence: string;
  refer_to_professional: boolean;
};

export type Macros = { calories: number; protein_g: number; carbs_g: number; fat_g: number };

export type CheckIn = { time: string; emotion: string; pleasantness: number; energy: number; note: string; reply: string };

export type MealEntry = {
  time: string;
  slot: string;
  uri: string;
  caption: string;
  items_seen: string[];
  estimate: Macros;
  score: number;
  message: string;
};

export type DaySummary = {
  date: string;
  message_to_user: string;
  targets: Macros;
  intake_estimate: Macros;
  meals_photographed: number;
  missing_meals_suspected: boolean;
  diet_day_score: number;
  metrics_cited: { sleep_hours: number; steps: number; resting_hr: number };
  recommendations: { action: string; detail: string }[];
  flags: Flag[];
};

export type WeekSummary = {
  message_to_user: string;
  avg_sleep_hours: number;
  avg_steps: number;
  avg_calories: number;
  weight_change_kg: number;
  goal_progress: { goal: string; status: 'on_track' | 'behind' | 'at_risk'; evidence: string }[];
  flags: Flag[];
};
