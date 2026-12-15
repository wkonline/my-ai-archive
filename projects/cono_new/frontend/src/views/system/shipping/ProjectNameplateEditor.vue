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
          <el-form-item label="铭牌内容">
            <el-input
              v-model="form.content"
              type="textarea"
              :rows="3"
              placeholder="填写铭牌内容"
            />
          </el-form-item>
        </el-col>
      </el-row>

      <el-divider content-position="left">其它铭牌参数（来自铭牌管理，不写入项目铭牌）</el-divider>
      <el-descriptions v-if="form.hasLabel" :column="2" border size="small">
        <el-descriptions-item
          v-for="field in LABEL_FIELDS"
          :key="field.key"
          :label="field.label"
        >
          {{ form.label?.[field.key] || '—' }}
        </el-descriptions-item>
      </el-descriptions>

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

const LABEL_FIELDS = [
  { key: 'power', label: '电源功率(kW)' },
  { key: 'frequency', label: '电源频率(kHz)' },
  { key: 'sup_capacity', label: '供电容量(kVA)' },
  { key: 'sup_voltage', label: '供电电压(V)' },
  { key: 'sup_frequency', label: '供电频率(Hz)' },
  { key: 'sup_current', label: '供电电流(A)' },
  { key: 'max_in_temp', label: '最高进水温度(°C)' },
  { key: 'max_pressure', label: '最大压力(MPa)' },
  { key: 'min_flow', label: '最小流量(L/min)' },
  { key: 'min_pressure', label: '最小压力(MPa)' },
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
.editor-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
}
</style>
