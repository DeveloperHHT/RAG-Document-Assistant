import { CircleAlert, X } from 'lucide-react'

export default function Notice({ message, onClose }: { message: string | null; onClose: () => void }) {
  if (!message) return null
  return (
    <div className="notice" role="alert">
      <CircleAlert size={18} aria-hidden />
      <span>{message}</span>
      <button className="icon-button small" onClick={onClose} aria-label="Dismiss"><X size={16} /></button>
    </div>
  )
}
