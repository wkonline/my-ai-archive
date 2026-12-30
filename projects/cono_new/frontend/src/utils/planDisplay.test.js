import { describe, expect, it } from 'vitest'
import {
  planStatusMeta,
  powerModelConfigItems,
  projectParameterItems,
} from './planDisplay'

describe('planDisplay', () => {
  it('formats project parameters and cable summary', () => {
    const items = projectParameterItems({
      projectParameters: {
        cabinet_color_display: 'RAL7035',
        air_condition_direction_display: '左',
        display_mode_display: '触摸屏',
        cables: [
          {
            cable_type: 'load',
            specification: ' 4mm² ',
            length: 12,
            count: 2,
            remark: '加长',
          },
        ],
        cable_set_count: 3,
      },
    })

    expect(items).toEqual([
      { label: '柜体颜色', value: 'RAL7035' },
      { label: '空调安装方向', value: '左（面向柜体）' },
      { label: '显示方式', value: '触摸屏' },
      { label: '线缆配置', value: '负载线 4mm² 12米×2根（加长）' },
      { label: '总套数', value: '3套' },
    ])
  })

  it('returns empty parameters for missing groups', () => {
    expect(projectParameterItems(null)).toEqual([])
    expect(projectParameterItems({})).toEqual([])
  })

  it('formats power model configuration with fallbacks', () => {
    expect(powerModelConfigItems({})).toEqual([
      { label: '额定功率', value: '无' },
      { label: '拓扑结构', value: '无' },
      { label: '控制方式', value: '无' },
      { label: '最高工作频率/最大电流', value: '无' },
      { label: '调功方式', value: '无' },
      { label: '应用行业', value: '无' },
      { label: '附件编码', value: '无' },
    ])

    const items = powerModelConfigItems({
      power_model_info: {
        rated_power: '120kW',
        industry: '半导体',
        industry_code: 'SEMI',
        attachment_code: 'A01',
        attachment_name: '说明书',
      },
    })
    expect(items[0].value).toBe('120kW')
    expect(items[5].value).toBe('半导体（SEMI）')
    expect(items[6].value).toBe('A01 · 说明书')
  })

  it('maps plan statuses and falls back for unknown values', () => {
    expect(planStatusMeta(1).label).toBe('待排产')
    expect(planStatusMeta('3').label).toBe('已完成')
    expect(planStatusMeta(99).label).toBe('—')
  })
})
