<template>
  <!-- 全局表格配置：所有列默认不换行、超长省略并悬浮显示完整内容 -->
  <el-config-provider :locale="zhCn" :table="{ showOverflowTooltip: true }">
    <router-view />
  </el-config-provider>
</template>

<script setup>
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { useMobileTableTrim } from './composables/useMobileTableTrim'

useMobileTableTrim()
</script>

<style>
/* ── Element Plus 全局视觉覆盖 ──
   本样式块为全局（无 scoped），因此不能使用 :deep()。
   直接书写 .el-* 选择器即可覆盖组件内部样式。 */

/* ── 卡片 ── */
.el-card {
  background: var(--bg-card) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-lg) !important;
  color: var(--text-main) !important;
  box-shadow: var(--shadow-sm) !important;
  transition: border-color var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}
.el-card__header {
  padding: 13px 18px !important;
  border-bottom: 1px solid var(--border-soft) !important;
  font-size: 14px !important;
  font-weight: 620;
  color: var(--text-main) !important;
  background: transparent !important;
}
.el-card__body { padding: 16px 18px; }

/* ── 表格：浅蓝表头、细分隔线、悬浮高亮 ── */
.el-table {
  background: transparent !important;
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: var(--bg-subtle);
  --el-table-text-color: var(--text-sub);
  --el-table-header-text-color: var(--text-main);
  --el-table-border-color: var(--border-soft);
  --el-table-row-hover-bg-color: var(--navy-50);
  font-size: 13px !important;
}
.el-table th.el-table__cell {
  background: var(--bg-subtle) !important;
  font-weight: 620 !important;
  font-size: 12.5px !important;
  color: var(--text-sub) !important;
  letter-spacing: .2px;
}
.el-table td.el-table__cell {
  border-bottom: 1px solid var(--border-soft) !important;
  color: var(--text-main) !important;
}
.el-table .cell { font-size: 13px !important; line-height: 1.5; }
.el-table--border .el-table__cell { border-right: 1px solid var(--border-soft) !important; }
.el-table__inner-wrapper::before { background-color: transparent !important; }

/* 固定列是 sticky 浮层，横向滚动时压在滚动内容之上，必须有不透明背景，
   否则下层文字会透出来（表现为「隔行透明」：普通行透明、条纹行有底色）。
   底色沿用卡片白，条纹行保持 #fafafa，hover 用浅蓝，与滚动区视觉一致。 */
.el-table td.el-table-fixed-column--left,
.el-table td.el-table-fixed-column--right {
  background-color: var(--bg-card) !important;
}
.el-table .el-table__row--striped > td.el-table-fixed-column--left,
.el-table .el-table__row--striped > td.el-table-fixed-column--right {
  background-color: #fafafa !important;
}
.el-table .el-table__row:hover > td.el-table-fixed-column--left,
.el-table .el-table__row:hover > td.el-table-fixed-column--right {
  background-color: var(--navy-50) !important;
}

/* 失效行（已停用/已换板）整行置灰。必须写在全局并带 !important：
   上面的 .el-table td.el-table__cell 也会给单元格上色，且特异性更高。
   序列号链接仍要能点开历史，所以只降饱和度，悬停时恢复主色。 */
.el-table .row-muted > td.el-table__cell { color: var(--text-dim) !important; }
.el-table .row-muted > td.el-table__cell .el-link { color: var(--text-dim) !important; }
.el-table .row-muted > td.el-table__cell .el-link:hover { color: var(--navy-500) !important; }
/* 停用/换板行的标签也跟着褪色，否则整行发灰只有一个亮蓝标签跳出来 */
.el-table .row-muted > td.el-table__cell .el-tag {
  color: var(--text-dim) !important;
  background-color: var(--bg-subtle) !important;
  border-color: var(--border) !important;
}

/* ── 输入框 / 选择器：柔和对焦光环 ── */
.el-input__wrapper,
.el-textarea__inner {
  background: var(--bg-surface) !important;
  border-radius: var(--radius-md) !important;
  box-shadow: 0 0 0 1px var(--border) inset !important;
  transition: box-shadow var(--dur) var(--ease);
}
.el-input__wrapper:hover,
.el-textarea__inner:hover { box-shadow: 0 0 0 1px var(--border-bright) inset !important; }
.el-input__wrapper.is-focus,
.el-textarea__inner:focus {
  box-shadow: 0 0 0 1px var(--navy-400) inset, 0 0 0 3px rgba(0,120,224,0.12) !important;
}
.el-input__inner { color: var(--text-main) !important; font-size: 13px !important; }

/* 输入框右侧的搜索按钮。
   Element 把 append 容器设成浅灰底 + 0 20px 内边距，按钮再靠 -20px 负边距浮上去，
   于是浅灰条的四个圆角会从按钮边缘露出来。这里把容器内边距归零，让按钮自己铺满整块；
   同时必须显式给文字颜色——容器是 color:inherit，
   深蓝渐变底上继承到的灰字（#909399）对比度只有 1.95:1，几乎看不见。 */
.el-input-group__append,
.el-input-group__prepend {
  padding: 0 !important;
  background: var(--bg-subtle) !important;
  border: none !important;
  box-shadow: none !important;
}
.el-input-group__append { border-radius: 0 var(--radius-md) var(--radius-md) 0 !important; }
.el-input-group__prepend { border-radius: var(--radius-md) 0 0 var(--radius-md) !important; }
.el-input-group__append .el-button,
.el-input-group__prepend .el-button {
  margin: 0 !important;
  height: 100% !important;
  border-radius: 0 var(--radius-md) var(--radius-md) 0 !important;
  padding: 0 14px !important;
  /* 次要操作（无 type 的按钮）默认灰字透明底；主色按钮的规则在后面覆盖 */
  background: transparent !important;
  border: none !important;
  color: var(--text-sub) !important;
  box-shadow: none !important;
}
.el-input-group__append .el-button:hover,
.el-input-group__prepend .el-button:hover {
  background: var(--navy-50) !important;
  color: var(--navy-600) !important;
  transform: none !important;
}
/* 主色按钮：必须显式写回渐变和白色文字。
   上面那条 .el-input-group__append .el-button 同时带 !important 且选择器更具体，
   会把 transparent 背景盖到主色按钮上，不补回来按钮就成了白字透明底。 */
.el-input-group__append .el-button--primary,
.el-input-group__prepend .el-button--primary {
  background: linear-gradient(135deg, var(--navy-500), var(--navy-700)) !important;
  color: var(--text-bright) !important;
  box-shadow: var(--shadow-brand) !important;
}
.el-input-group__append .el-button--primary:hover,
.el-input-group__prepend .el-button--primary:hover {
  background: linear-gradient(135deg, var(--navy-400), var(--navy-600)) !important;
  color: var(--text-bright) !important;
  transform: none !important;
}
.el-input-group__append .el-button--primary .el-icon,
.el-input-group__prepend .el-button--primary .el-icon {
  color: inherit !important;
}
/* 分组框左右圆角：输入框与按钮拼成一条整体，中间不出现断口 */
.el-input-group .el-input__wrapper {
  border-radius: var(--radius-md) 0 0 var(--radius-md) !important;
}
.el-select__wrapper {
  border-radius: var(--radius-md) !important;
  box-shadow: 0 0 0 1px var(--border) inset !important;
  transition: box-shadow var(--dur) var(--ease);
}
.el-select__wrapper.is-focused {
  box-shadow: 0 0 0 1px var(--navy-400) inset, 0 0 0 3px rgba(0,120,224,0.12) !important;
}
.el-form-item__label { font-size: 13px !important; color: var(--text-sub) !important; }

/* ── 按钮 ── */
.el-button {
  border-radius: var(--radius-md) !important;
  font-size: 13px !important;
  font-weight: 520 !important;
  transition: all var(--dur) var(--ease);
}
.el-button--primary {
  background: linear-gradient(135deg, var(--navy-500), var(--navy-700)) !important;
  border-color: transparent !important;
  box-shadow: var(--shadow-brand) !important;
}
.el-button--primary:hover {
  background: linear-gradient(135deg, var(--navy-400), var(--navy-600)) !important;
  transform: translateY(-1px);
  box-shadow: 0 6px 22px rgba(0,120,224,0.30) !important;
}
/* plain 变体必须显式给浅底深字：上面的实心渐变规则会盖住 Element 自带的
   浅蓝底，剩下的蓝色文字落在深蓝底上就成了看不见的蓝底蓝字 */
.el-button--primary.is-plain {
  background: var(--navy-50) !important;
  border-color: var(--navy-200) !important;
  color: var(--navy-700) !important;
  box-shadow: none !important;
}
.el-button--primary.is-plain:hover {
  background: var(--navy-100) !important;
  border-color: var(--navy-400) !important;
  color: var(--navy-700) !important;
}
/* 上面的 !important 会盖掉 Element 的禁用配色，不补这条会让禁用按钮和可用按钮长得一样 */
.el-button.is-disabled,
.el-button.is-disabled:hover {
  background: var(--bg-subtle) !important;
  border-color: var(--border) !important;
  color: var(--text-dim) !important;
  box-shadow: none !important;
  transform: none !important;
  opacity: 0.7;
}
/* link / text 按钮不带实心背景，避免被上面的 primary 样式套成实心按钮 */
.el-button.is-link,
.el-button.is-text {
  background: transparent !important;
  box-shadow: none !important;
  border-color: transparent !important;
  padding: 0 !important;
  height: auto !important;
  font-weight: 500 !important;
}
.el-button.is-link:hover,
.el-button.is-text:hover {
  background: transparent !important;
  transform: none !important;
  box-shadow: none !important;
  text-decoration: underline;
}
.el-button--default {
  background: var(--bg-surface) !important;
  border-color: var(--border) !important;
  color: var(--text-sub) !important;
}
.el-button--default:hover {
  background: var(--navy-50) !important;
  border-color: var(--border-bright) !important;
  color: var(--navy-600) !important;
}

/* ── 标签：浅底圆角，弱化边框 ── */
.el-tag {
  border-radius: var(--radius-sm) !important;
  font-size: 12px !important;
  font-weight: 520;
  border-color: var(--border) !important;
  background: var(--bg-subtle) !important;
  color: var(--text-sub) !important;
}
.el-tag--primary, .el-tag--info {
  background: var(--navy-50) !important;
  border-color: var(--border-bright) !important;
  color: var(--navy-600) !important;
}

/* ── 分页 ── */
.el-pagination {
  font-size: 13px !important;
  color: var(--text-main) !important;
  --el-pagination-button-bg-color: transparent;
}
.el-pagination__total { font-size: 12.5px !important; color: var(--text-dim) !important; }
.el-pager li { border-radius: var(--radius-sm) !important; transition: all var(--dur) var(--ease); }
.el-pager li.is-active {
  background: linear-gradient(135deg, var(--navy-500), var(--navy-700)) !important;
  color: #fff !important;
}

/* ── 弹窗 / 抽屉：更柔和的投影 ── */
.el-dialog {
  background: var(--bg-card) !important;
  border-radius: var(--radius-xl) !important;
  box-shadow: var(--shadow-lg) !important;
  padding: 0 !important;
  overflow: hidden;
}
.el-dialog__header {
  padding: 18px 22px !important;
  margin: 0 !important;
  border-bottom: 1px solid var(--border-soft);
}
.el-dialog__title { font-size: 16px !important; font-weight: 640; color: var(--text-main) !important; }
.el-dialog__body { padding: 20px 22px !important; color: var(--text-main) !important; }
.el-dialog__footer { padding: 14px 22px 18px !important; border-top: 1px solid var(--border-soft); }
.el-overlay { backdrop-filter: blur(2px); background-color: rgba(15,30,50,0.42) !important; }

/* ── 下拉与浮层 ── */
.el-select-dropdown,
.el-dropdown-menu,
.el-popper:not(.is-dark) {
  border-radius: var(--radius-md) !important;
  border: 1px solid var(--border) !important;
  box-shadow: var(--shadow-md) !important;
  background: var(--bg-card) !important;
}
/* 深色浮层（表格单元格溢出提示等）保留反色，避免白底白字变成空白块 */
.el-popper.is-dark {
  border-radius: var(--radius-sm) !important;
  border: 1px solid var(--navy-800, #1f2d3d) !important;
  box-shadow: var(--shadow-md) !important;
  background: var(--navy-800, #1f2d3d) !important;
  color: #fff !important;
  box-sizing: border-box;
  max-width: 420px;
  overflow-wrap: break-word;
  word-break: break-word;
  line-height: 1.5;
}
.el-popper.is-dark > .el-popper__arrow::before {
  background: var(--navy-800, #1f2d3d) !important;
  border-color: var(--navy-800, #1f2d3d) !important;
}
.el-dropdown-menu__item {
  font-size: 13px !important;
  color: var(--text-main) !important;
  border-radius: var(--radius-sm);
  margin: 2px 6px;
  transition: all var(--dur) var(--ease);
}
.el-dropdown-menu__item:hover { background: var(--navy-50) !important; color: var(--navy-600) !important; }
.el-select-dropdown__item { font-size: 13px !important; color: var(--text-main) !important; }
.el-select-dropdown__item.is-hovering { background: var(--navy-50) !important; }
.el-select-dropdown__item.is-selected { color: var(--navy-600) !important; font-weight: 600; }

/* ── 标签页 ── */
.el-tabs__item { font-size: 14px !important; color: var(--text-sub) !important; }
.el-tabs__item.is-active { color: var(--navy-500) !important; font-weight: 620; }
.el-tabs__active-bar { background: var(--navy-500) !important; height: 3px !important; border-radius: 2px; }

/* ── 其它细节 ── */
.el-message { border-radius: var(--radius-md) !important; box-shadow: var(--shadow-md) !important; font-size: 13px !important; }
.el-loading-mask { background: rgba(242,245,249,0.78) !important; backdrop-filter: blur(1px); }
.el-divider { border-color: var(--border-soft) !important; }
.el-descriptions { font-size: 13px !important; }
.el-descriptions__label { color: var(--text-sub) !important; font-weight: 520 !important; }
.el-descriptions__content { color: var(--text-main) !important; }
.el-empty__description p { color: var(--text-dim) !important; font-size: 13px; }
.el-statistic__content { font-size: 20px !important; color: var(--text-main) !important; }
.el-radio__label, .el-checkbox__label { font-size: 13px !important; color: var(--text-main) !important; }
.el-menu { background: transparent !important; border-right: none !important; }
</style>
