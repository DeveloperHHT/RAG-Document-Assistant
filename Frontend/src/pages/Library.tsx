import { FlaskConical, Layers, Search, Sparkles, Trash } from 'lucide-react'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import Dropzone from '../components/Dropzone'
import DocumentCard from '../components/DocumentCard'
import Notice from '../components/Notice'
import PassagesModal from '../components/PassagesModal'
import { api, type DocumentInfo, type SearchHit, type UploadResult } from '../lib/api'
import { percent, plural } from '../lib/format'
import { useMessage } from '../lib/useMessage'
import { useStatus } from '../lib/useStatus'

export default function Library() {
  const { status, refresh } = useStatus()
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [report, setReport] = useState<UploadResult | null>(null)
  const [viewing, setViewing] = useState<DocumentInfo | null>(null)
  const { message, fail, clear } = useMessage()

  const load = useCallback(async () => {
    try { setDocuments(await api.documents()) } catch (error) { fail(error) }
    await refresh()
  }, [fail, refresh])
  useEffect(() => { void load() }, [load])

  const upload = async (files: File[]) => {
    setBusy(true); clear(); setReport(null)
    try { setReport(await api.upload(files)) } catch (error) { fail(error) }
    setBusy(false)
    await load()
  }
  const act = async (run: () => Promise<unknown>) => {
    clear(); setBusy(true)
    try { await run() } catch (error) { fail(error) }
    setBusy(false)
    await load()
  }

  const list = documents ?? []
  const totals = { pages: list.reduce((n, d) => n + d.pages, 0), words: list.reduce((n, d) => n + d.words, 0), passages: list.reduce((n, d) => n + d.chunks, 0) }
  const hasSamples = list.some((d) => d.sample)

  return (
    <div className="stack">
      <section className="card hero">
        <div className="card-head">
          <h1>Library</h1>
          <p className="muted">Everything the assistant knows comes from the documents here. They are stored in a small database on this computer.</p>
        </div>
        <Dropzone onFiles={upload} busy={busy} maxMb={status?.settings.max_upload_mb ?? 15} />
        <Notice message={message} onClose={clear} />
        {report && <UploadSummary report={report} onClose={() => setReport(null)} />}
        <div className="toolbar">
          <button type="button" className="button" disabled={busy} onClick={() => act(api.addSamples)}><Sparkles size={16} aria-hidden /> Load sample documents</button>
          {hasSamples && <button type="button" className="button ghost" disabled={busy} onClick={() => act(api.removeSamples)}><Trash size={16} aria-hidden /> Remove the samples</button>}
        </div>
      </section>

      {list.length > 0 && (
        <>
          <div className="stats">
            <div className="stat accent"><strong>{list.length}</strong><span className="muted">documents</span></div>
            <div className="stat"><strong>{totals.pages}</strong><span className="muted">pages</span></div>
            <div className="stat"><strong>{totals.words.toLocaleString()}</strong><span className="muted">words</span></div>
            <div className="stat ok"><strong>{totals.passages}</strong><span className="muted">searchable passages</span></div>
          </div>
          <section className="docs" aria-label="Documents">
            {list.map((doc) => (
              <DocumentCard key={doc.id} document={doc} onPassages={() => setViewing(doc)} onRemove={() => act(() => api.remove(doc.id))} />
            ))}
          </section>
          <SearchLab />
        </>
      )}
      {documents && list.length === 0 && (
        <section className="card empty-card">
          <Layers size={40} aria-hidden />
          <strong>No documents yet</strong>
          <span>Drop a PDF, Markdown or text file above, or load the samples to see how it works.</span>
        </section>
      )}
      {viewing && <PassagesModal document={viewing} onClose={() => setViewing(null)} />}
    </div>
  )
}

function UploadSummary({ report, onClose }: { report: UploadResult; onClose: () => void }) {
  return (
    <div className="summary" role="status">
      {report.added.length > 0 && <p className="ok-text">Added {plural(report.added.length, 'document')}: {report.added.map((d) => d.name).join(', ')}.</p>}
      {report.duplicates.length > 0 && <p className="muted">Already in the library: {report.duplicates.join(', ')}.</p>}
      {report.errors.map((item) => <p key={item.name} className="bad-text">{item.error}</p>)}
      <button type="button" className="button small ghost" onClick={onClose}>Dismiss</button>
    </div>
  )
}

function SearchLab() {
  const [query, setQuery] = useState('')
  const [hits, setHits] = useState<SearchHit[] | null>(null)
  const { message, fail, clear } = useMessage()

  const run = async (event: FormEvent) => {
    event.preventDefault()
    if (!query.trim()) return
    clear()
    try { setHits(await api.search(query.trim(), 5)) } catch (error) { fail(error) }
  }

  return (
    <section className="card">
      <div className="card-head">
        <h2 className="inline"><FlaskConical size={20} aria-hidden /> Search lab</h2>
        <p className="muted">See what the search finds before an answer is written. Each passage gets a score from two methods: the meaning-like match (vectors) and the word match (BM25).</p>
      </div>
      <form className="toolbar" onSubmit={run}>
        <label className="path-box">
          <Search size={16} aria-hidden />
          <input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="e.g. tyre pressure" aria-label="Search the passages" />
        </label>
        <button className="button primary" type="submit" disabled={!query.trim()}>Search</button>
      </form>
      <Notice message={message} onClose={clear} />
      {hits && hits.length === 0 && <p className="muted">Nothing found.</p>}
      <ol className="hits">
        {hits?.map((hit, index) => (
          <li key={`${hit.document_id}-${index}`} className="hit">
            <div className="hit-head">
              <strong>{hit.document}</strong>
              <span className="muted small-text">page {hit.page}{hit.section ? ` · ${hit.section}` : ''}</span>
              <span className="badge accent">{percent(hit.score)}</span>
            </div>
            <div className="bars" aria-label={`vectors ${percent(hit.dense)}, words ${percent(hit.lexical)}, question words found ${percent(hit.support)}`}>
              <Bar label="Vectors" value={hit.dense} />
              <Bar label="Words" value={hit.lexical} />
              <Bar label="Question words found" value={hit.support} />
            </div>
            <p className="source-text clamp">{hit.text}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

function Bar({ label, value }: { label: string; value: number }) {
  return (
    <div className="bar">
      <span className="small-text muted">{label}</span>
      <span className="meter"><span style={{ width: percent(Math.max(0, Math.min(1, value))) }} /></span>
      <span className="small-text">{percent(value)}</span>
    </div>
  )
}
