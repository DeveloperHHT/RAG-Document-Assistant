import { useCallback, useState } from 'react'
import { ApiError } from './api'

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'Something went wrong.'
}

/** A message that clears itself when set to null. */
export function useMessage() {
  const [message, setMessage] = useState<string | null>(null)
  const fail = useCallback((error: unknown) => setMessage(errorMessage(error)), [])
  const clear = useCallback(() => setMessage(null), [])
  return { message, fail, clear }
}
