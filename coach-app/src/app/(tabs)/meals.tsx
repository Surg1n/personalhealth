import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { Image, Platform, StyleSheet, TextInput, View } from 'react-native';
import { FlagBanner } from '../../components/FlagBanner';
import { ProteinClarify } from '../../components/ProteinClarify';
import { Button, Card, ErrorText, H1, H2, P, Screen, Stat } from '../../components/ui';
import { useStore } from '../../lib/store';
import { colors } from '../../lib/theme';
import type { MealEntry, ProteinHint } from '../../lib/types';

type Picked = { uri: string; image: { media_type: string; data: string } | null };

// Photos stay in the app's own storage: nothing is saved to the camera roll, and location data is not read.
const OPTIONS: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 0.5, base64: true, exif: false };

function toPicked(asset: ImagePicker.ImagePickerAsset): Picked {
  if (asset.base64) {
    const media_type = Platform.OS === 'web' ? asset.mimeType ?? 'image/jpeg' : 'image/jpeg';
    return { uri: asset.uri, image: { media_type, data: asset.base64 } };
  }
  const m = asset.uri.match(/^data:(image\/[a-z+]+);base64,(.*)$/);
  return { uri: asset.uri, image: m ? { media_type: m[1], data: m[2] } : null };
}

export default function Meals() {
  const s = useStore();
  const [picked, setPicked] = useState<Picked | null>(null);
  const [caption, setCaption] = useState('');
  const [result, setResult] = useState<MealEntry | null>(null);
  const [permError, setPermError] = useState<string | null>(null);

  async function takePhoto() {
    setPermError(null);
    if (Platform.OS !== 'web') {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) return setPermError('Camera access is off. You can turn it on in Settings, or pick a photo instead.');
    }
    const r = await ImagePicker.launchCameraAsync(OPTIONS);
    if (!r.canceled && r.assets[0]) { setPicked(toPicked(r.assets[0])); setResult(null); }
  }

  async function choosePhoto() {
    setPermError(null);
    const r = await ImagePicker.launchImageLibraryAsync(OPTIONS);
    if (!r.canceled && r.assets[0]) { setPicked(toPicked(r.assets[0])); setResult(null); }
  }

  async function send() {
    if (!picked) return;
    const entry = await s.submitMeal(picked.uri, picked.image, caption.trim());
    if (entry) {
      setResult(entry);
      setPicked(null);
      setCaption('');
    }
  }

  async function clarify(food: string, hint: ProteinHint | undefined) {
    if (!result) return;
    const entry = await s.submitMeal(result.uri, null, food, hint, true);
    if (entry) setResult(entry);
  }

  const totals = s.meals.reduce((t, m) => ({ kcal: t.kcal + m.estimate.calories, p: t.p + m.estimate.protein_g }), { kcal: 0, p: 0 });

  return (
    <Screen>
      <H1>Log a meal</H1>
      <P muted>Snap it, get a score. 3 a day 📸</P>

      <View style={{ flexDirection: 'row', gap: 10 }}>
        <View style={{ flex: 1 }}><Button title="Take photo" onPress={takePhoto} /></View>
        <View style={{ flex: 1 }}><Button title="Choose photo" kind="secondary" onPress={choosePhoto} /></View>
      </View>
      <ErrorText error={permError} />

      {picked && (
        <Card>
          <Image source={{ uri: picked.uri }} style={st.photo} accessibilityLabel="Meal photo" />
          <TextInput style={st.input} value={caption} onChangeText={setCaption} maxLength={200}
            placeholder="Add a caption (optional): e.g. 'half portion, dressing on the side'" placeholderTextColor="#9a9a9f"
            accessibilityLabel="Meal caption" />
          <Button title="Get my meal score" onPress={send} busy={s.busy} />
        </Card>
      )}
      <ErrorText error={s.error} />

      {result?.clarify && (
        <ProteinClarify question={result.clarify} busy={s.busy} onSubmit={clarify} onSkip={() => setResult({ ...result, clarify: undefined })} />
      )}
      {result && (
        <>
          <FlagBanner flags={s.flags} />
          <Card>
            <H2>{result.slot[0].toUpperCase() + result.slot.slice(1)} · score {Math.round(result.score)}/100</H2>
            {result.items_seen.length > 0 && <P muted>Seen: {result.items_seen.join(', ')}</P>}
            <View style={{ flexDirection: 'row' }}>
              <Stat label="Calories" value={String(Math.round(result.estimate.calories))} />
              <Stat label="Protein" value={`${Math.round(result.estimate.protein_g)} g`} />
              <Stat label="Carbs" value={`${Math.round(result.estimate.carbs_g)} g`} />
              <Stat label="Fat" value={`${Math.round(result.estimate.fat_g)} g`} />
            </View>
            <P>{result.message}</P>
          </Card>
        </>
      )}

      {s.meals.length > 0 && (
        <Card>
          <H2>Today · {Math.round(totals.kcal)} kcal · {Math.round(totals.p)} g protein</H2>
          {s.meals.map((m, i) => (
            <View key={i} style={st.row}>
              <Image source={{ uri: m.uri }} style={st.thumb} />
              <View style={{ flex: 1 }}>
                <P>{m.time} · {m.slot}</P>
                <P muted>{Math.round(m.estimate.calories)} kcal · score {Math.round(m.score)}</P>
              </View>
            </View>
          ))}
        </Card>
      )}
    </Screen>
  );
}

const st = StyleSheet.create({
  photo: { width: '100%', aspectRatio: 4 / 3, borderRadius: 10, backgroundColor: '#eee' },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 12, fontSize: 15, color: colors.text },
  row: { flexDirection: 'row', gap: 10, alignItems: 'center' },
  thumb: { width: 48, height: 48, borderRadius: 8, backgroundColor: '#eee' },
});
