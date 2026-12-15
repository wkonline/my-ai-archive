<template>
  <div class="plan-params">
    <div class="param-section">
      <div class="param-section-title">柜体与安装</div>
      <el-row :gutter="16">
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="柜体颜色">
            <el-radio-group v-model="params.cabinet_color">
              <el-radio-button value="RAL703白">RAL703白</el-radio-button>
              <el-radio-button value="RAL7045-灰">RAL7045-灰</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="行业附件">
            <div class="attachment-readonly">
              <el-tag v-if="params.industry_attachment_name" type="success" effect="plain">
                {{ params.industry_attachment_code ? `${params.industry_attachment_code} · ` : '' }}{{ params.industry_attachment_name }}
              </el-tag>
              <span v-else class="muted">{{ modelCode ? '未匹配到电源选型记录' : '选择产品型号后自动带出' }}</span>
              <span v-if="modelCode" class="muted model-code">{{ modelCode }}</span>
            </div>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12" :lg="8">
          <el-form-item label="空调方向">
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
      </el-row>
    </div>

    <div class="param-section">
      <div class="param-section-title">线缆配置</div>
      <el-row :gutter="16">
        <el-col :xs="24" :sm="12">
          <el-form-item label="负载线">
            <div class="wire-input">
              <el-input-number v-model="params.load_wire_count" :min="0" :max="99" controls-position="right" />
              <span class="wire-unit">根</span>
              <span class="wire-times">×</span>
              <el-input-number v-model="params.load_wire_length" :min="0" :precision="1" :step="1" controls-position="right" />
              <span class="wire-unit">米/根</span>
            </div>
          </el-form-item>
        </el-col>
        <el-col :xs="24" :sm="12">
          <el-form-item label="通讯线">
            <div class="wire-input">
              <el-input-number v-model="params.communication_wire_length" :min="0" :precision="1" :step="1" controls-position="right" />
              <span class="wire-unit">米/根</span>
              <span class="wire-times">×</span>
              <el-input-number v-model="params.communication_wire_count" :min="0" :max="99" controls-position="right" />
              <span class="wire-unit">根</span>
            </div>
          </el-form-item>
        </el-col>
      </el-row>
    </div>
  </div>
</template>

<script setup>
defineProps({
  params: { type: Object, required: true },
  modelCode: { type: String, default: '' },
})
</script>

<style scoped>
.plan-params { padding: 2px 2px 0; }
.param-section {
  margin-bottom: 12px;
  padding: 12px 14px 0;
  border: 1px solid #e3eef9;
  border-radius: 8px;
  background: #fbfdff;
}
.param-section:last-child { margin-bottom: 0; }
.param-section-title {
  margin-bottom: 12px;
  font-size: 13px;
  font-weight: 600;
  color: #1a2533;
}
.attachment-readonly {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  min-height: 32px;
}
.muted { color: #909399; font-size: 12px; }
.model-code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.field-hint { margin-left: 8px; color: #909399; font-size: 12px; }
.wire-input { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.wire-input :deep(.el-input-number) { width: 112px; }
.wire-unit { color: #606266; font-size: 13px; }
.wire-times { color: #c0c4cc; }
</style>
