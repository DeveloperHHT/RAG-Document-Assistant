export function percent(value: number, digits = 0): string {
  return `${(value * 100).toFixed(digits)}%`
}

export function bytes(size: number): string {
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

export function when(seconds: number): string {
  return new Date(seconds * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`
}

export function providerLabel(provider: string): string {
  return ({ local: 'Local answers', anthropic: 'Claude', openai: 'OpenAI', gemini: 'Gemini' } as Record<string, string>)[provider] ?? provider
}
