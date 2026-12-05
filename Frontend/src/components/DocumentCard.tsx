import { FileText, FileType, ListTree, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { bytes, plural, when } from '../lib/format'
import type { DocumentInfo } from '../lib/api'

interface Props { document: DocumentInfo; onPassages: () => void; onRemove: () => void }

export default function DocumentCard({ document, onPassages, onRemove }: Props) {
  const [sure, setSure] = useState(false)
  const Icon = document.kind === 'pdf' ? FileType : FileText
  return (
    <article className="doc">
      <span className={`doc-icon ${document.kind}`} aria-hidden><Icon size={22} /></span>
      <div className="doc-body">
        <h3 title={document.name}>{document.name}</h3>
        <p className="muted small-text">
          {plural(document.pages, 'page')} · {document.words.toLocaleString()} words · {plural(document.chunks, 'passage')} · {bytes(document.size_bytes)}
        </p>
        <p className="muted small-text">Added {when(document.added_at)}{document.sample ? ' · sample' : ''}</p>
      </div>
      <div className="doc-actions">
        <button type="button" className="button small" onClick={onPassages}><ListTree size={15} aria-hidden /> Passages</button>
        {sure ? (
          <button type="button" className="button small danger" onClick={onRemove} onBlur={() => setSure(false)} autoFocus>Really delete?</button>
        ) : (
          <button type="button" className="button small ghost" onClick={() => setSure(true)} aria-label={`Delete ${document.name}`}><Trash2 size={15} aria-hidden /></button>
        )}
      </div>
    </article>
  )
}
