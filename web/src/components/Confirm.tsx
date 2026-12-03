import { useState } from 'react'
import { api, type ReadLine, type ReadResponse, type SessionView } from '../api/client'

type Props = {
  read: ReadResponse
  photo: string | null
  onBack: () => void
  onStarted: (s: SessionView, question: string) => void
}

type Row = ReadLine & { text: string; include: boolean }

export function Confirm({ read, photo, onBack, onStarted }: Props) {
  const [question, setQuestion] = useState(read.question_text)
  const [rows, setRows] = useState<Row[]>(
    read.lines.map((l) => ({ ...l, text: l.plain_expr, include: !l.is_crossed_out })),
  )
  const [active, setActive] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const update = (i: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)))
  const included = rows.filter((r) => r.include && r.text.trim())

  async function go() {
    setBusy(true)
    setError(null)
    try {
      const s = await api.startSession(
        question.trim() || null,
        included.map((r) => r.text.trim()),
      )
      onStarted(s, question)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="flex flex-col gap-4 rounded-2xl border border-neutral-200 bg-white p-4">
      <div>
        <h2 className="font-medium">2. Is this what you wrote?</h2>
        <p className="mt-1 text-xs text-neutral-600">
          Fix anything that is different from your notebook, <b>including your mistakes</b>. Write
          it exactly as you wrote it, not as it should be.
        </p>
      </div>

      {read.warnings.map((w) => (
        <p key={w} className="rounded-lg bg-amber-50 p-2 text-xs text-amber-900">
          {w}
        </p>
      ))}

      {photo && (
        <div className="relative overflow-hidden rounded-lg border border-neutral-200">
          <img src={photo} alt="Your page" className="block w-full" />
          {rows.map(
            (r, i) =>
              r.bbox.length === 4 && (
                <div
                  key={i}
                  className={`pointer-events-none absolute border-2 ${
                    active === i
                      ? 'border-blue-600 bg-blue-500/20'
                      : r.needs_confirmation
                        ? 'border-amber-500/70'
                        : 'border-emerald-500/40'
                  }`}
                  style={{
                    top: `${r.bbox[0] / 10}%`,
                    left: `${r.bbox[1] / 10}%`,
                    height: `${(r.bbox[2] - r.bbox[0]) / 10}%`,
                    width: `${(r.bbox[3] - r.bbox[1]) / 10}%`,
                  }}
                />
              ),
          )}
        </div>
      )}

      <label className="text-sm">
        Question
        <input
          className="mt-1 w-full rounded-lg border border-neutral-300 p-2"
          value={question}
          maxLength={500}
          onChange={(e) => setQuestion(e.target.value)}
        />
      </label>

      <ol className="flex flex-col gap-2">
        {rows.map((r, i) => (
          <li
            key={i}
            className={`rounded-lg border p-2 ${
              r.needs_confirmation ? 'border-amber-400 bg-amber-50' : 'border-neutral-200'
            } ${r.include ? '' : 'opacity-50'}`}
          >
            <div className="flex items-center gap-2">
              <span className="w-5 shrink-0 text-xs text-neutral-500">{i + 1}</span>
              <input
                aria-label={`Line ${i + 1}`}
                className="min-w-0 flex-1 rounded border border-neutral-300 p-1.5 font-mono text-sm"
                value={r.text}
                maxLength={300}
                onFocus={() => setActive(i)}
                onBlur={() => setActive(null)}
                onChange={(e) => update(i, { text: e.target.value })}
              />
              <label className="flex shrink-0 items-center gap-1 text-xs">
                <input
                  type="checkbox"
                  checked={r.include}
                  onChange={(e) => update(i, { include: e.target.checked })}
                />
                keep
              </label>
            </div>
            {r.is_crossed_out && <p className="mt-1 text-xs text-neutral-600">Looks crossed out.</p>}
            {r.needs_confirmation && (
              <p className="mt-1 text-xs text-amber-900">
                {r.status === 'disputed'
                  ? 'The two readers disagreed on this line.'
                  : r.status === 'single_reader'
                    ? 'Only one reader saw this line.'
                    : 'Hard to read.'}{' '}
                Please check it.
              </p>
            )}
            {r.alt_plain_expr && r.alt_plain_expr !== r.text && (
              <button
                type="button"
                className="mt-1 text-xs text-blue-700 underline"
                onClick={() => update(i, { text: r.alt_plain_expr! })}
              >
                Use the other reading: <span className="font-mono">{r.alt_plain_expr}</span>
              </button>
            )}
          </li>
        ))}
      </ol>
      <button
        type="button"
        className="self-start text-xs text-blue-700 underline"
        onClick={() =>
          setRows((rs) => [
            ...rs,
            {
              line_no: rs.length + 1,
              latex: '',
              plain_expr: '',
              bbox: [],
              confidence: 1,
              is_crossed_out: false,
              script: 'latin',
              status: 'agreed',
              needs_confirmation: false,
              alt_plain_expr: null,
              text: '',
              include: true,
            },
          ])
        }
      >
        + Add a line I missed
      </button>

      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
      <div className="flex gap-3">
        <button type="button" className="rounded-lg border border-neutral-300 px-4 py-2" onClick={onBack}>
          Back
        </button>
        <button
          type="button"
          disabled={busy || included.length === 0}
          className="flex-1 rounded-lg bg-blue-700 px-4 py-2 text-white disabled:opacity-40"
          onClick={go}
        >
          {busy ? 'Checking your steps…' : 'Yes, check my working'}
        </button>
      </div>
    </section>
  )
}
