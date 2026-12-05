import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import Citations from './components/Citations'
import DocumentCard from './components/DocumentCard'
import Dropzone from './components/Dropzone'
import MessageView from './components/MessageView'
import type { Answer, DocumentInfo, Source } from './lib/api'
import type { ChatMessage } from './lib/useChat'

const source = (number: number, cited: boolean, text = 'The warranty is 2 years from the date of purchase.'): Source => ({
  number, document_id: 1, document: 'Manual.md', page: 1, section: 'Warranty', text, score: 0.62, support: 0.9, cited,
})

const answer = (extra: Partial<Answer> = {}): Answer => ({
  question: 'How long is the warranty?', answer: 'The warranty is 2 years [1].', refused: false, tool: null, provider: 'local',
  verified: true, sources: [source(1, true), source(2, false, 'Rinse the tank.')], closest: [], warnings: [], elapsed_ms: 0.8, ...extra,
})

const message = (extra: Partial<ChatMessage> = {}): ChatMessage => ({ id: 1, question: 'How long is the warranty?', answer: answer(), error: null, pending: false, ...extra })

describe('Citations', () => {
  it('draws a button for each mark and reports the number', async () => {
    const onPick = vi.fn()
    render(<Citations text="Yes [1] and [2]." onPick={onPick} active={null} />)
    await userEvent.click(screen.getByRole('button', { name: 'Show source 2' }))
    expect(onPick).toHaveBeenCalledWith(2)
  })
})

describe('MessageView', () => {
  it('shows the answer, a cited badge and the sources with a highlighted keyword', () => {
    render(<MessageView message={message()} />)
    expect(screen.getByText('Cites its sources')).toBeInTheDocument()
    expect(screen.getByText('Used')).toBeInTheDocument()
    expect(screen.getByText('Also read')).toBeInTheDocument()
    expect(document.querySelector('mark')?.textContent).toBe('warranty')
  })
  it('opens a source when its citation is clicked', async () => {
    render(<MessageView message={message()} />)
    const card = document.getElementById('source-1')!
    expect(card).not.toHaveClass('open')
    await userEvent.click(screen.getByRole('button', { name: 'Show source 1', hidden: false }))
    expect(card).toHaveClass('open')
  })
  it('says plainly when the documents do not contain the answer', () => {
    render(<MessageView message={message({ answer: answer({ refused: true, answer: 'I could not find this in the documents.', sources: [], closest: [source(1, false)] }) })} />)
    expect(screen.getByText('Not in your documents')).toBeInTheDocument()
    expect(screen.getByText('The closest passages, which do not answer it')).toBeInTheDocument()
    expect(screen.queryByText('Cites its sources')).not.toBeInTheDocument()
  })
  it('labels tool answers and warns about answers without a source', () => {
    const { rerender } = render(<MessageView message={message({ answer: answer({ tool: 'calculator', answer: '6 * 7 = 42', sources: [] }) })} />)
    expect(screen.getByText('Calculator')).toBeInTheDocument()
    rerender(<MessageView message={message({ answer: answer({ verified: false, warnings: ['The answer does not cite a source.'] }) })} />)
    expect(screen.getByText('No source cited')).toBeInTheDocument()
    expect(screen.getByText('The answer does not cite a source.')).toBeInTheDocument()
  })
  it('shows progress and errors', () => {
    const { rerender } = render(<MessageView message={message({ answer: null, pending: true })} />)
    expect(screen.getByRole('status', { name: /looking through/i })).toBeInTheDocument()
    rerender(<MessageView message={message({ answer: null, error: 'Cannot reach the server.' })} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Cannot reach the server.')
  })
})

const doc: DocumentInfo = { id: 4, name: 'Policy.pdf', kind: 'pdf', pages: 3, words: 1200, chunks: 9, size_bytes: 2048, added_at: 1_700_000_000, sample: false }

describe('DocumentCard', () => {
  it('needs two clicks to delete', async () => {
    const onRemove = vi.fn()
    render(<DocumentCard document={doc} onPassages={() => undefined} onRemove={onRemove} />)
    expect(screen.getByText(/3 pages · 1,200 words · 9 passages/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Delete Policy.pdf' }))
    expect(onRemove).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Really delete?' }))
    expect(onRemove).toHaveBeenCalledOnce()
  })
})

describe('Dropzone', () => {
  it('hands over chosen and dropped files', async () => {
    const onFiles = vi.fn()
    render(<Dropzone onFiles={onFiles} busy={false} maxMb={15} />)
    const file = new File(['x'], 'a.md', { type: 'text/markdown' })
    await userEvent.upload(screen.getByTestId('file-input'), file)
    expect(onFiles).toHaveBeenCalledWith([file])
    const zone = screen.getByText('Drop documents here').parentElement!
    const dropped = new File(['y'], 'b.txt')
    const dropEvent = new Event('drop', { bubbles: true }) as unknown as DragEvent
    Object.defineProperty(dropEvent, 'dataTransfer', { value: { files: [dropped] } })
    zone.dispatchEvent(dropEvent)
    expect(onFiles).toHaveBeenLastCalledWith([dropped])
  })
  it('is disabled while reading', () => {
    render(<Dropzone onFiles={() => undefined} busy maxMb={15} />)
    expect(within(screen.getByText('Drop documents here').parentElement!).getByRole('button')).toBeDisabled()
  })
})
