import { useState } from 'react';
import { StyleSheet, TextInput } from 'react-native';
import { EmotionGrid } from '../../components/EmotionGrid';
import { FlagBanner } from '../../components/FlagBanner';
import { Button, Card, ErrorText, H1, H2, P, Screen } from '../../components/ui';
import type { Emotion } from '../../lib/emotions';
import { useStore } from '../../lib/store';
import { colors } from '../../lib/theme';

export default function CheckIn() {
  const s = useStore();
  const [emotion, setEmotion] = useState<Emotion | null>(null);
  const [note, setNote] = useState('');
  const [sentCount, setSentCount] = useState(s.checkins.length);
  const latest = s.checkins[s.checkins.length - 1];
  const justSent = s.checkins.length > sentCount;

  async function submit() {
    if (!emotion) return;
    setSentCount(s.checkins.length);
    await s.submitCheckin(emotion.word, emotion.pleasantness, emotion.energy, note.trim());
    setEmotion(null);
    setNote('');
  }

  return (
    <Screen>
      <H1>How are you feeling?</H1>
      <P muted>Pick the word that fits best right now.</P>
      <EmotionGrid selected={emotion?.word ?? null} onSelect={setEmotion} />
      <Card>
        <H2>Anything on your mind? (optional)</H2>
        <TextInput style={st.input} value={note} onChangeText={setNote} multiline maxLength={500}
          placeholder="What happened, how you slept, anything your body is telling you…" placeholderTextColor="#9a9a9f"
          accessibilityLabel="Check-in note" />
      </Card>
      <Button title={emotion ? `Share "${emotion.word}"` : 'Pick a feeling first'} onPress={submit} disabled={!emotion} busy={s.busy} />
      <ErrorText error={s.error} />
      {justSent && latest && (
        <>
          <FlagBanner flags={s.flags} />
          <Card>
            <P muted>Your coach</P>
            <P>{latest.reply}</P>
          </Card>
        </>
      )}
      {s.checkins.length > 0 && (
        <Card>
          <H2>Today</H2>
          {s.checkins.map((c, i) => <P key={i}>{c.time} · {c.emotion}{c.note ? ` · "${c.note}"` : ''}</P>)}
        </Card>
      )}
    </Screen>
  );
}

const st = StyleSheet.create({
  input: { minHeight: 80, borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 12, fontSize: 15, color: colors.text, textAlignVertical: 'top' },
});
