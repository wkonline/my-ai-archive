export const CABLE_TYPE_LABELS = { load: '负载线', communication: '通讯线', feedback: '反馈线' }

const formatNum = (value) => (
  value === null || value === undefined || value === '' ? '-' : Number(value)
)

export const projectParameterItems = (group) => {
  const parameter = group?.projectParameters
  if (!parameter) return []
  const items = []
  const add = (label, value) => { if (value) items.push({ label, value }) }
  add('柜体颜色', parameter.cabinet_color_display)
  add('空调安装方向', parameter.air_condition_direction_display
    ? `${parameter.air_condition_direction_display}（面向柜体）` : '')
  add('进出水口方向', parameter.water_port_direction_display
    ? `${parameter.water_port_direction_display}（面向柜体）` : '')
  add('显示方式', parameter.display_mode_display)
  add('显示设备', parameter.display_device_display)
  const cableTags = (parameter.cables || []).map(cable => {
    const type = cable.cable_type_display || CABLE_TYPE_LABELS[cable.cable_type] || '线缆'
    const remark = cable.remark ? `（${cable.remark}）` : ''
    const specification = (cable.specification || '').trim()
    return `${type}${specification ? ` ${specification}` : ''} ${formatNum(cable.length)}米×${formatNum(cable.count)}根${remark}`
  })
  if (cableTags.length) {
    add('线缆配置', cableTags.join('；'))
    add('总套数', `${formatNum(parameter.cable_set_count ?? 1)}套`)
  }
  return items
}

const powerModelInfo = (row) => row?.power_model_info || {}

const powerModelIndustry = (row) => {
  const info = powerModelInfo(row)
  if (!info.industry && !info.industry_code) return '无'
  if (info.industry && info.industry_code) return `${info.industry}（${info.industry_code}）`
  return info.industry || info.industry_code
}

const powerModelAttachment = (row) => {
  const info = powerModelInfo(row)
  if (info.attachment_code || info.attachment_name) {
    return [info.attachment_code, info.attachment_name].filter(Boolean).join(' · ')
  }
  return row?.industry_attachment_display || '无'
}

export const powerModelConfigItems = (row) => {
  const info = powerModelInfo(row)
  return [
    { label: '额定功率', value: info.rated_power || '无' },
    { label: '拓扑结构', value: info.topology || '无' },
    { label: '控制方式', value: info.control_mode || '无' },
    { label: '最高工作频率/最大电流', value: info.output_value || '无' },
    { label: '调功方式', value: info.regulation_mode || '无' },
    { label: '应用行业', value: powerModelIndustry(row) },
    { label: '附件编码', value: powerModelAttachment(row) },
  ]
}

export const planStatusMeta = (status) => {
  const map = {
    1: { label: '待排产', type: 'danger', color: '#f56c6c' },
    2: { label: '生产中', type: 'warning', color: '#e6a23c' },
    4: { label: '部分完成', type: 'warning', color: '#ff7d00' },
    3: { label: '已完成', type: 'success', color: '#67c23a' },
  }
  return map[Number(status)] || { label: '—', type: 'info', color: '#909399' }
}
