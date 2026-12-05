import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, type Answer } from './api'
import { errorMessage } from './useMessage'

export interface ChatMessage {
  id: number
  question: string
  answer: Answer | null
  error: string | null
  pending: boolean
}

interface ChatValue {
  messages: ChatMessage[]
  busy: boolean
  ask: (question: string, documentIds: number[] | null) => Promise<void>
  clear: () => void
}

const ChatContext = createContext<ChatValue | null>(null)

/** The conversation lives above the pages, so it is still there after a look at the Library. */
export function ChatProvider({ children }: { children: ReactNode }) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const counter = useRef(0)
  const history = useRef<ChatMessage[]>([])
  history.current = messages

  const ask = useCallback(async (question: string, documentIds: number[] | null) => {
    const id = ++counter.current
    const turns = history.current.filter((m) => m.answer && !m.answer.refused && !m.answer.tool)
      .slice(-3).map((m) => ({ question: m.question, answer: m.answer!.answer }))
    setMessages((all) => [...all, { id, question, answer: null, error: null, pending: true }])
    try {
      const answer = await api.ask(question, documentIds, turns)
      setMessages((all) => all.map((m) => (m.id === id ? { ...m, answer, pending: false } : m)))
    } catch (error) {
      setMessages((all) => all.map((m) => (m.id === id ? { ...m, error: errorMessage(error), pending: false } : m)))
    }
  }, [])

  const clear = useCallback(() => setMessages([]), [])
  const busy = messages.some((m) => m.pending)
  const value = useMemo(() => ({ messages, busy, ask, clear }), [messages, busy, ask, clear])
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}

export function useChat(): ChatValue {
  const value = useContext(ChatContext)
  if (!value) throw new Error('useChat needs a ChatProvider')
  return value
}
