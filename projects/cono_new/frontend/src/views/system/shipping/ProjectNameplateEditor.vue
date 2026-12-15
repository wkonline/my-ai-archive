<template>
  <div class="nameplate-editor">
    <div v-if="!form.hasLabel" class="label-missing">
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        :title="`产品铭牌库中没有「${product.product_name} / ${product.product_model}」的铭牌信息，请到铭牌管理中添加产品铭牌信息。`"
      />
      <el-button type="primary" plain @click="$emit('go-label')">去铭牌管理添加</el-button>
    </div>

    <el-form label-width="120px" class="editor-form">
      <el-row :gutter="16">
        <el-col :span="12">
          <el-form-item label="项目号">
            <span class="readonly-text">{{ project.project_number }}</span>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="订单号">
            <el-input v-model="form.order_number" placeholder="订单号" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="产品名称">
            <span class="readonly-text">{{ product.product_name || '—' }}</span>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="产品型号">
            <span class="readonly-text">{{ product.product_model || '—' }}</span>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="出厂日期">
            <el-date-picker
              v-model="form.factory_date"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="选择出厂日期"
              style="width: 100%"
            />
          </el-form-item>
        </el-col>
        <el-col :span="24">
          <el-form-item label="备注（选填）">
            <el-input
              v-model="form.content"
              type="textarea"
              :autosize="{ minRows: 2, maxRows: 4 }"
              placeholder="选填，可填写特殊说明"
            />
          </el-form-item>
        </el-col>
      </el-row>

      <section class="param-section">
        <div class="param-section-head">
          <span class="param-section-title">其它铭牌参数</span>
          <span class="param-section-hint">来自铭牌管理，不写入项目铭牌</span>
        </div>
        <div v-if="form.hasLabel" class="param-groups">
          <div
            v-for="group in LABEL_GROUPS"
            :key="group.title"
            class="param-group"
          >
            <div class="param-group-title">{{ group.title }}</div>
            <div class="param-grid">
              <div
                v-for="field in group.fields"
                :key="field.key"
                class="param-item"
              >
                <span class="param-label">{{ field.label }}</span>
                <span
                  class="param-value"
                  :class="{ empty: !form.label?.[field.key] }"
                >
                  {{ form.label?.[field.key] || '—' }}
                  <small v-if="form.label?.[field.key] && field.unit">
                    {{ field.unit }}
                  </small>
                </span>
              </div>
            </div>
          </div>
        </div>
        <el-empty
          v-else
          description="暂无铭牌参数"
          :image-size="54"
          class="param-empty"
        />
      </section>

      <div class="editor-actions">
        <el-button @click="$emit('cancel')">取消</el-button>
        <el-button
          v-if="form.id"
          :loading="form.pdfGenerating"
          @click="$emit('regenerate', form)"
        >
          重新生成 PDF
        </el-button>
        <el-button
          type="primary"
          :loading="form.saving"
          :disabled="!form.hasLabel"
          @click="$emit('save', form)"
        >
          保存
        </el-button>
      </div>
    </el-form>
  </div>
</template>

<script setup>
defineProps({
  form: { type: Object, required: true },
  product: { type: Object, required: true },
  project: { type: Object, required: true },
})
defineEmits(['save', 'cancel', 'go-label', 'regenerate'])

const LABEL_GROUPS = [
  {
    title: '电源输出',
    fields: [
      { key: 'power', label: '电源功率', unit: 'kW' },
      { key: 'frequency', label: '电源频率', unit: 'kHz' },
    ],
  },
  {
    title: '供电条件',
    fields: [
      { key: 'sup_capacity', label: '供电容量', unit: 'kVA' },
      { key: 'sup_voltage', label: '供电电压', unit: 'V' },
      { key: 'sup_frequency', label: '供电频率', unit: 'Hz' },
      { key: 'sup_current', label: '供电电流', unit: 'A' },
    ],
  },
  {
    title: '冷却水',
    fields: [
      { key: 'max_in_temp', label: '最高进水温度', unit: '°C' },
      { key: 'max_pressure', label: '最大压力', unit: 'MPa' },
      { key: 'min_flow', label: '最小流量', unit: 'L/min' },
      { key: 'min_pressure', label: '最小压力', unit: 'MPa' },
    ],
  },
]
</script>

<style scoped>
.nameplate-editor { padding: 4px 0 0; }
.label-missing {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 18px;
}
.label-missing :deep(.el-alert) { flex: 1; }
.readonly-text { color: #303133; }
.editor-form { margin-top: 4px; }
.param-section {
  margin-top: 4px;
  padding: 16px;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: linear-gradient(180deg, #fafcff 0%, #fff 100%);
}
.param-section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.param-section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.param-section-title::before {
  content: '';
  display: inline-block;
  width: 3px;
  height: 14px;
  margin-right: 8px;
  vertical-align: -2px;
  border-radius: 2px;
  background: var(--el-color-primary);
}
.param-section-hint { font-size: 12px; color: #909399; }
.param-groups {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
.param-group {
  overflow: hidden;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
}
.param-group-title {
  padding: 8px 12px;
  border-bottom: 1px solid #ebeef5;
  background: #f5f7fa;
  color: #606266;
  font-size: 12px;
  font-weight: 600;
}
.param-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  background: #f2f3f5;
}
.param-item { padding: 10px 12px; background: #fff; }
.param-label {
  display: block;
  margin-bottom: 4px;
  color: #909399;
  font-size: 12px;
}
.param-value {
  color: #303133;
  font-size: 15px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.param-value small {
  margin-left: 4px;
  color: #909399;
  font-size: 11px;
  font-weight: 400;
}
.param-value.empty { color: #c0c4cc; font-weight: 400; }
.param-empty { padding: 4px 0; }
@media (max-width: 1100px) {
  .param-groups { grid-template-columns: 1fr; }
}
.editor-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
}
</style>
