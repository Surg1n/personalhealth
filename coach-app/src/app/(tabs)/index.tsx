import { router } from 'expo-router';
import { View } from 'react-native';
import { DaySummaryCard } from '../../components/DaySummaryCard';
import { FlagBanner } from '../../components/FlagBanner';
import { Button, Card, ErrorText, H1, H2, P, Screen, Stat } from '../../components/ui';
import { healthSourceName } from '../../lib/health';
import { useStore } from '../../lib/store';

const fmt = (v: number | undefined, unit = '', digits = 0) => (v == null ? '–' : `${v.toFixed(digits)}${unit}`);

export default function Today() {
  const s = useStore();
  const h = s.health;
  const kcal = s.meals.reduce((t, m) => t + m.estimate.calories, 0);
  const greeting = new Date().getHours() < 12 ? 'Good morning' : new Date().getHours() < 18 ? 'Good afternoon' : 'Good evening';

  return (
    <Screen>
      <H1>{greeting}</H1>
      <P muted>{new Date().toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' })}</P>

      <FlagBanner flags={s.flags} />

      {s.lastMessage ? (
        <Card>
          <P muted>Your coach</P>
          <P>{s.lastMessage}</P>
        </Card>
      ) : null}

      <Card>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <H2>Body</H2>
          <P muted>{h?.source ?? healthSourceName}</P>
        </View>
        {h ? (
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', rowGap: 12 }}>
            <Stat label="Sleep" value={fmt(h.sleep_hours, ' h', 1)} />
            <Stat label="Steps" value={h.steps == null ? '–' : h.steps.toLocaleString()} />
            <Stat label="Resting HR" value={fmt(h.resting_hr, ' bpm')} />
            <Stat label="HRV" value={fmt(h.hrv_ms, ' ms')} />
            <Stat label="Weight" value={fmt(h.weight_kg, ' kg', 1)} />
            <Stat label="Body fat" value={fmt(h.body_fat_pct, '%', 1)} />
          </View>
        ) : (
          <P muted>Sync to bring in last night’s sleep, today’s steps and heart data.</P>
        )}
        <Button title={h ? 'Sync again' : 'Sync health data'} kind="secondary" onPress={s.syncHealth} busy={s.busy && !h} />
      </Card>

      <Card>
        <H2>Today so far</H2>
        <View style={{ flexDirection: 'row' }}>
          <Stat label="Check-ins" value={`${s.checkins.length} / 3`} />
          <Stat label="Meals logged" value={String(s.meals.length)} />
          <Stat label="Calories (est.)" value={kcal ? Math.round(kcal).toLocaleString() : '–'} />
        </View>
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <View style={{ flex: 1 }}><Button title="Check in" onPress={() => router.navigate('/checkin')} /></View>
          <View style={{ flex: 1 }}><Button title="Log a meal" kind="secondary" onPress={() => router.navigate('/meals')} /></View>
        </View>
      </Card>

      <Button title="Finish my day" kind="secondary" onPress={s.finishDay} busy={s.busy}
        disabled={!s.checkins.length && !s.meals.length} />
      <ErrorText error={s.error} />

      {s.daySummary && <DaySummaryCard summary={s.daySummary} />}
    </Screen>
  );
}
