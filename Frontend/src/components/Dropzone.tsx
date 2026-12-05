import { UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'

interface Props { onFiles: (files: File[]) => void; busy: boolean; maxMb: number }

export default function Dropzone({ onFiles, busy, maxMb }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)

  const take = (list: FileList | null) => {
    const files = list ? Array.from(list) : []
    if (files.length) onFiles(files)
    if (input.current) input.current.value = ''
  }

  return (
    <div
      className={`dropzone${over ? ' over' : ''}`}
      onDragOver={(event) => { event.preventDefault(); setOver(true) }}
      onDragLeave={() => setOver(false)}
      onDrop={(event) => { event.preventDefault(); setOver(false); take(event.dataTransfer.files) }}
    >
      <UploadCloud size={38} aria-hidden />
      <strong>Drop documents here</strong>
      <span className="muted">PDF, Markdown or text files, up to {maxMb} MB each</span>
      <button type="button" className="button primary" disabled={busy} onClick={() => input.current?.click()}>
        {busy ? 'Reading…' : 'Choose files'}
      </button>
      <input ref={input} type="file" multiple hidden accept=".pdf,.md,.markdown,.txt" data-testid="file-input"
        onChange={(event) => take(event.target.files)} />
    </div>
  )
}
