import request from '../api/request'
import { ElMessage } from 'element-plus'

function parseFilename(disposition, fallback) {
  if (!disposition) return fallback
  // 优先取 RFC 5987 的 filename*，兼容中文文件名
  const utf8 = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (utf8) return decodeURIComponent(utf8[1])
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain ? plain[1] : fallback
}

function canPromptSavePath() {
  return typeof window !== 'undefined' && window.isSecureContext
    && typeof window.showSaveFilePicker === 'function'
}

async function pickSaveHandle(name) {
  const ext = name.includes('.') ? name.slice(name.lastIndexOf('.')) : ''
  const types = ext.toLowerCase() === '.pdf'
    ? [{ description: 'PDF 文件', accept: { 'application/pdf': ['.pdf'] } }]
    : undefined
  return window.showSaveFilePicker({ suggestedName: name, types })
}

async function saveBlobResponse(config, fallbackName, { saveAs = false } = {}) {
  let handle = null
  const promptSavePath = saveAs && canPromptSavePath()
  if (saveAs && !promptSavePath) {
    ElMessage.info('当前浏览器不支持弹出保存路径，文件将下载到默认下载目录')
  }
  if (promptSavePath) {
    try {
      handle = await pickSaveHandle(fallbackName)
    } catch (error) {
      // 用户取消保存时不再发起生成请求；其他异常退回普通下载。
      if (error?.name === 'AbortError') return
    }
  }

  let response
  try {
    response = await request({ ...config, responseType: 'blob', rawResponse: true })
  } catch (error) {
    // 出错时后端返回 JSON blob，读出来给出可读提示（覆盖拦截器的通用「请求失败」）
    const blob = error?.response?.data
    let shown = false
    if (blob instanceof Blob) {
      try {
        const detail = JSON.parse(await blob.text())?.detail
        if (detail) {
          ElMessage.closeAll()
          ElMessage.error(detail)
          shown = true
        }
      } catch { /* 保留拦截器的通用提示 */ }
    }
    if (!shown) ElMessage.error('下载失败')
    return
  }

  const name = parseFilename(response.headers?.['content-disposition'], fallbackName)
  if (handle) {
    try {
      const writable = await handle.createWritable()
      await writable.write(response.data)
      await writable.close()
      ElMessage.success('PDF 已保存')
      return
    } catch {
      ElMessage.error('保存失败')
      return
    }
  }

  const href = URL.createObjectURL(response.data)
  const link = document.createElement('a')
  link.href = href
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(href)
}

// 导出接口需要 Authorization 头，window.open 不会带 token 必然 401，
// 所以统一走 axios 取 blob 再触发下载。
export function download(url, params = {}, fallbackName = 'download.xlsx', options = {}) {
  return saveBlobResponse({ method: 'get', url, params }, fallbackName, options)
}

export function downloadPost(url, data = {}, fallbackName = 'download.pdf', options = {}) {
  return saveBlobResponse({ method: 'post', url, data, timeout: 120000 }, fallbackName, options)
}
