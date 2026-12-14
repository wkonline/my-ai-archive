import { defineStore } from 'pinia'
import request from '../api/request'

export const useMenuColumnsStore = defineStore('menuColumns', {
  state: () => ({
    rows: [],
    loaded: false,
    loading: false,
  }),
  actions: {
    async load(force = false) {
      if (this.loaded && !force) return this.rows
      this.loading = true
      try {
        const data = await request.get('/menu-columns/')
        this.rows = Array.isArray(data) ? data : (data.results || [])
        this.loaded = true
        return this.rows
      } finally {
        this.loading = false
      }
    },
  },
})
