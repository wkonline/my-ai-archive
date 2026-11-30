/**
 * 复制文本到剪贴板。
 *
 * 程序部署在 NAS 的局域网地址（http://192.168.1.202:8001），属于非安全上下文，
 * 浏览器不提供 navigator.clipboard。因此必须先走 execCommand 兜底，
 * 否则「复制密码」在真实部署环境里必然失败——只在 localhost 测试是发现不了的。
 */
export async function copyText(text) {
  const value = String(text ?? '')

  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(value)
      return true
    } catch {
      // 用户拒绝授权等情况，继续尝试兜底方案
    }
  }

  return legacyCopy(value)
}

function legacyCopy(value) {
  const ta = document.createElement('textarea')
  ta.value = value
  // 固定定位到视口外，避免复制瞬间页面跳动或出现滚动条
  ta.style.position = 'fixed'
  ta.style.top = '-9999px'
  ta.style.opacity = '0'
  ta.setAttribute('readonly', '')
  document.body.appendChild(ta)
  try {
    ta.select()
    ta.setSelectionRange(0, value.length)
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    document.body.removeChild(ta)
  }
}
