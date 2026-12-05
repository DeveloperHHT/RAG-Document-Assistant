import { Eraser, FolderOpen, Layers, SendHorizontal, Sparkles } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import MessageView from '../components/MessageView'
import { api, type DocumentInfo } from '../lib/api'
import { useChat } from '../lib/useChat'
import { useStatus } from '../lib/useStatus'

const SAMPLE_QUESTIONS = [
  'How many days of annual leave do I get?',
  'How often should I descale the Nimbus machine?',
  'What encryption does Stashly use?',
  'How do I fix a puncture?',
  'What is the capital of France?',
]

export default function Ask() {
  const { messages, busy, ask, clear } = useChat()
  const { status } = useStatus()
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [scope, setScope] = useState<number[]>([])
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)

  useEffect(() => { api.documents().then(setDocuments).catch(() => setDocuments([])) }, [status?.documents])
  useEffect(() => { setScope((ids) => ids.filter((id) => documents.some((d) => d.id === id))) }, [documents])
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' }) }, [messages.length])

  const send = (question: string) => {
    const clean = question.trim()
    if (!clean || busy) return
    setText('')
    void ask(clean, scope.length ? scope : null)
  }
  const submit = (event: FormEvent) => { event.preventDefault(); send(text) }
  const onKey = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); send(text) }
  }
  const toggle = (id: number) => setScope((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]))
  const empty = documents.length === 0

  return (
    <div className="ask">
      {messages.length === 0 ? (
        <section className="card hero welcome">
          <span className="welcome-mark" aria-hidden><Sparkles size={30} /></span>
          <h1>Ask your documents</h1>
          <p className="muted">
            Every answer is built from passages of your own documents and shows where it came from. If the documents do not say,
            the assistant says so instead of guessing.
          </p>
          {empty ? (
            <Link className="button primary" to="/library"><FolderOpen size={17} aria-hidden /> Add documents first</Link>
          ) : (
            <div className="chips" role="group" aria-label="Example questions">
              {SAMPLE_QUESTIONS.map((question) => (
                <button key={question} type="button" className="chip" onClick={() => send(question)} disabled={busy}>{question}</button>
              ))}
            </div>
          )}
          {!empty && !status?.samples_loaded && <p className="muted small-text">The example questions fit the sample documents. Load them on the Library page to try them.</p>}
        </section>
      ) : (
        <div className="thread" aria-live="polite">
          {messages.map((message) => <MessageView key={message.id} message={message} />)}
          <div ref={end} className="thread-end" />
        </div>
      )}

      <form className="composer" onSubmit={submit}>
        {documents.length > 1 && (
          <div className="scope" role="group" aria-label="Which documents to search">
            <span className="muted small-text inline"><Layers size={14} aria-hidden /> Search in</span>
            <button type="button" className={`chip small${scope.length === 0 ? ' active' : ''}`} onClick={() => setScope([])}>All documents</button>
            {documents.map((doc) => (
              <button key={doc.id} type="button" className={`chip small${scope.includes(doc.id) ? ' active' : ''}`} onClick={() => toggle(doc.id)} aria-pressed={scope.includes(doc.id)}>
                {doc.name.replace(/\.[^.]+$/, '')}
              </button>
            ))}
          </div>
        )}
        <div className="composer-row">
          <textarea value={text} onChange={(event) => setText(event.target.value)} onKeyDown={onKey} rows={1} maxLength={1500}
            placeholder={empty ? 'Add documents to ask about them…' : 'Ask a question about your documents…'} aria-label="Your question" disabled={empty} />
          {messages.length > 0 && (
            <button type="button" className="icon-button" onClick={clear} aria-label="Clear the conversation" title="Clear the conversation"><Eraser size={18} /></button>
          )}
          <button type="submit" className="button primary send" disabled={busy || !text.trim() || empty}>
            <SendHorizontal size={18} aria-hidden /> Ask
          </button>
        </div>
      </form>
    </div>
  )
}
