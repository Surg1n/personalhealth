import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { ProfileForm } from '../components/ProfileForm';
import { Card, H1, P, Screen } from '../components/ui';
import { useStore } from '../lib/store';
import { colors } from '../lib/theme';

export default function Onboarding() {
  const { profile, settings, saveProfile, saveSettings } = useStore();
  const [agreed, setAgreed] = useState(false);

  return (
    <Screen>
      <H1>Welcome to BAM!</H1>
      <P style={{ fontWeight: '700', fontSize: 18 }}>Set goals. Live results.</P>
      <P muted>A personal coach for sleep, activity, food and mood, built on your own data.</P>
      <Card>
        <P>• Check in 2–3 times a day with how you feel.</P>
        <P>• Snap a photo of each meal for a calorie and macro score.</P>
        <P>• Connect Apple Health or Health Connect for sleep, steps and heart data.</P>
        <P>• Get a daily plan and a weekly progress summary.</P>
      </Card>
      <Card style={{ borderColor: colors.warn }}>
        <P style={{ fontWeight: '600' }}>BAM! is not a doctor and doesn’t give medical advice.</P>
        <P muted>If you think you’re having an emergency, call 911 or your local emergency number.</P>
        <Pressable onPress={() => setAgreed(!agreed)} accessibilityRole="checkbox" accessibilityState={{ checked: agreed }}
          style={{ flexDirection: 'row', gap: 10, alignItems: 'center', marginTop: 4 }}>
          <View style={{ width: 22, height: 22, borderRadius: 6, borderWidth: 2, borderColor: colors.accent, backgroundColor: agreed ? colors.accent : 'transparent' }} />
          <Text style={{ flex: 1, fontSize: 14, color: colors.text }}>
            I understand, and I agree to the privacy notice describing how my health data is used and protected.
          </Text>
        </Pressable>
      </Card>
      {agreed && (
        <ProfileForm initial={profile} submitLabel="Get started" onSubmit={async (p) => {
          await saveProfile(p);
          await saveSettings(settings); // schedules the check-in reminders
          router.replace('/');
        }} />
      )}
    </Screen>
  );
}
