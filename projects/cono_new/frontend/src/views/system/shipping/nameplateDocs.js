import { ElMessage } from 'element-plus'
import request from '../../../api/request'

export const NAMEPLATE_DOC_ACTIONS = [
  {
    kind: 'accessory',
    title: '附件装箱清单',
    description: '按项目生成附件装箱清单 PDF',
  },
  {
    kind: 'task',
    title: '附件生产任务单',
    description: '生成附件生产任务单 PDF',
  },
  {
    kind: 'power',
    title: '电源装箱清单',
    description: '生成电源装箱清单 PDF',
  },
]

const ENDPOINTS = {
  accessory: 'generate-accessory-packing',
  task: 'generate-accessory-task',
  power: 'generate-power-packing',
}

const RESULT_KEYS = {
  accessory: 'packing',
  task: 'task',
  power: 'packing',
}

export async function generateNameplateDoc(id, kind) {
  const action = NAMEPLATE_DOC_ACTIONS.find(item => item.kind === kind)
  const endpoint = ENDPOINTS[kind]
  if (!action || !endpoint) throw new Error(`未知单据类型：${kind}`)

  const data = await request.post(`/project-nameplate/${id}/${endpoint}/`)
  const result = data[RESULT_KEYS[kind]]
  if (result?.generated) {
    ElMessage.success(`${action.title}已生成`)
    return true
  }
  ElMessage.warning(result?.error || `${action.title}生成失败：未知错误`)
  return false
}
