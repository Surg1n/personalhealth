import { Redirect, Tabs, useRouter } from 'expo-router';
import { useEffect } from 'react';
import { ColorValue, Text } from 'react-native';
import { MOOD_ACTIONS, onNudgeResponse } from '../../lib/reminders';
import { useStore } from '../../lib/store';
import { colors } from '../../lib/theme';

function TabIcon({ glyph, color }: { glyph: string; color: ColorValue }) {
  return <Text style={{ fontSize: 20, color }}>{glyph}</Text>;
}
const icon = (glyph: string) => function Icon({ color }: { color: ColorValue }) {
  return <TabIcon glyph={glyph} color={color} />;
};

export default function TabsLayout() {
  const { profile, submitCheckin } = useStore();
  const router = useRouter();
  // One-tap answers from a nudge: a mood button logs the check-in; anything else opens the right screen.
  useEffect(() => onNudgeResponse(({ action, slot }) => {
    const mood = MOOD_ACTIONS.find((m) => m.id === action);
    if (mood) submitCheckin(mood.id, mood.pleasantness, mood.energy, '');
    else router.push(slot === 'mood' ? '/checkin' : '/meals');
  }), [router, submitCheckin]);
  if (!profile) return <Redirect href="/onboarding" />;
  return (
    <Tabs screenOptions={{ headerShown: false, tabBarActiveTintColor: colors.accent, tabBarStyle: { backgroundColor: colors.card } }}>
      <Tabs.Screen name="index" options={{ title: 'Today', tabBarIcon: icon('☀︎') }} />
      <Tabs.Screen name="checkin" options={{ title: 'Check in', tabBarIcon: icon('☺︎') }} />
      <Tabs.Screen name="meals" options={{ title: 'Meals', tabBarIcon: icon('◉') }} />
      <Tabs.Screen name="progress" options={{ title: 'Progress', tabBarIcon: icon('↗︎') }} />
      <Tabs.Screen name="profile" options={{ title: 'Profile', tabBarIcon: icon('⚙︎') }} />
    </Tabs>
  );
}
