// Phones: values go to the iOS Keychain / Android Keystore via expo-secure-store.
import * as SecureStore from 'expo-secure-store';

const opts = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

export async function save(key: string, value: unknown) {
  await SecureStore.setItemAsync(key, JSON.stringify(value), opts);
}

export async function load<T>(key: string): Promise<T | null> {
  const raw = await SecureStore.getItemAsync(key, opts);
  return raw ? (JSON.parse(raw) as T) : null;
}

export async function remove(key: string) {
  await SecureStore.deleteItemAsync(key, opts);
}
