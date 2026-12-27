import { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import { colors } from '../lib/theme';
import type { GoalPlan, Profile } from '../lib/types';
import { GoalPicker, PRESETS, goalText, today } from './GoalPicker';
import { Button, Card, Chip, ErrorText, H2, P } from './ui';


const list = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean);

export function ProfileForm({ initial, submitLabel, onSubmit }: { initial: Profile | null; submitLabel: string; onSubmit: (p: Profile) => Promise<void> }) {
  const [age, setAge] = useState(initial ? String(initial.age) : '');
  const [sex, setSex] = useState<Profile['sex']>(initial?.sex ?? 'F');
  const [height, setHeight] = useState(initial ? String(initial.height_cm) : '');
  const [weight, setWeight] = useState(initial ? String(initial.weight_kg) : '');
  const [bodyFat, setBodyFat] = useState(initial?.body_fat_pct ? String(initial.body_fat_pct) : '');
  // Older profiles only have goal text: turn each line into a plan so nothing is lost.
  const [plans, setPlans] = useState<GoalPlan[]>(initial?.goal_plans ??
    (initial?.goals ?? []).map((g, i) => {
      const p = PRESETS.find((x) => g.startsWith(x.label));
      return { id: `old${i}`, kind: p?.kind ?? 'custom', label: p?.label ?? g, target: '', days: 91, start: today() };
    }));
  const [conditions, setConditions] = useState((initial?.conditions ?? []).join(', '));
  const [meds, setMeds] = useState((initial?.medications ?? []).join(', '));
  const [allergies, setAllergies] = useState((initial?.allergies ?? []).join(', '));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);


  async function submit() {
    const p: Profile = {
      age: Number(age), sex, height_cm: Number(height), weight_kg: Number(weight),
      body_fat_pct: bodyFat ? Number(bodyFat) : null,
      goals: plans.filter((g) => g.label.trim()).map(goalText), goal_plans: plans.filter((g) => g.label.trim()), conditions: list(conditions), medications: list(meds), allergies: list(allergies),
    };
    if (!(p.age >= 13 && p.age <= 110)) return setError('Enter an age between 13 and 110.');
    if (!(p.height_cm > 100 && p.height_cm < 250)) return setError('Enter your height in centimeters.');
    if (!(p.weight_kg > 25 && p.weight_kg < 350)) return setError('Enter your weight in kilograms.');
    if (!p.goals.length) return setError('Pick at least one goal (and describe any goal of your own).');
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
        <P muted>Tap to choose. Give each goal a target and a deadline, from 2 weeks to 2 years.</P>
        <GoalPicker plans={plans} onChange={setPlans} />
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
