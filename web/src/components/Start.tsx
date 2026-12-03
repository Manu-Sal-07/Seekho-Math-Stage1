import { useState } from 'react'
import { api, type ReadResponse } from '../api/client'

type Props = { onRead: (r: ReadResponse, photo: string | null) => void }

// With no photo, the student types the question and each line of working.
function manualRead(question: string, text: string): ReadResponse {
  const lines = text
    .split('\n')
    .map((l) => l.trim())
    .filter(Boolean)
    .map((l, i) => ({
      line_no: i + 1,
      latex: l,
      plain_expr: l,
      bbox: [],
      confidence: 1,
      is_crossed_out: false,
      script: 'latin',
      status: 'agreed' as const,
      needs_confirmation: false,
      alt_plain_expr: null,
    }))
  return {
    question_text: question,
    lines,
    warnings: [],
    readers: { primary: 'typed', secondary: null, notes: [] },
  }
}

export function Start({ onRead }: Props) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [typing, setTyping] = useState(false)
  const [question, setQuestion] = useState('')
  const [working, setWorking] = useState('')

  async function onFile(file: File | undefined) {
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const read = await api.read(file)
      onRead(read, URL.createObjectURL(file))
    } catch (e) {
      setError((e as Error).message)
      setTyping(true) // the reader may be down: offer manual entry straight away
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="flex flex-col gap-4 rounded-2xl border border-neutral-200 bg-white p-4">
      <div>
        <h2 className="font-medium">1. Photo of your question and your working</h2>
        <p className="mt-1 text-xs text-neutral-600">
          Use your own notebook page. Don't include your name or face. The photo is sent to an AI
          reader, so keep it to the maths.
        </p>
      </div>
      <label className="flex cursor-pointer items-center justify-center rounded-xl border-2 border-dashed border-neutral-300 p-6 text-center text-sm hover:bg-neutral-50">
        {busy ? 'Reading your page…' : 'Tap to take or choose a photo'}
        <input
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          disabled={busy}
          onChange={(e) => onFile(e.target.files?.[0])}
        />
      </label>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      <button
        type="button"
        className="self-start text-sm text-blue-700 underline"
        onClick={() => setTyping((t) => !t)}
      >
        {typing ? 'Hide typing' : 'Or type it in instead'}
      </button>

      {typing && (
        <div className="flex flex-col gap-3">
          <label className="text-sm">
            Question
            <input
              className="mt-1 w-full rounded-lg border border-neutral-300 p-2"
              value={question}
              maxLength={500}
              placeholder="Solve 5x - 7 = 2x + 8"
              onChange={(e) => setQuestion(e.target.value)}
            />
          </label>
          <label className="text-sm">
            Your working, one line per row
            <textarea
              className="mt-1 h-36 w-full rounded-lg border border-neutral-300 p-2 font-mono text-sm"
              value={working}
              placeholder={'5x - 7 = 2x + 8\n5x - 2x = 8 - 7\n3x = 1'}
              onChange={(e) => setWorking(e.target.value)}
            />
          </label>
          <button
            type="button"
            disabled={!working.trim()}
            className="rounded-lg bg-blue-700 px-4 py-2 text-white disabled:opacity-40"
            onClick={() => onRead(manualRead(question, working), null)}
          >
            Continue
          </button>
        </div>
      )}
    </section>
  )
}
