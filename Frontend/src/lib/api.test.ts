import { api, ApiError } from './api'

afterEach(() => vi.restoreAllMocks())

const reply = (body: unknown, status = 200) => vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status }))

describe('api', () => {
  it('reads the server message of a failed request', async () => {
    reply({ detail: 'Type a question first.' }, 422)
    await expect(api.ask('', null, [])).rejects.toMatchObject({ message: 'Type a question first.', status: 422 })
  })
  it('reads the first message of a validation list', async () => {
    reply({ detail: [{ msg: 'Input should be at most 1500 characters' }] }, 422)
    await expect(api.ask('x', null, [])).rejects.toThrow('at most 1500')
  })
  it('explains an unreachable server', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('failed'))
    const error = await api.status().catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(0)
    expect(error.message).toContain('Cannot reach the server')
  })
  it('sends the question, the chosen documents and the history', async () => {
    const spy = reply({ answer: 'ok' })
    await api.ask('How long?', [2, 3], [{ question: 'a', answer: 'b' }])
    const [url, init] = spy.mock.calls[0]
    expect(url).toBe('/api/ask')
    expect(JSON.parse(String(init?.body))).toEqual({ question: 'How long?', document_ids: [2, 3], history: [{ question: 'a', answer: 'b' }] })
  })
  it('searches all documents when none is chosen', async () => {
    const spy = reply({ answer: 'ok' })
    await api.ask('q', [], [])
    expect(JSON.parse(String(spy.mock.calls[0][1]?.body)).document_ids).toBeNull()
  })
  it('uploads files as a form', async () => {
    const spy = reply({ added: [], duplicates: [], errors: [] })
    await api.upload([new File(['hi'], 'a.md')])
    const body = spy.mock.calls[0][1]?.body as FormData
    expect(body.getAll('files')).toHaveLength(1)
  })
  it('encodes the search text', async () => {
    const spy = reply([])
    await api.search('tyre & pressure', 3)
    expect(spy.mock.calls[0][0]).toBe('/api/search?q=tyre%20%26%20pressure&k=3')
  })
})
