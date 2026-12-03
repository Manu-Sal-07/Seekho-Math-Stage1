export type Health = {
  status: string
  providers_configured: Record<string, boolean>
  models: Record<string, string>
}

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(path, { credentials: 'include' })
  if (!res.ok) throw new Error(`${path} failed: ${res.status}`)
  return res.json() as Promise<T>
}

export const api = {
  health: () => getJson<Health>('/api/health'),
}
