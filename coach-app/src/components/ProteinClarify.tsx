// Shown when the coach isn't sure what a meal is: the user names it and sizes the protein with their hand.
// One palm without the fingers is about a deck of cards (~3-4 oz cooked), an easy portion to picture.
import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { colors } from '../lib/theme';
import type { ProteinHint } from '../lib/types';
import { Button, Card, Chip, H2, P } from './ui';

export const PROTEINS: [string, string, number][] = [
  ['chicken', '🍗 Chicken', 26], ['fish', '🐟 Fish', 22], ['meat', '🥩 Beef / pork', 23], ['eggs', '🥚 Eggs', 12],
  ['tofu', '🌱 Tofu', 13], ['beans', '🫘 Beans', 8], ['dairy', '🥛 Yogurt', 12], ['none', '🚫 None', 0],
];
const PALMS: [number, string][] = [[0.5, '½ palm'], [1, '1 palm'], [1.5, '1½ palms'], [2, '2 palms']];

export function ProteinClarify({ question, busy, onSubmit, onSkip }: {
  question: string; busy?: boolean; onSubmit: (food: string, hint: ProteinHint | undefined) => void; onSkip: () => void;
}) {
  const [food, setFood] = useState('');
  const [source, setSource] = useState<string | null>(null);
  const [palms, setPalms] = useState(1);
  const grams = PROTEINS.find((p) => p[0] === source)?.[2] ?? 0;
  return (
    <Card style={{ borderWidth: 2, borderColor: '#C4B5FD' }}>
      <H2>🥑 {question}</H2>
      <TextInput style={st.input} value={food} onChangeText={setFood} maxLength={120} placeholder="What is it? e.g. beef stew"
        placeholderTextColor="#9a9a9f" accessibilityLabel="What the meal is" />
      <P muted>Main protein?</P>
      <View style={st.wrap}>{PROTEINS.map(([k, l]) => <Chip key={k} label={l} selected={source === k} onPress={() => setSource(k)} color={colors.accent} />)}</View>
      {source && source !== 'none' && (
        <>
          <P muted>How much? Your palm without fingers ≈ a deck of cards ✋</P>
          <View style={st.wrap}>{PALMS.map(([v, l]) => <Chip key={v} label={l} selected={palms === v} onPress={() => setPalms(v)} color={colors.accent} />)}</View>
          <Text style={st.big}>≈ <Text style={{ color: colors.good }}>{Math.round(grams * palms)} g</Text> protein</Text>
        </>
      )}
      <Button title="Update my score" busy={busy} disabled={!food.trim() && !source}
        onPress={() => onSubmit(food.trim(), source ? { source, palms: source === 'none' ? 0 : palms } : undefined)} />
      <Button title="Skip" kind="secondary" onPress={onSkip} />
    </Card>
  );
}

const st = StyleSheet.create({
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 12, fontSize: 15, color: colors.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  big: { fontSize: 18, fontWeight: '700', color: colors.text },
});
