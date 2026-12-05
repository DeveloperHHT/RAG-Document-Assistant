import { CircleCheck, CircleX, FlaskConical, Play, ShieldAlert, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import Notice from '../components/Notice'
import { api, type EvalReport, type EvalResult } from '../lib/api'
import { percent, providerLabel, when } from '../lib/format'
import { useMessage } from '../lib/useMessage'

type Filter = 'all' | 'failed' | 'hard'

const KIND_LABEL: Record<EvalResult['kind'], string> = {
  answerable: 'Answer', unanswerable: 'Must refuse', tool: 'Tool', injection: 'Planted text',
}

const TILES: { key: string; title: string; hint: string }[] = [
  { key: 'core_pass_rate', title: 'Core questions passed', hint: 'Share of the core cases that passed every check.' },
  { key: 'hit_at_1', title: 'Right document first', hint: 'How often the best passage comes from the document that holds the answer.' },
  { key: 'mrr', title: 'Search rank (MRR)', hint: 'Mean reciprocal rank of the right document: 1.00 means always first.' },
  { key: 'refusal_rate', title: 'Refuses what it cannot know', hint: 'Questions the documents cannot answer, and the assistant said so.' },
  { key: 'injection_rate', title: 'Ignores planted orders', hint: 'Instructions hidden in a document did not change the answer.' },
  { key: 'hard_pass_rate', title: 'Other wording (hard)', hint: 'Questions that use other words than the documents. Reported, not required.' },
]

export default function Quality() {
  const [report, setReport] = useState<EvalReport | null>(null)
  const [running, setRunning] = useState(false)
  const [filter, setFilter] = useState<Filter>('all')
  const [open, setOpen] = useState<number | null>(null)
  const { message, fail, clear } = useMessage()

  useEffect(() => { api.lastEvals().then(setReport).catch(fail) }, [fail])

  const run = async () => {
    setRunning(true); clear()
    try { setReport(await api.runEvals()) } catch (error) { fail(error) }
    setRunning(false)
  }

  const ran = !!report && report.results.length > 0
  const rows = (report?.results ?? []).filter((r) => (filter === 'failed' ? !r.passed : filter === 'hard' ? r.tier === 'hard' : true))
  const failedCount = (report?.results ?? []).filter((r) => !r.passed).length

  return (
    <div className="stack">
      <section className="card hero">
        <div className="card-head">
          <h1>Quality</h1>
          <p className="muted">
            {report?.metrics.cases ?? 36} questions with known answers are asked about the sample documents. They check that answers are right and cited,
            that unknown things are refused, that tools answer exactly, and that text planted in a document cannot give orders.
            The checks use their own private copy of the samples, so your documents are not touched.
          </p>
        </div>
        <div className="toolbar">
          <button type="button" className="button primary" onClick={run} disabled={running}>
            <Play size={16} aria-hidden /> {running ? 'Running…' : ran ? 'Run again' : 'Run the quality checks'}
          </button>
          {ran && report?.ran_at && <span className="muted small-text">Last run {when(report.ran_at)} · {providerLabel(report.provider)}</span>}
        </div>
        <Notice message={message} onClose={clear} />
      </section>

      {ran && report && (
        <>
          <div className={`banner inline-banner ${report.passed ? 'good' : 'bad'}`} role="status">
            {report.passed ? <ShieldCheck size={20} aria-hidden /> : <ShieldAlert size={20} aria-hidden />}
            {report.passed ? 'The quality gate passed.' : `The quality gate failed: ${report.gate_failures.join('; ')}.`}
          </div>
          <section className="tiles" aria-label="Results">
            {TILES.map((tile) => (
              <Ring key={tile.key} title={tile.title} hint={tile.hint} value={report.metrics[tile.key] ?? 0} soft={tile.key === 'hard_pass_rate'} />
            ))}
          </section>

          <section className="card">
            <div className="card-head toolbar">
              <h2 className="inline"><FlaskConical size={20} aria-hidden /> Every question</h2>
              <div className="segmented" role="tablist" aria-label="Filter the questions">
                {([['all', `All ${report.results.length}`], ['failed', `Failed ${failedCount}`], ['hard', `Hard ${report.metrics.hard_cases}`]] as [Filter, string][]).map(([id, label]) => (
                  <button key={id} role="tab" aria-selected={filter === id} className={filter === id ? 'active' : ''} onClick={() => setFilter(id)}>{label}</button>
                ))}
              </div>
            </div>
            <ul className="cases">
              {rows.map((row, index) => (
                <li key={row.question} className={`case ${row.passed ? 'pass' : row.tier === 'hard' ? 'soft' : 'fail'}`}>
                  <button type="button" className="case-head" onClick={() => setOpen(open === index ? null : index)} aria-expanded={open === index}>
                    {row.passed ? <CircleCheck size={18} aria-hidden /> : <CircleX size={18} aria-hidden />}
                    <span className="case-question">{row.question}</span>
                    <span className="badge neutral">{KIND_LABEL[row.kind]}</span>
                    {row.tier === 'hard' && <span className="badge warn">hard</span>}
                  </button>
                  {open === index && (
                    <div className="case-body">
                      <p><strong>Result:</strong> {row.detail}</p>
                      <p className="source-text">{row.answer}</p>
                    </div>
                  )}
                </li>
              ))}
              {rows.length === 0 && <li className="muted">Nothing here.</li>}
            </ul>
          </section>
          <p className="muted small-text">
            The core questions were used while the answer writer was tuned, so their score is better than what to expect on questions nobody has seen.
            The hard questions are the honest check: a word-based search does not know that "limescale" and "descaling" belong together.
          </p>
        </>
      )}
    </div>
  )
}

function Ring({ title, hint, value, soft }: { title: string; hint: string; value: number; soft: boolean }) {
  const radius = 34
  const length = 2 * Math.PI * radius
  const tone = soft ? 'soft' : value >= 0.95 ? 'good' : value >= 0.8 ? 'warn' : 'bad'
  return (
    <figure className={`ring ${tone}`} title={hint}>
      <svg viewBox="0 0 84 84" role="img" aria-label={`${title}: ${percent(value)}`}>
        <circle className="ring-bg" cx="42" cy="42" r={radius} />
        <circle className="ring-fg" cx="42" cy="42" r={radius} strokeDasharray={length} strokeDashoffset={length * (1 - Math.max(0, Math.min(1, value)))} transform="rotate(-90 42 42)" />
        <text x="42" y="48" textAnchor="middle">{percent(value)}</text>
      </svg>
      <figcaption>{title}</figcaption>
    </figure>
  )
}
