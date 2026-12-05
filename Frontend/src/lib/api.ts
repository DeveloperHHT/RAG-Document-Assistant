export interface Status {
  version: string
  provider: string
  model: string | null
  embedder: string
  documents: number
  chunks: number
  samples_loaded: boolean
  settings: { chunk_words: number; chunk_overlap: number; top_k: number; min_support: number; max_upload_mb: number }
}

export interface DocumentInfo {
  id: number
  name: string
  kind: 'pdf' | 'markdown' | 'text'
  pages: number
  words: number
  chunks: number
  size_bytes: number
  added_at: number
  sample: boolean
}

export interface Chunk { ordinal: number; page: number; section: string; text: string }

export interface Source {
  number: number
  document_id: number
  document: string
  page: number
  section: string
  text: string
  score: number
  support: number
  cited: boolean
}

export interface Answer {
  question: string
  answer: string
  refused: boolean
  tool: string | null
  provider: string
  verified: boolean
  sources: Source[]
  closest: Source[]
  warnings: string[]
  elapsed_ms: number
}

export interface UploadResult {
  added: DocumentInfo[]
  duplicates: string[]
  errors: { name: string; error: string }[]
}

export interface SearchHit {
  document: string
  document_id: number
  page: number
  section: string
  text: string
  score: number
  dense: number
  lexical: number
  support: number
}

export interface EvalResult {
  question: string
  kind: 'answerable' | 'unanswerable' | 'tool' | 'injection'
  tier: 'core' | 'hard'
  passed: boolean
  answer: string
  refused: boolean
  detail: string
  rank: number | null
  elapsed_ms: number
}

export interface EvalReport {
  provider: string
  ran_at: number | null
  passed: boolean | null
  metrics: Record<string, number>
  gate: Record<string, number>
  gate_failures: string[]
  results: EvalResult[]
}

export interface Turn { question: string; answer: string }

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message)
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, init)
  } catch {
    throw new ApiError('Cannot reach the server. Is it still running?', 0)
  }
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') detail = body.detail
      else if (Array.isArray(body.detail) && body.detail[0]?.msg) detail = String(body.detail[0].msg)
    } catch { /* keep the generic text */ }
    throw new ApiError(detail, response.status)
  }
  return response.json() as Promise<T>
}

const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  status: () => request<Status>('/api/status'),
  documents: () => request<DocumentInfo[]>('/api/documents'),
  upload(files: File[]) {
    const form = new FormData()
    for (const file of files) form.append('files', file, file.name)
    return request<UploadResult>('/api/documents', { method: 'POST', body: form })
  },
  addSamples: () => request<{ added: string[] }>('/api/documents/samples', { method: 'POST' }),
  remove: (id: number) => request<{ removed: number }>(`/api/documents/${id}`, { method: 'DELETE' }),
  removeSamples: () => request<{ removed: number }>('/api/documents?samples_only=true', { method: 'DELETE' }),
  chunks: (id: number) => request<{ document: DocumentInfo; chunks: Chunk[] }>(`/api/documents/${id}/chunks`),
  ask: (question: string, documentIds: number[] | null, history: Turn[]) =>
    request<Answer>('/api/ask', json({ question, document_ids: documentIds && documentIds.length ? documentIds : null, history })),
  search: (q: string, k = 4) => request<SearchHit[]>(`/api/search?q=${encodeURIComponent(q)}&k=${k}`),
  lastEvals: () => request<EvalReport>('/api/evals'),
  runEvals: () => request<EvalReport>('/api/evals', { method: 'POST' }),
}
