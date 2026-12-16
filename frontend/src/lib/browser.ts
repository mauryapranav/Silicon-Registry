import type {components} from './contract';

export type Session = components['schemas']['Session'];
export async function session(): Promise<Session> {
  const response = await fetch('/api/v1/session/', {cache: 'no-store'});
  if (!response.ok) throw new Error('Could not check your session.');
  return response.json();
}
export async function request<T>(path: string, method = 'GET', data?: object | FormData): Promise<T> {
  const headers: Record<string, string> = {Accept: 'application/json'};
  if (method !== 'GET') {
    headers['X-CSRFToken'] = (await session()).csrf_token;
    if (data && !(data instanceof FormData)) headers['Content-Type'] = 'application/json';
  }
  const response = await fetch(path, {method, headers, cache: 'no-store', body: data instanceof FormData ? data : data ? JSON.stringify(data) : undefined});
  const payload = await response.json().catch(() => null);
  if (path.endsWith('/auth/session') && method === 'DELETE' && response.status === 401) return payload as T;
  if (!response.ok) throw new Error(payload?.error || payload?.errors?.[0]?.message || payload?.detail || 'The request could not be completed.');
  return payload as T;
}
export const api = '/api/v1/';
export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : 'Something went wrong.';
}
