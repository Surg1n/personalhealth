import { View } from 'react-native';
import { DaySummaryCard } from '../../components/DaySummaryCard';
import { Button, Card, ErrorText, H1, H2, P, Screen, Stat } from '../../components/ui';
import { useStore } from '../../lib/store';
import { colors } from '../../lib/theme';

const STATUS = {
  on_track: { label: 'On track', color: colors.good },
  behind: { label: 'Behind', color: colors.warn },
  at_risk: { label: 'At risk', color: colors.bad },
};

export default function Progress() {
  const s = useStore();
  const w = s.week;
  return (
    <Screen>
      <H1>Progress</H1>
      <Button title="Get my weekly summary" onPress={s.weeklySummary} busy={s.busy} disabled={!s.history.length} />
      {!s.history.length && <P muted>Finish your first day to start tracking progress.</P>}
      <ErrorText error={s.error} />

      {w && (
        <Card>
          <H2>This week</H2>
          <P>{w.message_to_user}</P>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', rowGap: 10 }}>
            <Stat label="Avg sleep" value={`${w.avg_sleep_hours.toFixed(1)} h`} />
            <Stat label="Avg steps" value={Math.round(w.avg_steps).toLocaleString()} />
            <Stat label="Avg calories" value={Math.round(w.avg_calories).toLocaleString()} />
            <Stat label="Weight change" value={`${w.weight_change_kg >= 0 ? '+' : ''}${w.weight_change_kg.toFixed(1)} kg`} />
          </View>
          {w.goal_progress.map((g, i) => (
            <View key={i} style={{ gap: 2, marginTop: 6 }}>
              <P style={{ fontWeight: '600' }}>
                {g.goal} · <P style={{ color: STATUS[g.status].color, fontWeight: '700' }}>{STATUS[g.status].label}</P>
              </P>
              <P muted>{g.evidence}</P>
            </View>
          ))}
        </Card>
      )}

      {s.history.map((d, i) => <DaySummaryCard key={i} summary={d} />)}
    </Screen>
  );
}
