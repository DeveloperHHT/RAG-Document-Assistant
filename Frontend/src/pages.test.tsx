import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import Ask from './pages/Ask'
import Quality from './pages/Quality'
import { api, type Answer, type EvalReport } from './lib/api'
import { ChatProvider } from './lib/useChat'
import { StatusProvider } from './lib/useStatus'

vi.mock('./lib/api', async (original) => {
  const real = await original<typeof import('./lib/api')>()
  return { ...real, api: { status: vi.fn(), documents: vi.fn(), ask: vi.fn(), lastEvals: vi.fn(), runEvals: vi.fn() } }
})

const docs = [
  { id: 1, name: 'Manual.md', kind: 'markdown', pages: 1, words: 100, chunks: 3, size_bytes: 500, added_at: 1, sample: true },
  { id: 2, name: 'Policy.md', kind: 'markdown', pages: 1, words: 100, chunks: 3, size_bytes: 500, added_at: 1, sample: true },
] as const

const reply = (extra: Partial<Answer> = {}): Answer => ({
  question: 'q', answer: 'Two years [1].', refused: false, tool: null, provider: 'local', verified: true,
  sources: [{ number: 1, document_id: 1, document: 'Manual.md', page: 1, section: 'Warranty', text: 'Two years.', score: 0.5, support: 1, cited: true }],
  closest: [], warnings: [], elapsed_ms: 1, ...extra,
})

function renderAsk() {
  return render(
    <MemoryRouter><StatusProvider><ChatProvider><Ask /></ChatProvider></StatusProvider></MemoryRouter>,
  )
}

beforeEach(() => {
  vi.mocked(api.status).mockResolvedValue({ version: '1', provider: 'local', model: null, embedder: 'h', documents: 2, chunks: 6, samples_loaded: true,
    settings: { chunk_words: 110, chunk_overlap: 25, top_k: 4, min_support: 0.5, max_upload_mb: 15 } })
  vi.mocked(api.documents).mockResolvedValue([...docs] as never)
  vi.mocked(api.ask).mockResolvedValue(reply())
})
afterEach(() => vi.clearAllMocks())

describe('Ask page', () => {
  it('answers an example question and then keeps the conversation', async () => {
    renderAsk()
    await userEvent.click(await screen.findByRole('button', { name: 'How do I fix a puncture?' }))
    expect(await screen.findByText('Cites its sources')).toBeInTheDocument()
    expect(api.ask).toHaveBeenCalledWith('How do I fix a puncture?', null, [])
    expect(screen.queryByText('Ask your documents')).not.toBeInTheDocument()
  })
  it('sends with Enter, keeps Shift+Enter for a new line, and passes earlier answers as history', async () => {
    renderAsk()
    const box = await screen.findByRole('textbox', { name: 'Your question' })
    await userEvent.type(box, 'First question{Enter}')
    await screen.findByText('Cites its sources')
    await userEvent.type(box, 'Second{Shift>}{Enter}{/Shift}line')
    expect(box).toHaveValue('Second\nline')
    await userEvent.keyboard('{Enter}')
    await waitFor(() => expect(api.ask).toHaveBeenCalledTimes(2))
    expect(vi.mocked(api.ask).mock.calls[1][2]).toEqual([{ question: 'First question', answer: 'Two years [1].' }])
  })
  it('limits the search to the chosen documents', async () => {
    renderAsk()
    await userEvent.click(await screen.findByRole('button', { name: 'Policy' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Your question' }), 'Question{Enter}')
    await waitFor(() => expect(api.ask).toHaveBeenCalledWith('Question', [2], []))
  })
  it('shows the server error instead of an answer', async () => {
    vi.mocked(api.ask).mockRejectedValue(new Error('claude: the service answered 401.'))
    renderAsk()
    await userEvent.type(await screen.findByRole('textbox', { name: 'Your question' }), 'x{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('the service answered 401')
  })
  it('asks for documents when the library is empty', async () => {
    vi.mocked(api.documents).mockResolvedValue([])
    vi.mocked(api.status).mockResolvedValue({ ...(await api.status()), documents: 0, samples_loaded: false })
    renderAsk()
    expect(await screen.findByRole('link', { name: /Add documents first/ })).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Your question' })).toBeDisabled()
  })
})

describe('Quality page', () => {
  const report: EvalReport = {
    provider: 'local', ran_at: 1_700_000_000, passed: true, gate: {}, gate_failures: [],
    metrics: { cases: 2, core_pass_rate: 1, hit_at_1: 1, mrr: 1, refusal_rate: 1, injection_rate: 1, hard_pass_rate: 0, hard_cases: 1 },
    results: [
      { question: 'Easy one?', kind: 'answerable', tier: 'core', passed: true, answer: 'yes [1]', refused: false, detail: 'ok', rank: 1, elapsed_ms: 1 },
      { question: 'Other words?', kind: 'answerable', tier: 'hard', passed: false, answer: 'I could not find this', refused: true, detail: 'refused', rank: null, elapsed_ms: 1 },
    ],
  }
  it('runs the checks and filters the list', async () => {
    vi.mocked(api.lastEvals).mockResolvedValue({ ...report, results: [], passed: null })
    vi.mocked(api.runEvals).mockResolvedValue(report)
    render(<MemoryRouter><Quality /></MemoryRouter>)
    await userEvent.click(await screen.findByRole('button', { name: /Run the quality checks/ }))
    expect(await screen.findByText('The quality gate passed.')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Core questions passed: 100%' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: 'Failed 1' }))
    expect(screen.queryByText('Easy one?')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Other words\?/ }))
    expect(screen.getByText('refused')).toBeInTheDocument()
  })
  it('shows a failed gate', async () => {
    vi.mocked(api.lastEvals).mockResolvedValue({ ...report, passed: false, gate_failures: ['core_pass_rate is 0.50'] })
    render(<MemoryRouter><Quality /></MemoryRouter>)
    expect(await screen.findByText(/The quality gate failed: core_pass_rate is 0.50/)).toBeInTheDocument()
  })
})
