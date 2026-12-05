import { X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, type Chunk, type DocumentInfo } from '../lib/api'
import { errorMessage } from '../lib/useMessage'

export default function PassagesModal({ document, onClose }: { document: DocumentInfo; onClose: () => void }) {
  const [chunks, setChunks] = useState<Chunk[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.chunks(document.id).then((data) => setChunks(data.chunks)).catch((e) => setError(errorMessage(e)))
  }, [document.id])
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="modal-back" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <div className="modal passages" role="dialog" aria-modal="true" aria-label={`Passages of ${document.name}`}>
        <header className="modal-head">
          <div>
            <h2>{document.name}</h2>
            <p className="muted small-text">The document is cut into passages. Each passage is what the search finds and what an answer quotes.</p>
          </div>
          <button type="button" className="icon-button small" onClick={onClose} aria-label="Close"><X size={16} /></button>
        </header>
        {error && <p className="notice" role="alert">{error}</p>}
        {!chunks && !error && <p className="muted">Loading…</p>}
        <ol className="passage-list">
          {chunks?.map((chunk) => (
            <li key={chunk.ordinal}>
              <div className="passage-meta">
                <span className="badge neutral">#{chunk.ordinal + 1}</span>
                <span className="muted small-text">page {chunk.page}{chunk.section ? ` · ${chunk.section}` : ''} · {chunk.text.split(/\s+/).length} words</span>
              </div>
              <p className="source-text">{chunk.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}
