import { useEffect, useState } from 'react'
import { api, type Health } from './api/client'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.health().then(setHealth).catch((e: Error) => setError(e.message))
  }, [])

  return (
    <main className="mx-auto flex max-w-md flex-col gap-4 p-5">
      <header>
        <h1 className="text-2xl font-semibold">Seekho Maths Tutor</h1>
        <p className="text-sm text-neutral-600">
          Upload your working. We'll find the line where it broke, and help you fix it yourself.
        </p>
      </header>

      <section className="rounded-xl border border-neutral-200 bg-white p-4 text-sm">
        <h2 className="mb-2 font-medium">Backend status</h2>
        {error && <p className="text-red-700">Backend not reachable: {error}</p>}
        {!error && !health && <p>Checking…</p>}
        {health && (
          <ul className="space-y-1">
            {Object.entries(health.providers_configured).map(([name, ok]) => (
              <li key={name}>
                {ok ? '✅' : '⚠️'} {name} {ok ? 'key configured' : 'key missing'}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}
