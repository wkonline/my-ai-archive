import { describe, expect, it } from 'vitest'
import { mediaUrl } from './media'

describe('mediaUrl', () => {
  it('keeps API media paths and query strings same-origin', () => {
    expect(mediaUrl('/api/media/product/a.png?token=1'))
      .toBe('/api/media/product/a.png?token=1')
    expect(mediaUrl('/media/contract/a.pdf')).toBe('/media/contract/a.pdf')
  })

  it('returns empty for empty input and keeps absolute URLs', () => {
    expect(mediaUrl('')).toBe('')
    expect(mediaUrl('https://cdn.example.com/a.png'))
      .toBe('https://cdn.example.com/a.png')
  })
})
