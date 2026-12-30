import { beforeEach, describe, expect, it } from 'vitest'
import { activeTokenStorage, hasValidToken } from './token'

describe('token', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
  })

  it('reports no login without an access token', () => {
    expect(hasValidToken()).toBe(false)
  })

  it('prefers localStorage for persistent login', () => {
    sessionStorage.setItem('access_token', 'session')
    localStorage.setItem('access_token', 'local')
    expect(activeTokenStorage()).toBe(localStorage)
    expect(hasValidToken()).toBe(true)
  })

  it('treats a future expiry as valid and a past expiry as expired', () => {
    sessionStorage.setItem('access_token', 'token')
    sessionStorage.setItem('token_expiry_access_token', String(Date.now() + 60_000))
    expect(hasValidToken()).toBe(true)

    sessionStorage.setItem('token_expiry_access_token', String(Date.now() - 1))
    expect(hasValidToken()).toBe(false)
  })

  it('accepts a token without an expiry entry', () => {
    sessionStorage.setItem('access_token', 'token')
    expect(hasValidToken()).toBe(true)
  })
})
