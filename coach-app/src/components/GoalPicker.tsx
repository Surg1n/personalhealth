import { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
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
export const MIN_DAYS = 14;
export const MAX_DAYS = 730;
const parse = (t: string) => { const [y, m, d] = t.split('-').map(Number); return new Date(y, m - 1, d); };
const ymd = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const addDays = (t: string, n: number) => { const d = parse(t); d.setDate(d.getDate() + n); return ymd(d); };
const fmt = (t: string) => parse(t).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
export const dueDate = (start: string, days: number) => fmt(addDays(start, days));
const tf = (days: number) => TIMEFRAMES.find(([d]) => d === days)?.[1] ??
  (days >= 60 ? `about ${Math.round(days / 30.4)} months` : `${Math.round(days / 7)} weeks`);
export const goalText = (g: GoalPlan) => `${g.label}${g.target ? `: ${g.target}` : ''} by ${dueDate(g.start, g.days)} (${tf(g.days)})`;

let n = 0;
const newPlan = (p: Partial<GoalPlan> & { kind: GoalPlan['kind'] }): GoalPlan =>
  ({ id: `g${Date.now()}${n++}`, label: '', target: '', days: 91, start: today(), ...p });

export function GoalPicker({ plans, onChange }: { plans: GoalPlan[]; onChange: (p: GoalPlan[]) => void }) {
  const [calFor, setCalFor] = useState<string | null>(null);
  const has = (kind: GoalPlan['kind']) => plans.find((g) => g.kind === kind);
  const set = (id: string, patch: Partial<GoalPlan>) => onChange(plans.map((g) => (g.id === id ? { ...g, ...patch } : g)));
  const toggle = (p: (typeof PRESETS)[number]) =>
    onChange(has(p.kind) ? plans.filter((g) => g.kind !== p.kind) : [...plans, newPlan({ kind: p.kind, label: p.label, target: p.target, days: p.days })]);

  return (
    <View style={{ gap: 10 }}>
      {plans.length > 0 && <P muted>{plans.length} goal{plans.length > 1 ? 's' : ''} selected. Pick as many as you like.</P>}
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
              {TIMEFRAMES.map(([d, l]) => <Chip key={d} label={l} selected={g.days === d} onPress={() => { set(g.id, { days: d }); setCalFor(null); }} />)}
              <Chip
                label={TIMEFRAMES.some(([d]) => d === g.days) ? '📅 Pick a date' : `📅 ${dueDate(g.start, g.days)}`}
                selected={!TIMEFRAMES.some(([d]) => d === g.days)}
                onPress={() => setCalFor(calFor === g.id ? null : g.id)}
              />
            </View>
            {calFor === g.id && (
              <MonthCalendar
                start={g.start}
                due={addDays(g.start, g.days)}
                onPick={(t) => { set(g.id, { days: Math.round((parse(t).getTime() - parse(g.start).getTime()) / 864e5) }); setCalFor(null); }}
              />
            )}
            <P muted>Due {dueDate(g.start, g.days)} · {tf(g.days)}</P>
          </View>
        );
      })}
    </View>
  );
}

function MonthCalendar({ start, due, onPick }: { start: string; due: string; onPick: (ymd: string) => void }) {
  const lo = addDays(start, MIN_DAYS), hi = addDays(start, MAX_DAYS), today = ymd(new Date());
  const [month, setMonth] = useState(due.slice(0, 7));
  const [y, m] = month.split('-').map(Number);
  const first = new Date(y, m - 1, 1), count = new Date(y, m, 0).getDate();
  const prev = ymd(new Date(y, m - 2, 1)).slice(0, 7), next = ymd(new Date(y, m, 1)).slice(0, 7);
  const cells: (string | null)[] = [...Array(first.getDay()).fill(null), ...Array.from({ length: count }, (_, i) => `${month}-${pad(i + 1)}`)];
  return (
    <View style={s.cal} accessibilityLabel="Pick a deadline">
      <View style={s.calHead}>
        <CalNav label="‹" a11y="Previous month" disabled={prev < lo.slice(0, 7)} onPress={() => setMonth(prev)} />
        <Text style={s.title}>{first.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</Text>
        <CalNav label="›" a11y="Next month" disabled={next > hi.slice(0, 7)} onPress={() => setMonth(next)} />
      </View>
      <View style={s.grid}>
        {['S', 'M', 'T', 'W', 'T', 'F', 'S'].map((d, i) => <Text key={`h${i}`} style={[s.cell, s.dow]}>{d}</Text>)}
        {cells.map((t, i) => {
          if (!t) return <View key={`e${i}`} style={s.cell} />;
          const off = t < lo || t > hi, on = t === due;
          return (
            <Pressable key={t} disabled={off} onPress={() => onPick(t)} accessibilityRole="button" accessibilityLabel={fmt(t)}
              accessibilityState={{ disabled: off, selected: on }} style={[s.cell, s.day, on && s.dayOn, t === today && s.dayToday]}>
              <Text style={[s.dayText, off && { color: colors.line }, on && { color: '#fff', fontWeight: '700' }]}>{Number(t.slice(8))}</Text>
            </Pressable>
          );
        })}
      </View>
      <P muted>Any date from {fmt(lo)} to {fmt(hi)} (2 weeks to 2 years).</P>
    </View>
  );
}

function CalNav({ label, a11y, disabled, onPress }: { label: string; a11y: string; disabled: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={a11y} style={[s.nav, disabled && { opacity: 0.3 }]}>
      <Text style={{ fontSize: 20, color: colors.text }}>{label}</Text>
    </Pressable>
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
  cal: { borderWidth: 1, borderColor: colors.line, borderRadius: 14, padding: 10, gap: 6, backgroundColor: colors.bg },
  calHead: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  nav: { minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  grid: { flexDirection: 'row', flexWrap: 'wrap' },
  cell: { width: `${100 / 7}%`, aspectRatio: 1.15, alignItems: 'center', justifyContent: 'center' },
  dow: { fontSize: 12, color: colors.muted, textAlign: 'center', textAlignVertical: 'center' },
  day: { borderRadius: 10 },
  dayOn: { backgroundColor: colors.accent },
  dayToday: { borderWidth: 1, borderColor: colors.muted },
  dayText: { fontSize: 15, color: colors.text },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 10, fontSize: 16, color: colors.text },
});
