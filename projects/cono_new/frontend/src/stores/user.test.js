import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('../api/auth', () => ({
  login: vi.fn(),
  getMenus: vi.fn(),
}))

import { useUserStore } from './user'

describe('user store permissions', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
    setActivePinia(createPinia())
  })

  it('grants every permission to admin', () => {
    const store = useUserStore()
    store.user = { role: 'admin' }
    store.permissions = []
    expect(store.hasPerm('anything')).toBe(true)
  })

  it('checks explicit permission codes for non-admin users', () => {
    const store = useUserStore()
    store.user = { role: 'saler' }
    store.permissions = ['contract_list']
    expect(store.hasPerm('contract_list')).toBe(true)
    expect(store.hasPerm('contract_delete')).toBe(false)
  })
})
