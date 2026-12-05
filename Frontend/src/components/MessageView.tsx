import { Check, CircleHelp, Copy, Quote, ShieldCheck, TriangleAlert, Wrench } from 'lucide-react'
import { useMemo, useState } from 'react'
import type { ChatMessage } from '../lib/useChat'
import { keywords } from '../lib/text'
import { providerLabel } from '../lib/format'
import Citations from './Citations'
import SourceCard from './SourceCard'

const TOOL_NAMES: Record<string, string> = {
  calculator: 'Calculator', list_documents: 'Library list', library_stats: 'Library numbers',
}

export default function MessageView({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState<number | null>(null)
  const [copied, setCopied] = useState(false)
  const terms = useMemo(() => keywords(message.question), [message.question])
  const { answer } = message

  const pick = (number: number) => {
    setOpen(number)
    document.getElementById(`source-${number}`)?.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' })
  }
  const copy = async () => {
    if (!answer) return
    try {
      await navigator.clipboard.writeText(answer.answer)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch { /* clipboard blocked: nothing to do */ }
  }

  return (
    <section className="exchange" aria-label={`Question: ${message.question}`}>
      <div className="bubble user">{message.question}</div>

      {message.pending && (
        <div className="bubble bot thinking" role="status" aria-label="Looking through the documents">
          <span /><span /><span />
        </div>
      )}

      {message.error && (
        <div className="bubble bot error" role="alert"><TriangleAlert size={18} aria-hidden /> {message.error}</div>
      )}

      {answer && (
        <div className={`bubble bot${answer.refused ? ' refused' : ''}`}>
          <header className="bubble-head">
            {answer.refused ? (
              <span className="badge warn"><CircleHelp size={14} aria-hidden /> Not in your documents</span>
            ) : answer.tool ? (
              <span className="badge accent"><Wrench size={14} aria-hidden /> {TOOL_NAMES[answer.tool] ?? answer.tool}</span>
            ) : answer.verified ? (
              <span className="badge ok"><ShieldCheck size={14} aria-hidden /> Cites its sources</span>
            ) : (
              <span className="badge warn"><TriangleAlert size={14} aria-hidden /> No source cited</span>
            )}
            <span className="muted small-text">{providerLabel(answer.provider)} · {answer.elapsed_ms < 10 ? answer.elapsed_ms.toFixed(1) : Math.round(answer.elapsed_ms)} ms</span>
            {!answer.refused && (
              <button type="button" className="icon-button small" onClick={copy} aria-label="Copy the answer" title="Copy the answer">
                {copied ? <Check size={15} /> : <Copy size={15} />}
              </button>
            )}
          </header>

          <Citations text={answer.answer} onPick={pick} active={open} />

          {answer.warnings.map((warning) => (
            <p key={warning} className="inline-warning"><TriangleAlert size={15} aria-hidden /> {warning}</p>
          ))}

          {answer.sources.length > 0 && (
            <div className="sources">
              <h3 className="eyebrow"><Quote size={13} aria-hidden /> Sources</h3>
              {answer.sources.map((source) => (
                <SourceCard key={source.number} source={source} terms={terms} open={open === source.number}
                  onToggle={() => setOpen(open === source.number ? null : source.number)} />
              ))}
            </div>
          )}

          {answer.refused && answer.closest.length > 0 && (
            <details className="closest">
              <summary>The closest passages, which do not answer it</summary>
              <div className="sources">
                {answer.closest.map((source) => (
                  <SourceCard key={source.number} source={source} terms={terms} open onToggle={() => undefined} />
                ))}
              </div>
            </details>
          )}
        </div>
      )}
    </section>
  )
}
