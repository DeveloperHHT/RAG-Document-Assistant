export type Piece = { kind: 'text'; text: string } | { kind: 'cite'; number: number }

/** Splits an answer into plain text and its citation marks like [1], so each mark can be drawn as a button. */
export function splitCitations(text: string): Piece[] {
  const pieces: Piece[] = []
  let last = 0
  for (const match of text.matchAll(/\[(\d{1,2})\]/g)) {
    const index = match.index ?? 0
    if (index > last) pieces.push({ kind: 'text', text: text.slice(last, index) })
    pieces.push({ kind: 'cite', number: Number(match[1]) })
    last = index + match[0].length
  }
  if (last < text.length) pieces.push({ kind: 'text', text: text.slice(last) })
  return pieces
}

const SKIP = new Set(['what', 'when', 'where', 'which', 'who', 'whom', 'whose', 'how', 'does', 'do', 'did', 'the', 'and', 'for', 'with', 'from', 'that', 'this', 'are', 'was', 'were', 'can', 'could', 'should', 'would', 'about', 'have', 'has', 'into', 'your', 'you'])

/** The words of the question worth marking in a passage (4 letters or more, no question words). */
export function keywords(question: string): string[] {
  const seen = new Set<string>()
  for (const word of question.toLowerCase().match(/[\p{L}\p{N}]+/gu) ?? []) {
    if (word.length >= 4 && !SKIP.has(word)) seen.add(word.replace(/(ing|ed|es|s|e)$/, ''))
  }
  return [...seen].filter((word) => word.length >= 3)
}

export interface Part { text: string; hit: boolean }

/** Cuts a passage into parts so the words of the question can be highlighted. */
export function highlight(text: string, terms: string[]): Part[] {
  if (!terms.length) return [{ text, hit: false }]
  const escaped = terms.map((term) => term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const pattern = new RegExp(`(\\b(?:${escaped.join('|')})[\\p{L}\\p{N}]*)`, 'giu')
  return text.split(pattern).map((part, index) => ({ text: part, hit: index % 2 === 1 })).filter((part) => part.text)
}
