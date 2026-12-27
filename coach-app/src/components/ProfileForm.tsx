import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { colors } from '../lib/theme';
import type { Profile } from '../lib/types';
import { Button, Card, Chip, ErrorText, H2, P } from './ui';

export const GOALS = ['Sleep better', 'More activity', 'Emotional well-being', 'Lose body fat', 'Lose weight',
  'Build muscle', 'Improve a fitness metric', 'Lower blood pressure', 'Manage blood sugar'];

const list = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean);

export function ProfileForm({ initial, submitLabel, onSubmit }: { initial: Profile | null; submitLabel: string; onSubmit: (p: Profile) => Promise<void> }) {
  const [age, setAge] = useState(initial ? String(initial.age) : '');
  const [sex, setSex] = useState<Profile['sex']>(initial?.sex ?? 'F');
  const [height, setHeight] = useState(initial ? String(initial.height_cm) : '');
  const [weight, setWeight] = useState(initial ? String(initial.weight_kg) : '');
  const [bodyFat, setBodyFat] = useState(initial?.body_fat_pct ? String(initial.body_fat_pct) : '');
  const presetGoals = (initial?.goals ?? []).filter((g) => GOALS.includes(g));
  const [goals, setGoals] = useState<string[]>(presetGoals);
  const [details, setDetails] = useState((initial?.goals ?? []).filter((g) => !GOALS.includes(g)).join(', '));
  const [conditions, setConditions] = useState((initial?.conditions ?? []).join(', '));
  const [meds, setMeds] = useState((initial?.medications ?? []).join(', '));
  const [allergies, setAllergies] = useState((initial?.allergies ?? []).join(', '));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const toggle = (g: string) => setGoals((cur) => (cur.includes(g) ? cur.filter((x) => x !== g) : [...cur, g]));

  async function submit() {
    const p: Profile = {
      age: Number(age), sex, height_cm: Number(height), weight_kg: Number(weight),
      body_fat_pct: bodyFat ? Number(bodyFat) : null,
      goals: [...goals, ...list(details)], conditions: list(conditions), medications: list(meds), allergies: list(allergies),
    };
    if (!(p.age >= 13 && p.age <= 110)) return setError('Enter an age between 13 and 110.');
    if (!(p.height_cm > 100 && p.height_cm < 250)) return setError('Enter your height in centimeters.');
    if (!(p.weight_kg > 25 && p.weight_kg < 350)) return setError('Enter your weight in kilograms.');
    if (!p.goals.length) return setError('Pick at least one thing to work on.');
    setError(null);
    setSaving(true);
    try {
      await onSubmit(p);
    } finally {
      setSaving(false);
    }
  }

  return (
    <View style={{ gap: 12 }}>
      <Card>
        <H2>What do you want to work on?</H2>
        <View style={s.chips}>{GOALS.map((g) => <Chip key={g} label={g} selected={goals.includes(g)} onPress={() => toggle(g)} />)}</View>
        <Field label="Specific targets (optional)" value={details} onChange={setDetails} placeholder="e.g. 22% body fat, 10k in under 50 min" />
      </Card>
      <Card>
        <H2>About you</H2>
        <P muted>We never ask for your name. Only what the coach needs.</P>
        <View style={s.row}>
          <Field label="Age" value={age} onChange={setAge} keyboard="number-pad" />
          <Field label="Height (cm)" value={height} onChange={setHeight} keyboard="decimal-pad" />
        </View>
        <View style={s.row}>
          <Field label="Weight (kg)" value={weight} onChange={setWeight} keyboard="decimal-pad" />
          <Field label="Body fat % (optional)" value={bodyFat} onChange={setBodyFat} keyboard="decimal-pad" />
        </View>
        <Text style={s.label}>Sex</Text>
        <View style={s.chips}>
          {(['F', 'M', 'X'] as const).map((x) => <Chip key={x} label={{ F: 'Female', M: 'Male', X: 'Other' }[x]} selected={sex === x} onPress={() => setSex(x)} />)}
        </View>
      </Card>
      <Card>
        <H2>Medical details</H2>
        <P muted>Helps the coach keep advice safe. Separate items with commas.</P>
        <Field label="Conditions" value={conditions} onChange={setConditions} placeholder="e.g. type 2 diabetes, asthma" />
        <Field label="Medications" value={meds} onChange={setMeds} placeholder="e.g. metformin 500 mg" />
        <Field label="Allergies" value={allergies} onChange={setAllergies} placeholder="e.g. peanuts" />
      </Card>
      <ErrorText error={error} />
      <Button title={submitLabel} onPress={submit} busy={saving} />
    </View>
  );
}

function Field({ label, value, onChange, placeholder, keyboard }: {
  label: string; value: string; onChange: (v: string) => void; placeholder?: string; keyboard?: 'number-pad' | 'decimal-pad';
}) {
  return (
    <View style={{ flex: 1, gap: 4 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput style={s.input} value={value} onChangeText={onChange} placeholder={placeholder} placeholderTextColor="#9a9a9f"
        keyboardType={keyboard} accessibilityLabel={label} autoCorrect={false} />
    </View>
  );
}

const s = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  row: { flexDirection: 'row', gap: 10 },
  label: { fontSize: 13, color: colors.muted, fontWeight: '600' },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 16, color: colors.text, backgroundColor: '#FCFCFB' },
});
