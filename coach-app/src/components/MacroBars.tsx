import { StyleSheet, Text, View } from 'react-native';
import { colors } from '../lib/theme';
import type { Macros } from '../lib/types';

const ROWS: { key: keyof Macros; label: string; unit: string }[] = [
  { key: 'calories', label: 'Calories', unit: 'kcal' },
  { key: 'protein_g', label: 'Protein', unit: 'g' },
  { key: 'carbs_g', label: 'Carbs', unit: 'g' },
  { key: 'fat_g', label: 'Fat', unit: 'g' },
];

// Eaten vs target for each macro. The bar caps at 150% of target; colour shows how close it is.
export function MacroBars({ intake, targets }: { intake: Macros; targets: Macros }) {
  return (
    <View style={{ gap: 10 }}>
      {ROWS.map(({ key, label, unit }) => {
        const pct = targets[key] ? intake[key] / targets[key] : 0;
        const off = Math.abs(1 - pct);
        const color = off <= 0.1 ? colors.good : off <= 0.25 ? colors.warn : colors.bad;
        return (
          <View key={key} accessible accessibilityLabel={`${label}: ${Math.round(intake[key])} of ${Math.round(targets[key])} ${unit}`}>
            <View style={s.row}>
              <Text style={s.label}>{label}</Text>
              <Text style={s.value}>{Math.round(intake[key])} / {Math.round(targets[key])} {unit}</Text>
            </View>
            <View style={s.track}>
              <View style={[s.fill, { width: `${Math.min(pct, 1.5) / 1.5 * 100}%`, backgroundColor: color }]} />
              <View style={s.targetMark} />
            </View>
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 4 },
  label: { fontSize: 14, color: colors.text, fontWeight: '600' },
  value: { fontSize: 13, color: colors.muted },
  track: { height: 10, backgroundColor: '#EEEDE9', borderRadius: 5, overflow: 'hidden' },
  fill: { height: 10, borderRadius: 5 },
  targetMark: { position: 'absolute', left: `${100 / 1.5}%`, top: 0, bottom: 0, width: 2, backgroundColor: colors.text, opacity: 0.5 },
});
