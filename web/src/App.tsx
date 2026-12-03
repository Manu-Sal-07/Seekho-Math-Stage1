import { useState } from 'react'
import type { ReadResponse, SessionView } from './api/client'
import { Chat } from './components/Chat'
import { Confirm } from './components/Confirm'
import { Start } from './components/Start'

type Step =
  | { name: 'start' }
  | { name: 'confirm'; read: ReadResponse; photo: string | null }
  | { name: 'chat'; session: SessionView; question: string }

export default function App() {
  const [step, setStep] = useState<Step>({ name: 'start' })

  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col gap-4 p-4 sm:p-6">
      <header>
        <h1 className="text-2xl font-semibold">Seekho Maths Tutor</h1>
        <p className="text-sm text-neutral-600">
          Show your working. We find the line where it went off track and help you fix it yourself.
        </p>
      </header>

      {step.name === 'start' && (
        <Start onRead={(read, photo) => setStep({ name: 'confirm', read, photo })} />
      )}
      {step.name === 'confirm' && (
        <Confirm
          read={step.read}
          photo={step.photo}
          onBack={() => setStep({ name: 'start' })}
          onStarted={(session, question) => setStep({ name: 'chat', session, question })}
        />
      )}
      {step.name === 'chat' && (
        <Chat
          initial={step.session}
          question={step.question}
          onRestart={() => setStep({ name: 'start' })}
        />
      )}
    </main>
  )
}
