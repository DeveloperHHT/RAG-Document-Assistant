import { highlight, keywords, splitCitations } from './text'

describe('splitCitations', () => {
  it('turns [n] marks into pieces', () => {
    expect(splitCitations('Two years [1]. Not in a dishwasher [2][3].')).toEqual([
      { kind: 'text', text: 'Two years ' }, { kind: 'cite', number: 1 },
      { kind: 'text', text: '. Not in a dishwasher ' }, { kind: 'cite', number: 2 }, { kind: 'cite', number: 3 }, { kind: 'text', text: '.' },
    ])
  })
  it('leaves other brackets alone', () => {
    expect(splitCitations('array[index] and [a]')).toEqual([{ kind: 'text', text: 'array[index] and [a]' }])
  })
})

describe('keywords', () => {
  it('keeps content words and drops question words and short words', () => {
    expect(keywords('What is the warranty on the coffee machine?')).toEqual(['warranty', 'coffe', 'machin'])
  })
})

describe('highlight', () => {
  it('marks words that start with a term, in the right places', () => {
    const parts = highlight('The warranty covers two years of warranties.', ['warrant'])
    expect(parts.filter((p) => p.hit).map((p) => p.text)).toEqual(['warranty', 'warranties'])
    expect(parts.map((p) => p.text).join('')).toBe('The warranty covers two years of warranties.')
  })
  it('does not shift when the text starts or ends with a match', () => {
    const parts = highlight('Warranty text warranty', ['warrant'])
    expect(parts.map((p) => p.hit)).toEqual([true, false, true])
  })
  it('returns the text untouched without terms and escapes special characters', () => {
    expect(highlight('plain', [])).toEqual([{ text: 'plain', hit: false }])
    expect(() => highlight('a (b)', ['(b'])).not.toThrow()
  })
})
