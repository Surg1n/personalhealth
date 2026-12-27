// Web preview only. Browser storage is NOT a secure place for health data;
// sessionStorage is cleared when the tab closes. Real users get the phone apps.
export async function save(key: string, value: unknown) {
  sessionStorage.setItem(key, JSON.stringify(value));
}

export async function load<T>(key: string): Promise<T | null> {
  const raw = sessionStorage.getItem(key);
  return raw ? (JSON.parse(raw) as T) : null;
}

export async function remove(key: string) {
  sessionStorage.removeItem(key);
}
