// Smart nudges: local notifications scheduled on the phone (no server, no push service).
// The text is deliberately generic: nothing about the user's health appears on the lock screen.
import * as Notifications from 'expo-notifications';
import type { Nudge } from './nudges';

export const MOOD_ACTIONS = [
  { id: 'joyful', title: '😄 Great', pleasantness: 1.5, energy: 1.5 },
  { id: 'calm', title: '😌 Calm', pleasantness: 1.5, energy: -1.5 },
  { id: 'tired', title: '😩 Tired', pleasantness: -1.5, energy: -1.5 },
  { id: 'stressed', title: '😤 Stressed', pleasantness: -1.5, energy: 1.5 },
];

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldPlaySound: false,
    shouldSetBadge: false,
    shouldShowBanner: true,
    shouldShowList: true,
  }),
});

let categoriesReady = false;
async function ensureCategories() {
  if (categoriesReady) return;
  // One-tap mood: answer straight from the notification, without opening the app.
  const moods = MOOD_ACTIONS.map((m) => ({ identifier: m.id, buttonTitle: m.title, options: { opensAppToForeground: false } }));
  await Notifications.setNotificationCategoryAsync('mood', moods);
  await Notifications.setNotificationCategoryAsync('meal+mood', [
    { identifier: 'snap', buttonTitle: '📸 Snap meal', options: { opensAppToForeground: true } },
    ...moods.slice(0, 3),
  ]);
  categoriesReady = true;
}

/** Replace all scheduled nudges with today's plan (called on app open and after each log). */
export async function scheduleNudges(plan: Nudge[]): Promise<boolean> {
  const perm = await Notifications.getPermissionsAsync();
  const granted = perm.granted || (perm.canAskAgain && (await Notifications.requestPermissionsAsync()).granted);
  if (!granted) return false;
  await ensureCategories();
  await Notifications.cancelAllScheduledNotificationsAsync();
  for (const n of plan) {
    await Notifications.scheduleNotificationAsync({
      content: { title: n.title, body: n.body, categoryIdentifier: n.kind === 'meal' ? undefined : n.kind, data: { slot: n.slot, kind: n.kind } },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date: n.at },
    });
  }
  return true;
}

/** Nudges still sitting unanswered in the notification list count as ignored; clears them. */
export async function takeIgnored(): Promise<number> {
  const shown = await Notifications.getPresentedNotificationsAsync();
  await Notifications.dismissAllNotificationsAsync();
  return shown.length;
}

/** Calls back when the user taps a mood button on a notification, or opens a meal nudge. */
export function onNudgeResponse(cb: (r: { action: string; slot: string }) => void) {
  const sub = Notifications.addNotificationResponseReceivedListener((resp) => {
    const slot = String(resp.notification.request.content.data?.slot ?? '');
    cb({ action: resp.actionIdentifier, slot });
  });
  return () => sub.remove();
}
