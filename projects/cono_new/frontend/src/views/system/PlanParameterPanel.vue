<template>
  <div class="plan-params">
    <div class="param-section">
      <div class="param-section-title">柜体与安装</div>
      <el-row :gutter="16">
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="柜体颜色">
            <el-radio-group v-model="params.cabinet_color">
              <el-radio-button value="RAL7035(偏白)">RAL7035(偏白)</el-radio-button>
              <el-radio-button value="RAL7045-灰">RAL7045-灰</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="空调安装方向">
            <el-radio-group v-model="params.air_condition_direction">
              <el-radio-button value="left">左</el-radio-button>
              <el-radio-button value="right">右</el-radio-button>
            </el-radio-group>
            <span class="field-hint">面向柜体</span>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="进出水口方向">
            <el-radio-group v-model="params.water_port_direction">
              <el-radio-button value="left">左</el-radio-button>
              <el-radio-button value="right">右</el-radio-button>
            </el-radio-group>
            <span class="field-hint">面向柜体</span>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="显示方式">
            <el-radio-group v-model="params.display_mode">
              <el-radio-button value="open">柜门开孔</el-radio-button>
              <el-radio-button value="closed">柜门不开孔</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="显示设备">
            <el-radio-group v-model="params.display_device">
              <el-radio-button value="10inch">10寸触摸屏</el-radio-button>
              <el-radio-button value="12inch">12寸工控机</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
      </el-row>
    </div>

    <div class="param-section">
      <div class="param-section-head">
        <div class="param-section-title">线缆配置</div>
        <div class="cable-set-actions">
          <span class="cable-set-label">总套数</span>
          <el-input-number v-model="params.cable_set_count" :min="1" :max="999" controls-position="right" />
          <span class="wire-unit">套</span>
          <el-button size="small" @click="addCable">
            <el-icon><Plus /></el-icon>&nbsp;添加线缆
          </el-button>
        </div>
      </div>
      <el-table v-if="cables.length" :data="cables" border size="small" class="cable-table">
        <el-table-column label="类型" width="120">
          <template #default="{ row }">
            <el-select v-model="row.cable_type" style="width:100%" @change="onCableTypeChange(row)">
              <el-option value="load" label="负载线" />
              <el-option value="communication" label="通讯线" />
              <el-option value="feedback" label="反馈线" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="规格" min-width="170">
          <template #default="{ row }">
            <el-select
              v-model="row.specification"
              filterable
              clearable
              default-first-option
              :disabled="!specificationOptions(row).length"
              :placeholder="specificationOptions(row).length ? '请选择规格（可选）' : '暂无规格选项'"
              style="width:100%"
            >
              <el-option v-for="spec in specificationOptions(row)" :key="spec" :value="spec" :label="spec" />
            </el-select>
          </template>
        </el-table-column>
        <el-table-column label="单根长度" width="190">
          <template #default="{ row }">
            <div class="cable-number">
              <el-input-number v-model="row.length" :min="0.1" :precision="1" :step="1" controls-position="right" />
              <span class="wire-unit">米</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="根数" width="150">
          <template #default="{ row }">
            <div class="cable-number">
              <el-input-number v-model="row.count" :min="1" :max="99" controls-position="right" />
              <span class="wire-unit">根</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="备注" min-width="150">
          <template #default="{ row }">
            <el-input v-model="row.remark" placeholder="可选" />
          </template>
        </el-table-column>
        <el-table-column label="操作" width="70" align="center">
          <template #default="{ $index }">
            <el-button class="cable-delete" size="small" text type="danger" @click="removeCable($index)">
              <el-icon><Delete /></el-icon>
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div v-else class="cable-empty">
        暂无线缆，点击“添加线缆”配置多种规格、长度和根数。
      </div>
    </div>
  </div>
</template>

<script setup>
import { Plus, Delete } from '@element-plus/icons-vue'

const props = defineProps({
  params: { type: Object, required: true },
  cables: { type: Array, default: () => [] },
})

const SPECIFICATION_OPTIONS = {
  load: ['RYJVS-33*2*1.5'],
  feedback: ['RVVS-2*1.5'],
  communication: [],
}

const specificationOptions = (row) => SPECIFICATION_OPTIONS[row.cable_type] || []

const onCableTypeChange = (row) => {
  if (!specificationOptions(row).includes(row.specification)) row.specification = ''
}

const addCable = () => {
  props.cables.push({
    cable_type: 'load',
    specification: '',
    length: null,
    count: 1,
    remark: '',
  })
}

const removeCable = (index) => { props.cables.splice(index, 1) }
</script>

<style scoped>
.plan-params { padding: 2px 2px 0; }
.param-section {
  margin-bottom: 12px;
  padding: 12px 14px;
  border: 1px solid #e3eef9;
  border-radius: 8px;
  background: #fbfdff;
}
.param-section:last-child { margin-bottom: 0; }
.param-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.param-section-title {
  margin-bottom: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #1a2533;
}
.param-section-head .param-section-title { margin-bottom: 0; }
.cable-set-actions { display: flex; align-items: center; gap: 8px; }
.cable-set-label { color: #606266; font-size: 13px; }
.cable-set-actions :deep(.el-input-number) { width: 112px; }
.cable-table { width: 100%; }
.cable-number { display: flex; align-items: center; gap: 6px; }
.cable-number :deep(.el-input-number) { width: 112px; }
.wire-unit { color: #606266; font-size: 13px; }
.cable-empty {
  padding: 14px;
  border: 1px dashed #d6e4f0;
  border-radius: 6px;
  color: #909399;
  font-size: 12px;
  text-align: center;
  background: #fff;
}
.cable-delete { padding: 4px; }
.field-hint { margin-left: 8px; color: #909399; font-size: 12px; }
</style>
