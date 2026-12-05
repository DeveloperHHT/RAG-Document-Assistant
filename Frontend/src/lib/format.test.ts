import { bytes, percent, plural, providerLabel } from './format'

it('formats numbers for people', () => {
  expect(percent(0.956)).toBe('96%')
  expect(percent(0.9561, 1)).toBe('95.6%')
  expect(bytes(900)).toBe('900 B')
  expect(bytes(2048)).toBe('2.0 KB')
  expect(bytes(5 * 1024 * 1024)).toBe('5.0 MB')
  expect(plural(1, 'page')).toBe('1 page')
  expect(plural(3, 'passage')).toBe('3 passages')
  expect(providerLabel('local')).toBe('Local answers')
  expect(providerLabel('anthropic')).toBe('Claude')
  expect(providerLabel('other')).toBe('other')
})
