import { describe, expect, it } from 'vitest'
import { applySearchResults, mergeSelectedOption } from './dropdownOptions'

describe('dropdownOptions', () => {
  it('prepends the selected option without duplicating it', () => {
    const list = [{ id: 2, company_name: '乙' }]
    expect(mergeSelectedOption(list, 1, '甲')).toEqual([
      { id: 1, company_name: '甲' },
      { id: 2, company_name: '乙' },
    ])
    expect(mergeSelectedOption(list, 2, '乙')).toBe(list)
    expect(mergeSelectedOption(list, null, '')).toBe(list)
  })

  it('keeps the selected option when search results replace the list', () => {
    const previous = [{ id: 9, company_name: '已选客户' }]
    const results = [{ id: 1, company_name: '搜索结果' }]
    expect(applySearchResults(results, 9, previous)).toEqual([
      { id: 9, company_name: '已选客户' },
      { id: 1, company_name: '搜索结果' },
    ])
  })

  it('uses the configured label field for archives', () => {
    expect(mergeSelectedOption([], 3, 'SN003', 'serial_number')).toEqual([
      { id: 3, serial_number: 'SN003' },
    ])
  })
})
