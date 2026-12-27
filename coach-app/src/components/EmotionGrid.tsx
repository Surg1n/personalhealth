import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Emotion, QUADRANTS } from '../lib/emotions';
import { colors } from '../lib/theme';

// A 2x2 mood meter: top = more energy, right = more pleasant.
export function EmotionGrid({ selected, onSelect }: { selected: string | null; onSelect: (e: Emotion) => void }) {
  return (
    <View>
      <Text style={s.axis}>↑ More energy</Text>
      <View style={s.grid}>
        {QUADRANTS.map((q) => (
          <View key={q.key} style={[s.quad, { backgroundColor: q.color + '33' }]} accessibilityLabel={q.label}>
            {q.emotions.map((e) => {
              const on = selected === e.word;
              return (
                <Pressable key={e.word} onPress={() => onSelect(e)} accessibilityRole="button" accessibilityState={{ selected: on }}
                  style={[s.word, { borderColor: q.color }, on && { backgroundColor: q.color }]}>
                  <Text style={[s.wordText, on && { color: '#fff', fontWeight: '700' }]}>{e.word}</Text>
                </Pressable>
              );
            })}
          </View>
        ))}
      </View>
      <Text style={[s.axis, { textAlign: 'right' }]}>More pleasant →</Text>
    </View>
  );
}

const s = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  quad: { width: '48.8%', borderRadius: 14, padding: 8, flexDirection: 'row', flexWrap: 'wrap', gap: 6, justifyContent: 'center' },
  word: { borderWidth: 1.5, borderRadius: 999, paddingVertical: 6, paddingHorizontal: 10, backgroundColor: '#ffffffcc' },
  wordText: { fontSize: 13, color: colors.text },
  axis: { fontSize: 12, color: colors.muted, marginVertical: 4 },
});
