// Reminders are phone-only; the web preview skips them.
import type { Nudge } from './nudges';

export const MOOD_ACTIONS = [
  { id: 'joyful', title: '😄 Great', pleasantness: 1.5, energy: 1.5 },
  { id: 'calm', title: '😌 Calm', pleasantness: 1.5, energy: -1.5 },
  { id: 'tired', title: '😩 Tired', pleasantness: -1.5, energy: -1.5 },
  { id: 'stressed', title: '😤 Stressed', pleasantness: -1.5, energy: 1.5 },
];

export async function scheduleNudges(_plan: Nudge[]): Promise<boolean> {
  return false;
}

export async function takeIgnored(): Promise<number> {
  return 0;
}

export function onNudgeResponse(_cb: (r: { action: string; slot: string }) => void) {
  return () => {};
}
