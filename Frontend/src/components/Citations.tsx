import { splitCitations } from '../lib/text'

/** Answer text where every [n] becomes a small button that points at source n. */
export default function Citations({ text, onPick, active }: { text: string; onPick: (number: number) => void; active: number | null }) {
  return (
    <p className="answer-text">
      {splitCitations(text).map((piece, index) =>
        piece.kind === 'text' ? (
          <span key={index}>{piece.text}</span>
        ) : (
          <button key={index} type="button" className={`cite${active === piece.number ? ' active' : ''}`}
            onClick={() => onPick(piece.number)} aria-label={`Show source ${piece.number}`}>
            {piece.number}
          </button>
        ),
      )}
    </p>
  )
}
