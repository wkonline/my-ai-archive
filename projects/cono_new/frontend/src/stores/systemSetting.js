/**
 * 系统设置 Store
 *
 * 列表页默认每页条数由管理员在「系统设置」页配置，存在数据库里。
 * 各列表页启动时通过 pageSize 取用，避免每页都硬编码 50。
 *
 * 取值优先级：本地已加载的设置 > 后端返回 > 兜底 50。
 * 设置页保存后会调用 refresh()，其它页面下次进入即用新值。
 */
import { defineStore } from 'pinia'
import request from '../api/request'

export const FALLBACK_PAGE_SIZE = 50

export const useSystemSettingStore = defineStore('systemSetting', {
  state: () => ({
    pageSize: FALLBACK_PAGE_SIZE,
    loaded: false,
    _loading: null,
  }),

  actions: {
    async load(force = false) {
      if (this.loaded && !force) return this.pageSize
      // 并发调用共用一个请求，避免首屏多个列表页同时打开时打一串重复请求
      if (this._loading) return this._loading
      this._loading = (async () => {
        try {
          const d = await request.get('/system-setting/', { silent: true })
          const row = (d.results && d.results[0]) || d
          const size = Number(row?.page_size)
          if (size > 0) this.pageSize = size
        } catch {
          // 拿不到设置时保持兜底值，列表页照常工作
        } finally {
          this.loaded = true
          this._loading = null
        }
        return this.pageSize
      })()
      return this._loading
    },

    async refresh() {
      return this.load(true)
    },
  },
})
