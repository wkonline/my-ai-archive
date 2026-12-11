export function mediaUrl(url) {
  if (!url) return ''
  try {
    const parsed = new URL(url, window.location.origin)
    // API 可能返回 8002 的绝对地址；媒体统一由当前站点 /media/ 提供
    if (parsed.pathname.startsWith('/media/') || parsed.pathname.startsWith('/api/media/')) {
      return parsed.pathname + parsed.search
    }
    return parsed.href
  } catch {
    return url
  }
}
