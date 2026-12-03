import { useEffect, useRef, useState } from 'react'
import { api, type SessionView } from '../api/client'
import { canListen, canSpeak, listen, speak, stopSpeaking, type Listener } from '../voice'

type Props = { initial: SessionView; question: string; onRestart: () => void }

export function Chat({ initial, question, onRestart }: Props) {
  const [session, setSession] = useState(initial)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [micOk, setMicOk] = useState(false)
  const [listening, setListening] = useState(false)
  const [readAloud, setReadAloud] = useState(false)
  const listener = useRef<Listener | null>(null)
  const end = useRef<HTMLDivElement>(null)
  // One key per message the student sends; a retry of the same message reuses it.
  const pending = useRef<{ text: string; key: string } | null>(null)

  useEffect(() => end.current?.scrollIntoView({ behavior: 'smooth' }), [session.messages.length])
  useEffect(() => {
    canListen().then(setMicOk)
    return () => stopSpeaking()
  }, [])

  // Read each new tutor message aloud when the student has switched that on.
  const lastTutor = [...session.messages].reverse().find((m) => m.role === 'tutor')
  useEffect(() => {
    if (readAloud && lastTutor) void speak(lastTutor.text, session.lang)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readAloud, lastTutor?.text])

  async function toggleMic() {
    if (listening) {
      listener.current?.stop()
      return
    }
    setError(null)
    stopSpeaking()
    try {
      setListening(true)
      listener.current = await listen(
        session.lang,
        (t) => setText((old) => (old ? `${old} ${t}` : t)), // student reviews it before sending
        (err) => {
          setListening(false)
          if (err) setError(err)
        },
      )
    } catch {
      setListening(false)
      setError('The microphone is not available. Please type instead.')
    }
  }

  async function send() {
    const value = text.trim()
    if (!value || busy) return
    if (pending.current?.text !== value) {
      pending.current = { text: value, key: crypto.randomUUID() }
    }
    setBusy(true)
    setError(null)
    try {
      setSession(await api.reply(session.id, value, pending.current.key))
      setText('')
      pending.current = null
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const open = session.status === 'tutoring'

  return (
    <section className="flex flex-col gap-3 rounded-2xl border border-neutral-200 bg-white p-4">
      {question && (
        <p className="rounded-lg bg-neutral-100 p-2 text-sm">
          <b>Question:</b> {question}
        </p>
      )}
      {session.break_line && (
        <p className="text-xs text-neutral-600">
          Your working changes direction at <b>line {session.break_line}</b>.
          {open && session.level ? ` Help level ${session.level} of 5.` : ''}
        </p>
      )}

      <ul className="flex flex-col gap-2" aria-live="polite">
        {session.messages.map((m, i) => (
          <li
            key={i}
            className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${
              m.role === 'tutor'
                ? 'self-start bg-blue-50 text-neutral-900'
                : 'self-end bg-neutral-800 text-white'
            }`}
          >
            {m.text}
            {m.role === 'tutor' && canSpeak() && (
              <button
                type="button"
                aria-label="Read this aloud"
                className="ml-2 align-middle text-xs text-blue-700"
                onClick={() => void speak(m.text, session.lang)}
              >
                🔊
              </button>
            )}
          </li>
        ))}
      </ul>

      {session.twin_problem && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-sm">
          <p className="font-medium">Your turn: same idea, new numbers</p>
          <p className="mt-1 font-mono">{session.twin_problem}</p>
        </div>
      )}

      {session.status === 'needs_teacher' && (
        <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
          Show your notebook to your teacher at line {session.break_line}.
        </p>
      )}

      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-2 text-sm text-red-800">
          {error}
        </p>
      )}

      {open && canSpeak() && (
        <label className="flex items-center gap-2 text-xs text-neutral-600">
          <input
            type="checkbox"
            checked={readAloud}
            onChange={(e) => {
              setReadAloud(e.target.checked)
              if (!e.target.checked) stopSpeaking()
            }}
          />
          Read hints aloud
        </label>
      )}

      {open ? (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            void send()
          }}
        >
          <input
            aria-label="Your reply"
            className="min-w-0 flex-1 rounded-lg border border-neutral-300 p-2"
            value={text}
            maxLength={300}
            placeholder="Write the corrected line, or tell me what you think"
            onChange={(e) => setText(e.target.value)}
          />
          {micOk && (
            <button
              type="button"
              aria-label={listening ? 'Stop recording' : 'Speak your reply'}
              aria-pressed={listening}
              className={`rounded-lg border px-3 py-2 ${
                listening ? 'border-red-500 bg-red-50 text-red-700' : 'border-neutral-300'
              }`}
              onClick={() => void toggleMic()}
            >
              {listening ? '■' : '🎤'}
            </button>
          )}
          <button
            type="submit"
            disabled={busy || !text.trim()}
            className="rounded-lg bg-blue-700 px-4 py-2 text-white disabled:opacity-40"
          >
            {busy ? '…' : 'Send'}
          </button>
        </form>
      ) : (
        <button
          type="button"
          className="self-start rounded-lg bg-blue-700 px-4 py-2 text-white"
          onClick={onRestart}
        >
          Try another question
        </button>
      )}
    </section>
  )
}
