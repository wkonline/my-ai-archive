import { onMounted, onBeforeUnmount } from 'vue'

const MOBILE_MAX = 768

// 手机端把操作列 display:none 隐藏后，Element Plus 仍按列声明的 width 计入
// 表格总宽，滑到最右会撞上一段空白。Element 用内联 width 锁定 table 与
// colgroup，CSS 覆盖无效（实测 visibility:collapse、col display:none 均不生效），
// 只能在运行时把隐藏列的宽度真正置 0。
// Element 在窗口尺寸变化后会重写 colgroup，因此每轮都重新纠正，而不是只做一次。
export function useMobileTableTrim() {
  let timer = null
  let observer = null
  let rafId = 0

  const isMobile = () => window.innerWidth <= MOBILE_MAX

  // 只在确实被裁剪过时才还原，并交还宽度控制权给 Element（清空内联 width）。
  // 未经裁剪的表格一律不碰，否则会把 Element 算好的列宽打乱。
  function restore(table) {
    const trimmed = table.querySelector('colgroup col[data-trimmed]')
    if (!trimmed) return
    const hdr = table.querySelector('.el-table__header')
    const body = table.querySelector('.el-table__body')
    ;[hdr, body].forEach(t => {
      if (!t) return
      t.style.width = ''
      t.querySelectorAll('colgroup col[data-trimmed]').forEach(c => {
        if (c.dataset.origWidth) c.setAttribute('width', c.dataset.origWidth)
        c.style.width = ''
        delete c.dataset.trimmed
        delete c.dataset.origWidth
      })
    })
    table.classList.remove('is-h-scrollable')
  }

  function applyTable(table) {
    const hdr = table.querySelector('.el-table__header')
    if (!hdr) return
    const ths = [...hdr.querySelectorAll('th')]
    const hdrCols = [...hdr.querySelectorAll('colgroup col')]
    if (!ths.length || !hdrCols.length) return
    if (hdr.getBoundingClientRect().width <= 0) return

    const body = table.querySelector('.el-table__body')
    const bodyCols = body ? [...body.querySelectorAll('colgroup col')] : []

    if (!isMobile()) {
      restore(table)
      return
    }

    let changed = false
    ths.forEach((th, i) => {
      if (getComputedStyle(th).display !== 'none') return
      ;[hdrCols[i], bodyCols[i]].forEach(c => {
        if (!c) return
        if (!c.dataset.trimmed) {
          c.dataset.origWidth = c.getAttribute('width') || ''
          c.dataset.trimmed = '1'
        }
        if (c.getAttribute('width') !== '0' || c.style.width !== '0px') {
          c.setAttribute('width', '0')
          c.style.width = '0px'
          changed = true
        }
      })
    })

    const measure = () => {
      const visible = [...hdr.querySelectorAll('th')].filter(th => getComputedStyle(th).display !== 'none')
      const sum = Math.round(visible.reduce((s, th) => s + th.getBoundingClientRect().width, 0))
      if (sum > 0 && Math.round(hdr.getBoundingClientRect().width) !== sum) {
        hdr.style.width = sum + 'px'
        if (body) body.style.width = sum + 'px'
      }
      const wrap = table.querySelector('.el-table__body-wrapper .el-scrollbar__wrap')
      table.classList.toggle('is-h-scrollable', !!wrap && wrap.scrollWidth > wrap.clientWidth)
    }

    if (changed) requestAnimationFrame(measure)
    else measure()
  }

  function apply() {
    document.querySelectorAll('.el-table').forEach(applyTable)
  }

  function schedule() {
    if (timer) clearTimeout(timer)
    timer = setTimeout(apply, 80)
  }

  // Element 在 resize 后会异步 doLayout 并改写列宽，事件顺序无法保证，
  // 因此尺寸变化后在若干帧内反复纠正，直到稳定。
  function scheduleBurst() {
    cancelAnimationFrame(rafId)
    let n = 0
    const tick = () => {
      apply()
      if (++n < 12) rafId = requestAnimationFrame(tick)
    }
    rafId = requestAnimationFrame(tick)
  }

  onMounted(() => {
    apply()
    window.addEventListener('resize', scheduleBurst)
    observer = new MutationObserver(schedule)
    observer.observe(document.body, { childList: true, subtree: true })
  })

  onBeforeUnmount(() => {
    if (timer) clearTimeout(timer)
    cancelAnimationFrame(rafId)
    window.removeEventListener('resize', scheduleBurst)
    if (observer) observer.disconnect()
  })
}
