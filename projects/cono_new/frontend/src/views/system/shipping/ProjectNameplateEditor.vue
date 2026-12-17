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

    <el-row :gutter="18">
      <el-col :xs="24" :lg="16">
        <section class="panel">
          <div class="panel-head">
            <span class="panel-title">铭牌信息</span>
            <el-tag v-if="form.id" size="small" type="success" effect="plain">已保存</el-tag>
            <span v-else class="panel-hint">保存后自动生成铭牌 PDF</span>
          </div>

          <el-form label-width="96px" class="editor-form">
            <el-row :gutter="16">
              <el-col :xs="24" :sm="12">
                <el-form-item label="项目号">
                  <span class="readonly-text">{{ project.project_number }}</span>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12">
                <el-form-item label="订单号">
                  <el-input v-model="form.order_number" placeholder="订单号" />
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12">
                <el-form-item label="产品名称">
                  <span class="readonly-text">{{ product.product_name || '—' }}</span>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12">
                <el-form-item label="产品型号">
                  <span class="readonly-text">{{ product.product_model || '—' }}</span>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12">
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
            </el-row>

            <div class="subhead">
              <span>电源输出</span>
              <small>默认取铭牌库，可按项目修改</small>
            </div>
            <el-row :gutter="16">
              <el-col :xs="24" :sm="12">
                <el-form-item label="电源功率">
                  <el-input v-model="form.power" placeholder="如 500">
                    <template #append>kW</template>
                  </el-input>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12">
                <el-form-item label="电源频率">
                  <el-input v-model="form.frequency" placeholder="如 20">
                    <template #append>kHz</template>
                  </el-input>
                </el-form-item>
              </el-col>
            </el-row>

            <el-form-item label="备注（选填）">
              <el-input
                v-model="form.content"
                type="textarea"
                :autosize="{ minRows: 2, maxRows: 4 }"
                placeholder="选填，可填写特殊说明"
              />
            </el-form-item>
          </el-form>
        </section>

        <section class="param-section">
          <div class="param-section-head">
            <span class="param-section-title">其它铭牌参数</span>
            <span class="param-section-hint">来自铭牌管理，只读</span>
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
      </el-col>

      <el-col :xs="24" :lg="8">
        <aside class="side-panel">
          <div class="side-panel-head">
            <span class="side-panel-title">单据生成</span>
            <el-tag v-if="!form.id" size="small" type="info" effect="plain">先保存</el-tag>
          </div>
          <p class="side-panel-sub">保存铭牌后，可在这里直接生成发货单据。</p>

          <div class="doc-list">
            <div
              v-for="action in NAMEPLATE_DOC_ACTIONS"
              :key="action.kind"
              class="doc-item"
            >
              <div class="doc-icon">
                <el-icon><component :is="DOC_ICONS[action.kind]" /></el-icon>
              </div>
              <div class="doc-body">
                <div class="doc-title">{{ action.title }}</div>
                <div class="doc-desc">{{ action.description }}</div>
              </div>
              <el-button
                size="small"
                type="primary"
                plain
                :loading="docLoading === action.kind"
                :disabled="!form.id || !!docLoading"
                @click="generateDoc(action.kind)"
              >
                生成
              </el-button>
            </div>
          </div>

          <div class="side-divider"></div>

          <div class="pdf-action">
            <div>
              <div class="doc-title">铭牌 PDF</div>
              <div class="doc-desc">按当前内容重新生成并归档</div>
            </div>
            <el-button
              size="small"
              :loading="form.pdfGenerating"
              :disabled="!form.id"
              @click="$emit('regenerate', form)"
            >
              重新生成
            </el-button>
          </div>

          <p class="side-note">单据会生成到项目资料的“发货资料”目录，并自动索引。</p>
        </aside>
      </el-col>
    </el-row>

    <div class="editor-actions">
      <el-button @click="$emit('cancel')">取消</el-button>
      <el-button
        type="primary"
        :loading="form.saving"
        :disabled="!form.hasLabel"
        @click="$emit('save', form)"
      >
        保存并生成铭牌 PDF
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Box, Document, Tickets } from '@element-plus/icons-vue'
import { NAMEPLATE_DOC_ACTIONS, generateNameplateDoc } from './nameplateDocs'

const props = defineProps({
  form: { type: Object, required: true },
  product: { type: Object, required: true },
  project: { type: Object, required: true },
})
defineEmits(['save', 'cancel', 'go-label', 'regenerate'])

const DOC_ICONS = {
  accessory: Box,
  task: Tickets,
  power: Document,
}

const LABEL_GROUPS = [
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

const docLoading = ref('')

const generateDoc = async (kind) => {
  if (!props.form.id) {
    ElMessage.warning('请先保存项目铭牌，再生成单据')
    return
  }
  docLoading.value = kind
  try {
    await generateNameplateDoc(props.form.id, kind)
  } finally {
    docLoading.value = ''
  }
}
</script>

<style scoped>
.nameplate-editor { padding: 2px 0 0; }
.label-missing {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}
.label-missing :deep(.el-alert) { flex: 1; }
.panel {
  padding: 16px 18px 6px;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
}
.panel-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.panel-title {
  color: #303133;
  font-size: 15px;
  font-weight: 600;
}
.panel-hint { color: #909399; font-size: 12px; }
.editor-form { margin-top: 2px; }
.readonly-text { color: #303133; }
.subhead {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin: 4px 0 14px;
  padding-top: 12px;
  border-top: 1px dashed #ebeef5;
}
.subhead span { color: #303133; font-size: 14px; font-weight: 600; }
.subhead small { color: #909399; font-size: 12px; }
.param-section {
  margin-top: 14px;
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
  color: #303133;
  font-size: 14px;
  font-weight: 600;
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
.param-section-hint { color: #909399; font-size: 12px; }
.param-groups {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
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
.side-panel {
  position: sticky;
  top: 12px;
  padding: 16px;
  border: 1px solid #e4e7ed;
  border-radius: 10px;
  background: #fff;
}
.side-panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.side-panel-title { color: #303133; font-size: 15px; font-weight: 600; }
.side-panel-sub {
  margin: 6px 0 14px;
  color: #909399;
  font-size: 12px;
  line-height: 1.5;
}
.doc-list { display: flex; flex-direction: column; gap: 8px; }
.doc-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fafcff;
}
.doc-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  border-radius: 8px;
  background: #ecf5ff;
  color: var(--el-color-primary);
}
.doc-body { flex: 1; min-width: 0; }
.doc-title { color: #303133; font-size: 13px; font-weight: 600; }
.doc-desc { margin-top: 2px; color: #909399; font-size: 11px; }
.side-divider { height: 1px; margin: 14px 0; background: #ebeef5; }
.pdf-action {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.side-note {
  margin: 14px 0 0;
  padding-top: 10px;
  border-top: 1px dashed #ebeef5;
  color: #a8abb2;
  font-size: 11px;
  line-height: 1.5;
}
.editor-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
}
@media (max-width: 1100px) {
  .param-groups { grid-template-columns: 1fr; }
  .side-panel { position: static; margin-top: 14px; }
}
</style>
