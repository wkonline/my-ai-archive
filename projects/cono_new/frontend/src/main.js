import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'element-plus/dist/index.css'
// Element Plus 组件与图标都按需注册，避免整包 app.use(ElementPlus) 把全部组件
// 打进入口包（入口曾达到 918 kB）。新增 <el-xxx> 时把对应 ElXxx 补进下面两个
// 列表；新增 <Xxx /> 图标时把 Xxx 补进图标导入与 icons 映射。
import {
  ElAlert, ElAside, ElAvatar, ElBadge, ElBreadcrumb, ElBreadcrumbItem,
  ElButton, ElButtonGroup, ElCard, ElCheckbox, ElCol,
  ElCollapseTransition, ElConfigProvider, ElContainer, ElDatePicker,
  ElDescriptions, ElDescriptionsItem, ElDialog, ElDivider, ElDrawer, ElDropdown,
  ElDropdownItem, ElDropdownMenu, ElEmpty, ElForm, ElFormItem, ElHeader,
  ElIcon, ElImage, ElInput, ElInputNumber, ElLink, ElLoading, ElMain, ElMenu,
  ElMenuItem, ElOption, ElPageHeader, ElPagination, ElProgress, ElRadio,
  ElRadioButton, ElRadioGroup, ElRow, ElSelect, ElSubMenu, ElSwitch,
  ElTabPane, ElTable, ElTableColumn, ElTabs, ElTag, ElTooltip, ElTree,
  ElUpload,
} from 'element-plus'
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Back, Bell, Box, Briefcase,
  Calendar, CircleCheck, CircleClose, Clock, Close, CopyDocument, CreditCard,
  Delete, Document, DocumentAdd, Download, Edit, Files, Folder, FolderOpened, Goods, Grid,
  Histogram, HomeFilled, Headset, InfoFilled, Key, Link, List, Loading, Location, Lock,
  MagicStick,
  Menu, Money, Monitor, MoreFilled, OfficeBuilding, Paperclip, PhoneFilled, Picture,
  PieChart, Plus, Postcard, PriceTag, Promotion, Reading, Refresh, RefreshLeft, Search,
  Setting, Sort, Switch, Ticket, Tickets, Tools, TrendCharts, Upload,
  UploadFilled, User, UserFilled, Van, VideoCamera, View, Warning,
} from '@element-plus/icons-vue'
import './styles/tech-style.css'
import App from './App.vue'
import router from './router'

const components = [
  ElAlert, ElAside, ElAvatar, ElBadge, ElBreadcrumb, ElBreadcrumbItem,
  ElButton, ElButtonGroup, ElCard, ElCheckbox, ElCol,
  ElCollapseTransition, ElConfigProvider, ElContainer, ElDatePicker,
  ElDescriptions, ElDescriptionsItem, ElDialog, ElDivider, ElDrawer, ElDropdown,
  ElDropdownItem, ElDropdownMenu, ElEmpty, ElForm, ElFormItem, ElHeader,
  ElIcon, ElImage, ElInput, ElInputNumber, ElLink, ElMain, ElMenu, ElMenuItem,
  ElOption, ElPageHeader, ElPagination, ElProgress, ElRadio, ElRadioButton,
  ElRadioGroup, ElRow, ElSelect, ElSubMenu, ElSwitch, ElTabPane, ElTable,
  ElTableColumn, ElTabs, ElTag, ElTooltip, ElTree, ElUpload,
]

const icons = {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Back, Bell, Box, Briefcase,
  Calendar, CircleCheck, CircleClose, Clock, Close, CopyDocument, CreditCard,
  Delete, Document, DocumentAdd, Download, Edit, Files, Folder, FolderOpened, Goods, Grid,
  Histogram, HomeFilled, Headset, InfoFilled, Key, Link, List, Loading, Location, Lock,
  MagicStick,
  Menu, Money, Monitor, MoreFilled, OfficeBuilding, Paperclip, PhoneFilled, Picture,
  PieChart, Plus, Postcard, PriceTag, Promotion, Reading, Refresh, RefreshLeft, Search,
  Setting, Sort, Switch, Ticket, Tickets, Tools, TrendCharts, Upload,
  UploadFilled, User, UserFilled, Van, VideoCamera, View, Warning,
}

const app = createApp(App)
for (const component of components) app.use(component)
for (const [key, component] of Object.entries(icons)) app.component(key, component)
app.use(ElLoading)
app.use(createPinia())
app.use(router)
app.mount('#app')
