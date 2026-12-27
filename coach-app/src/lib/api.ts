import type { Profile } from './types';

// The phone never holds an AI key. It talks only to our backend, which runs the coach.
export class CoachApi {
  constructor(private baseUrl: string, private token: string | null = null) {}

  private async post<T>(path: string, body: unknown): Promise<T> {
    const res = await fetch(this.baseUrl + path, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(this.token ? { Authorization: `Bearer ${this.token}` } : {}),
      },
      body: JSON.stringify(body),
    });
    if (res.status === 401) throw new SessionExpired();
    if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? `Server error ${res.status}`);
    return (await res.json()) as T;
  }

  async startSession(profile: Profile): Promise<string> {
    const { goal_plans: _plans, ...minimal } = profile; // the server only needs the goal text
    const r = await this.post<{ token: string }>('/session', minimal);
    this.token = r.token;
    return r.token;
  }

  send<T>(kind: 'reply' | 'meal' | 'day' | 'week', events: object[]): Promise<T> {
    return this.post<T>('/events', { kind, events });
  }

  async endSession() {
    if (!this.token) return;
    await fetch(this.baseUrl + '/session', { method: 'DELETE', headers: { Authorization: `Bearer ${this.token}` } }).catch(() => {});
    this.token = null;
  }
}

export class SessionExpired extends Error {}
