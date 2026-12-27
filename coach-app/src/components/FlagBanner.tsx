import { StyleSheet, Text, View } from 'react-native';
import { colors } from '../lib/theme';
import type { Flag } from '../lib/types';

const SEVERITY_COLOR = { low: colors.muted, medium: colors.warn, high: colors.bad, urgent: colors.bad };

// Health warnings from the coach. Serious ones always carry the same plain next step.
export function FlagBanner({ flags }: { flags: Flag[] }) {
  if (!flags.length) return null;
  const serious = flags.some((f) => f.severity === 'urgent' || f.severity === 'high');
  const unique = flags.filter((f, i) => flags.findIndex((g) => g.type === f.type) === i);
  return (
    <View style={[s.box, serious && { borderColor: colors.bad, backgroundColor: '#FDF0EE' }]} accessibilityRole="alert">
      <Text style={s.title}>{serious ? 'Please check in with a health professional' : 'Something to keep an eye on'}</Text>
      {unique.map((f, i) => (
        <Text key={i} style={s.item}>
          <Text style={{ color: SEVERITY_COLOR[f.severity], fontWeight: '700' }}>{f.type.replace(/_/g, ' ')}: </Text>
          {f.evidence}
        </Text>
      ))}
      {flags.some((f) => f.refer_to_professional) && (
        <Text style={s.note}>Your coach can’t diagnose. Contact your doctor. If this could be an emergency, call 911 or your local emergency number now.</Text>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  box: { borderWidth: 1.5, borderColor: colors.warn, backgroundColor: '#FFF8EC', borderRadius: 14, padding: 14, gap: 6 },
  title: { fontSize: 16, fontWeight: '700', color: colors.text },
  item: { fontSize: 14, color: colors.text, lineHeight: 20 },
  note: { fontSize: 13, color: colors.muted, marginTop: 4 },
});
