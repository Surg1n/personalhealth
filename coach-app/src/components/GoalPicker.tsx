import { StyleSheet, Text, TextInput, View } from 'react-native';
import { colors } from '../lib/theme';
import type { GoalPlan } from '../lib/types';
import { Button, Chip, P } from './ui';

export const PRESETS: { kind: GoalPlan['kind']; label: string; target: string; days: number; hint: string }[] = [
  { kind: 'sleep', label: 'Sleep better', target: '7.5 h a night', days: 91, hint: 'e.g. 7.5 h a night' },
  { kind: 'eat', label: 'Eat better', target: 'diet score 80', days: 91, hint: 'e.g. diet score 80, 3 meals photographed' },
  { kind: 'weight', label: 'Lose weight', target: '-5 kg', days: 182, hint: 'e.g. -5 kg' },
  { kind: 'fit', label: 'Get fitter', target: '10,000 steps a day', days: 91, hint: 'e.g. 10,000 steps, run 5k in 30 min' },
  { kind: 'healthspan', label: 'Prolong healthspan', target: 'healthspan index 80', days: 730, hint: 'sleep, activity, diet, heart rate and mood together' },
];
export const TIMEFRAMES: [number, string][] = [[14, '2 weeks'], [30, '1 month'], [91, '3 months'], [182, '6 months'], [365, '1 year'], [730, '2 years']];

const pad = (n: number) => String(n).padStart(2, '0');
export const today = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
export function dueDate(start: string, days: number) {
  const [y, m, d] = start.split('-').map(Number);
  return new Date(y, m - 1, d + days).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}
const tf = (days: number) => TIMEFRAMES.find(([d]) => d === days)?.[1] ?? `${days} days`;
export const goalText = (g: GoalPlan) => `${g.label}${g.target ? `: ${g.target}` : ''} by ${dueDate(g.start, g.days)} (${tf(g.days)})`;

let n = 0;
const newPlan = (p: Partial<GoalPlan> & { kind: GoalPlan['kind'] }): GoalPlan =>
  ({ id: `g${Date.now()}${n++}`, label: '', target: '', days: 91, start: today(), ...p });

export function GoalPicker({ plans, onChange }: { plans: GoalPlan[]; onChange: (p: GoalPlan[]) => void }) {
  const has = (kind: GoalPlan['kind']) => plans.find((g) => g.kind === kind);
  const set = (id: string, patch: Partial<GoalPlan>) => onChange(plans.map((g) => (g.id === id ? { ...g, ...patch } : g)));
  const toggle = (p: (typeof PRESETS)[number]) =>
    onChange(has(p.kind) ? plans.filter((g) => g.kind !== p.kind) : [...plans, newPlan({ kind: p.kind, label: p.label, target: p.target, days: p.days })]);

  return (
    <View style={{ gap: 10 }}>
      <View style={s.chips}>
        {PRESETS.map((p) => <Chip key={p.kind} label={p.label} selected={!!has(p.kind)} onPress={() => toggle(p)} />)}
        <Chip label="+ My own goal" selected={false} onPress={() => onChange([...plans, newPlan({ kind: 'custom' })])} />
      </View>
      {plans.map((g) => {
        const preset = PRESETS.find((p) => p.kind === g.kind);
        return (
          <View key={g.id} style={s.plan}>
            <View style={s.head}>
              <Text style={s.title}>{g.kind === 'custom' ? 'My own goal' : g.label}</Text>
              <Button title="Remove" kind="secondary" onPress={() => onChange(plans.filter((x) => x.id !== g.id))} />
            </View>
            {g.kind === 'custom' && (
              <Input label="Describe your goal" value={g.label} onChange={(v) => set(g.id, { label: v })} placeholder="e.g. Run a 5k without stopping" />
            )}
            <Input label="Target (optional)" value={g.target} onChange={(v) => set(g.id, { target: v })} placeholder={preset?.hint ?? 'How will you know you got there?'} />
            <Text style={s.label}>By when?</Text>
            <View style={s.chips}>
              {TIMEFRAMES.map(([d, l]) => <Chip key={d} label={l} selected={g.days === d} onPress={() => set(g.id, { days: d })} />)}
            </View>
            <P muted>Due {dueDate(g.start, g.days)}</P>
          </View>
        );
      })}
    </View>
  );
}

function Input({ label, value, onChange, placeholder }: { label: string; value: string; onChange: (v: string) => void; placeholder?: string }) {
  return (
    <View style={{ gap: 4 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput style={s.input} value={value} onChangeText={onChange} placeholder={placeholder} placeholderTextColor={colors.muted} />
    </View>
  );
}

const s = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  plan: { borderWidth: 1, borderColor: colors.line, borderRadius: 14, padding: 12, gap: 8 },
  head: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  title: { fontSize: 16, fontWeight: '700', color: colors.text },
  label: { fontSize: 14, color: colors.muted },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 10, fontSize: 16, color: colors.text },
});
