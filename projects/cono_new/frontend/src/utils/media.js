import request from '../api/request'

export function mediaUrl(url) {
  if (!url) return ''
  try {
    const parsed = new URL(url, window.location.origin)
    // 产品图片由 API 的 serve_media 提供。不能改写成 /media/：生产环境
    // /media/ 指向旧系统媒体目录，产品图片实际保存在 API 的 MEDIA_ROOT。
    if (parsed.pathname.startsWith('/api/media/')) {
      return parsed.pathname + parsed.search
    }
    if (parsed.pathname.startsWith('/media/')) {
      return parsed.pathname + parsed.search
    }
    return parsed.href
  } catch {
    return url
  }
}

export async function mediaFallback(url) {
  if (!url) return ''
  const path = url
    .replace(/^https?:\/\/[^/]+/, '')
    .replace(/^\/api\/api\/media\//, '/media/')
    .replace(/^\/api\/media\//, '/media/')
  const res = await request.get(path, {
    params: { format: 'json' },
    timeout: 120000,
    silent: true,
  })
  return res?.data_url || ''
}
