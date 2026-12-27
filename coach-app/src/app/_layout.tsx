import * as LocalAuthentication from 'expo-local-authentication';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Platform, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { Button, H1, P } from '../components/ui';
import { StoreProvider, useStore } from '../lib/store';
import { colors } from '../lib/theme';

const RELOCK_AFTER_MS = 5 * 60 * 1000;

// Optional Face ID / fingerprint lock, on launch and after 5 minutes in the background.
function LockGate({ children }: { children: ReactNode }) {
  const { ready, settings } = useStore();
  const enabled = settings.lockEnabled && Platform.OS !== 'web';
  const [unlocked, setUnlocked] = useState(false);
  const leftAt = useRef<number | null>(null);

  const unlock = useCallback(async () => {
    const r = await LocalAuthentication.authenticateAsync({ promptMessage: 'Unlock Coach' });
    if (r.success) setUnlocked(true);
  }, []);

  useEffect(() => {
    if (!ready || !enabled || unlocked) return;
    LocalAuthentication.authenticateAsync({ promptMessage: 'Unlock Coach' }).then((r) => {
      if (r.success) setUnlocked(true);
    });
  }, [ready, enabled, unlocked]);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state === 'background') leftAt.current = Date.now();
      if (state === 'active' && leftAt.current && Date.now() - leftAt.current > RELOCK_AFTER_MS) setUnlocked(false);
    });
    return () => sub.remove();
  }, []);

  if (!ready) return <View style={{ flex: 1, backgroundColor: colors.bg }} />;
  if (enabled && !unlocked) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.bg, justifyContent: 'center', padding: 24, gap: 16 }}>
        <H1>Coach is locked</H1>
        <P muted>Your health data is protected.</P>
        <Button title="Unlock" onPress={unlock} />
      </View>
    );
  }
  return <>{children}</>;
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <StoreProvider>
        <StatusBar style="dark" />
        <LockGate>
          <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.bg } }} />
        </LockGate>
      </StoreProvider>
    </SafeAreaProvider>
  );
}
