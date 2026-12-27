import { router } from 'expo-router';
import { useState } from 'react';
import { Alert, Platform, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import { ProfileForm } from '../../components/ProfileForm';
import { Button, Card, H1, H2, P, Screen } from '../../components/ui';
import { useStore } from '../../lib/store';
import { colors } from '../../lib/theme';

export default function ProfileScreen() {
  const s = useStore();
  const [times, setTimes] = useState(s.settings.reminderTimes.join(', '));
  const [apiUrl, setApiUrl] = useState(s.settings.apiUrl);
  const [lock, setLock] = useState(s.settings.lockEnabled);
  const [saved, setSaved] = useState('');

  async function saveSettings() {
    const reminderTimes = times.split(',').map((t) => t.trim()).filter((t) => /^\d{1,2}:\d{2}$/.test(t)).slice(0, 4);
    await s.saveSettings({ apiUrl: apiUrl.trim(), lockEnabled: lock, reminderTimes });
    setSaved('Settings saved.');
  }

  function confirmDelete() {
    const go = async () => { await s.deleteAll(); router.replace('/onboarding'); };
    if (Platform.OS === 'web') return void go();
    Alert.alert('Delete all your data?', 'This removes your profile and today\'s data from this phone and ends your coach session.', [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Delete', style: 'destructive', onPress: go },
    ]);
  }

  return (
    <Screen>
      <H1>Profile</H1>
      <ProfileForm initial={s.profile} submitLabel="Save profile" onSubmit={async (p) => { await s.saveProfile(p); setSaved('Profile saved.'); }} />

      <Card>
        <H2>Reminders & security</H2>
        <Text style={st.label}>Usual breakfast, lunch, dinner times (24h). Nudges come ~25 min after; the app learns your real times.</Text>
        <TextInput style={st.input} value={times} onChangeText={setTimes} accessibilityLabel="Reminder times" />
        <View style={st.switchRow}>
          <Text style={{ fontSize: 15, color: colors.text, flex: 1 }}>Lock with Face ID / fingerprint</Text>
          <Switch value={lock} onValueChange={setLock} accessibilityLabel="Biometric lock" />
        </View>
        <Text style={st.label}>Coach server address</Text>
        <TextInput style={st.input} value={apiUrl} onChangeText={setApiUrl} autoCapitalize="none" autoCorrect={false} accessibilityLabel="Server address" />
        <Button title="Save settings" kind="secondary" onPress={saveSettings} />
        {saved ? <P muted>{saved}</P> : null}
      </Card>

      <Button title="Delete all my data" kind="danger" onPress={confirmDelete} />
    </Screen>
  );
}

const st = StyleSheet.create({
  label: { fontSize: 13, color: colors.muted, fontWeight: '600' },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 16, color: colors.text },
  switchRow: { flexDirection: 'row', alignItems: 'center', paddingVertical: 4 },
});
