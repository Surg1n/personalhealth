import { View } from 'react-native';
import { colors } from '../lib/theme';
import type { DaySummary } from '../lib/types';
import { MacroBars } from './MacroBars';
import { Card, H2, P, Stat } from './ui';

export function DaySummaryCard({ summary }: { summary: DaySummary }) {
  const score = Math.round(summary.diet_day_score);
  const scoreColor = score >= 75 ? colors.good : score >= 50 ? colors.warn : colors.bad;
  return (
    <Card>
      <H2>Daily summary · {summary.date}</H2>
      <P>{summary.message_to_user}</P>
      <View style={{ flexDirection: 'row' }}>
        <Stat label="Diet score" value={`${score}/100`} />
        <Stat label="Meals photographed" value={String(summary.meals_photographed)} />
        <Stat label="Steps" value={Math.round(summary.metrics_cited.steps).toLocaleString()} />
      </View>
      <View style={{ height: 6, borderRadius: 3, backgroundColor: '#EEEDE9' }}>
        <View style={{ width: `${score}%`, height: 6, borderRadius: 3, backgroundColor: scoreColor }} />
      </View>
      {summary.missing_meals_suspected && <P muted>Looks like a meal or two wasn’t photographed, so totals may be low.</P>}
      <P muted>Eaten vs. your daily targets</P>
      <MacroBars intake={summary.intake_estimate} targets={summary.targets} />
      {summary.recommendations.length > 0 && (
        <View style={{ gap: 4, marginTop: 4 }}>
          <P style={{ fontWeight: '600' }}>For tomorrow</P>
          {summary.recommendations.map((r, i) => <P key={i}>• {r.detail}</P>)}
        </View>
      )}
    </Card>
  );
}
