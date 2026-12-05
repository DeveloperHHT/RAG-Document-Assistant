import { FileText } from 'lucide-react'
import { highlight } from '../lib/text'
import { percent } from '../lib/format'
import type { Source } from '../lib/api'

interface Props { source: Source; terms: string[]; open: boolean; onToggle: () => void }

export default function SourceCard({ source, terms, open, onToggle }: Props) {
  return (
    <article className={`source${source.cited ? ' cited' : ''}${open ? ' open' : ''}`} id={`source-${source.number}`}>
      <button type="button" className="source-head" onClick={onToggle} aria-expanded={open}>
        <span className="source-number">{source.number}</span>
        <span className="source-title">
          <strong><FileText size={14} aria-hidden /> {source.document}</strong>
          <span className="muted small-text">page {source.page}{source.section ? ` · ${source.section}` : ''}</span>
        </span>
        <span className="source-score" title="How well the passage matches the question">
          <span className="meter"><span style={{ width: percent(Math.min(1, source.score)) }} /></span>
          {percent(source.score)}
        </span>
        <span className={`badge ${source.cited ? 'ok' : 'neutral'}`}>{source.cited ? 'Used' : 'Also read'}</span>
      </button>
      <p className="source-text">
        {highlight(source.text, terms).map((part, index) => (part.hit ? <mark key={index}>{part.text}</mark> : <span key={index}>{part.text}</span>))}
      </p>
    </article>
  )
}
