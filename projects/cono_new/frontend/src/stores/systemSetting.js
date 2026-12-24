/**
 * 系统设置 Store
 *
 * 列表页默认每页条数由管理员在「系统设置」页配置，存在数据库里。
 * 各列表页启动时通过 pageSize 取用，避免每页都硬编码 50。
 *
 * 取值优先级：本地已加载的设置 > 后端返回 > 兜底 50。
 * 设置页保存后会调用 refresh()，其它页面下次进入即用新值。
 *
 * 网站标题同理，存库后由管理员在设置页修改，前端统一通过 applyTitle() 写到
 * document.title，避免各页面各自拼标题。
 */
import { defineStore } from 'pinia'
import request from '../api/request'

export const FALLBACK_PAGE_SIZE = 50

// 未配置标题时的默认值，与 index.html 里的 <title> 保持一致
export const DEFAULT_SITE_TITLE = '科诺智能管理平台'

/**
 * 把标题写进浏览器标签页。
 * 传空值时退回默认标题，保证标签页不会变成空白。
 */
export function applySiteTitle(title) {
  document.title = (title || '').trim() || DEFAULT_SITE_TITLE
}

export const useSystemSettingStore = defineStore('systemSetting', {
  state: () => ({
    pageSize: FALLBACK_PAGE_SIZE,
    siteTitle: DEFAULT_SITE_TITLE,
    maintenanceMode: false,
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
          this.siteTitle = (row?.site_title || '').trim() || DEFAULT_SITE_TITLE
          this.maintenanceMode = Boolean(row?.maintenance_mode)
        } catch {
          // 拿不到设置时保持兜底值，列表页照常工作
        } finally {
          this.loaded = true
          this._loading = null
        }
        applySiteTitle(this.siteTitle)
        return this.pageSize
      })()
      return this._loading
    },

    /**
     * 登录页专用：此时还没有 token，走公开接口只取标题。
     * 失败时保持默认标题，不影响登录流程。
     */
    async loadPublicTitle() {
      try {
        const d = await request.get('/site-title/', { silent: true })
        this.siteTitle = (d?.site_title || '').trim() || DEFAULT_SITE_TITLE
        this.maintenanceMode = Boolean(d?.maintenance_mode)
      } catch {
        this.siteTitle = DEFAULT_SITE_TITLE
      }
      applySiteTitle(this.siteTitle)
      return this.siteTitle
    },

    async refresh() {
      return this.load(true)
    },
  },
})
