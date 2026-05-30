<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">形态测量</h2>
      <div>
        <el-button type="primary" :disabled="!currentFossil" @click="showAddDialog = true">
        <el-icon><Plus /></el-icon>
        添加测量
      </el-button>
        <el-button type="success" :disabled="store.measurements.length === 0" @click="exportCSV">
        <el-icon><Download /></el-icon>
        导出CSV
      </el-button>
      </div>
    </div>

    <el-row :gutter="16" style="flex: 1; min-height: 0;">
      <el-col :span="8">
        <el-card class="h-full">
          <template #header>
            <span><strong>选择化石</strong></span>
          </template>
          <el-select
            v-model="selectedFossilId" placeholder="选择化石标本" style="width: 100%;" @change="onFossilChange">
            <el-option
              v-for="fossil in store.fossils"
              :key="fossil.id"
              :label="fossil.name"
              :value="fossil.id"
            />
          </el-select>

          <div v-if="currentFossil" class="fossil-info">
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="物种">
                {{ currentFossil.species || '--' }}
              </el-descriptions-item>
              <el-descriptions-item label="年代">
                {{ currentFossil.age || '--' }}
              </el-descriptions-item>
              <el-descriptions-item label="切片数">
                {{ currentFossil.slice_count }}
              </el-descriptions-item>
            </el-descriptions>
          </div>

          <div v-if="!currentFossil" class="empty-state">
            <div class="icon">🦴</div>
            <div class="text">请先选择化石标本</div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="16">
        <el-card class="h-full">
          <template #header>
            <span><strong>测量记录</strong></span>
            <div class="header-actions">
              <el-select v-model="filterType" placeholder="筛选类型" size="small" style="width: 120px;">
                <el-option label="全部" value="" />
                <el-option label="长度" value="length" />
                <el-option label="角度" value="angle" />
                <el-option label="面积" value="area" />
                <el-option label="体积" value="volume" />
              </el-select>
            </div>
          </template>

          <el-table
            v-loading="store.loading"
            :data="filteredMeasurements"
            style="width: 100%;"
            max-height="500"
          >
            <el-table-column prop="name" label="测量名称" min-width="140" />
            <el-table-column prop="type" label="类型" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="getTypeTagType(row.type)">
                  {{ getTypeLabel(row.type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="数值" width="130">
              <template #default="{ row }">
                <strong>{{ row.value.toFixed(2) }}</strong> {{ row.unit }}
              </template>
            </el-table-column>
            <el-table-column prop="notes" label="备注" min-width="150" show-overflow-tooltip />
            <el-table-column prop="created_at" label="测量时间" width="160">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100" fixed="right">
              <template #default="{ row }">
                <el-button
                  type="danger"
                  size="small"
                  link
                  @click="deleteMeasurement(row)"
                >
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="filteredMeasurements.length === 0 && !store.loading" class="empty-state">
            <div class="icon">📏</div>
            <div class="text">
              {{ currentFossil ? '暂无测量记录，点击"添加测量"开始' : '请先选择化石标本' }}
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-dialog
      v-model="showAddDialog"
      title="添加测量记录"
      width="500px"
      @close="resetAddForm"
    >
      <el-form :model="addForm" label-width="100px" ref="addFormRef">
        <el-form-item label="测量类型">
          <el-radio-group v-model="addForm.type" @change="onMeasureTypeChange">
            <el-radio value="length">长度</el-radio>
            <el-radio value="angle">角度</el-radio>
            <el-radio value="area">面积</el-radio>
            <el-radio value="volume">体积</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="测量名称">
          <el-input v-model="addForm.name" placeholder="例如：股骨长度" />
        </el-form-item>
        <el-form-item v-if="addForm.type === 'length'" label="点坐标">
          <div class="point-inputs">
            <div class="point-group">
              <label>点1 (X, Y, Z)</label>
              <div class="coord-inputs">
                <el-input-number v-model="addForm.point1[0]" placeholder="X" size="small" :precision="3" />
                <el-input-number v-model="addForm.point1[1]" placeholder="Y" size="small" :precision="3" />
                <el-input-number v-model="addForm.point1[2]" placeholder="Z" size="small" :precision="3" />
              </div>
            </div>
            <div class="point-group">
              <label>点2 (X, Y, Z)</label>
              <div class="coord-inputs">
                <el-input-number v-model="addForm.point2[0]" placeholder="X" size="small" :precision="3" />
                <el-input-number v-model="addForm.point2[1]" placeholder="Y" size="small" :precision="3" />
                <el-input-number v-model="addForm.point2[2]" placeholder="Z" size="small" :precision="3" />
              </div>
            </div>
            <el-button type="primary" size="small" @click="calculateLength">
              <el-icon><Calculator /></el-icon>
              计算距离
            </el-button>
          </div>
        </el-form-item>
        <el-form-item v-if="addForm.type === 'angle'" label="点坐标">
          <div class="point-inputs">
            <div class="point-group">
              <label>点1 (X, Y, Z)</label>
              <div class="coord-inputs">
                <el-input-number v-model="addForm.point1[0]" placeholder="X" size="small" :precision="3" />
                <el-input-number v-model="addForm.point1[1]" placeholder="Y" size="small" :precision="3" />
                <el-input-number v-model="addForm.point1[2]" placeholder="Z" size="small" :precision="3" />
              </div>
            </div>
            <div class="point-group">
              <label>顶点 (X, Y, Z)</label>
              <div class="coord-inputs">
                <el-input-number v-model="addForm.vertex[0]" placeholder="X" size="small" :precision="3" />
                <el-input-number v-model="addForm.vertex[1]" placeholder="Y" size="small" :precision="3" />
                <el-input-number v-model="addForm.vertex[2]" placeholder="Z" size="small" :precision="3" />
              </div>
            </div>
            <div class="point-group">
              <label>点2 (X, Y, Z)</label>
              <div class="coord-inputs">
                <el-input-number v-model="addForm.point2[0]" placeholder="X" size="small" :precision="3" />
                <el-input-number v-model="addForm.point2[1]" placeholder="Y" size="small" :precision="3" />
                <el-input-number v-model="addForm.point2[2]" placeholder="Z" size="small" :precision="3" />
              </div>
            </div>
            <el-button type="primary" size="small" @click="calculateAngle">
              <el-icon><Calculator /></el-icon>
              计算角度
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label="测量数值">
          <el-input-number
            v-model="addForm.value"
            :min="0"
            :precision="4"
            style="width: 200px;"
          />
          <span style="margin-left: 8px;">{{ addForm.unit }}</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input
            v-model="addForm.notes"
            type="textarea"
            :rows="2"
            placeholder="输入备注信息"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAddDialog = false">取消</el-button>
        <el-button type="primary" @click="saveMeasurement">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus, Download, Calculator } from '@element-plus/icons-vue'
import { useFossilStore, type Fossil, type Measurement } from '@/stores/fossil'
import { vtkApi } from '@/api/vtk'

const store = useFossilStore()

const selectedFossilId = ref<number | null>(null)
const filterType = ref('')
const showAddDialog = ref(false)
const addFormRef = ref<FormInstance>()

const addForm = reactive({
  type: 'length' as 'length' | 'angle' | 'area' | 'volume',
  name: '',
  value: 0,
  unit: 'mm',
  point1: [0, 0, 0] as [number, number, number],
  point2: [0, 0, 0] as [number, number, number],
  vertex: [0, 0, 0] as [number, number, number],
  notes: ''
})

const currentFossil = computed<Fossil | null>(() => {
  if (!selectedFossilId.value) return null
  return store.fossils.find(f => f.id === selectedFossilId.value) || null
})

const filteredMeasurements = computed(() => {
  if (!selectedFossilId.value) return []
  const measurements = store.measurements.filter(m => m.fossil_id === selectedFossilId.value)
  if (!filterType.value) {
    return measurements.filter(m => m.type === filterType.value)
  }
  return measurements
})

function getTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    length: '长度',
    angle: '角度',
    area: '面积',
    volume: '体积'
  }
  return labels[type] || type
}

function getTypeTagType(type: string): string {
  const types: Record<string, string> = {
    length: 'primary',
    angle: 'success',
    area: 'warning',
    volume: 'danger'
  }
  return types[type] || 'info'
}

function formatDate(dateStr: string): string {
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

function onMeasureTypeChange() {
  if (addForm.type === 'length') {
    addForm.unit = 'mm'
  } else if (addForm.type === 'angle') {
    addForm.unit = '°'
  } else if (addForm.type === 'area') {
    addForm.unit = 'mm²'
  } else if (addForm.type === 'volume') {
    addForm.unit = 'mm³'
  }
  addForm.value = 0
}

async function calculateLength() {
  try {
    const result = await vtkApi.measureDistance(addForm.point1, addForm.point2)
    addForm.value = result.distance
    addForm.unit = result.unit
    ElMessage.success(`计算完成: ${result.distance.toFixed(4)} ${result.unit}`)
  } catch (error) {
    ElMessage.error('计算失败，请确保已加载3D数据')
  }
}

async function calculateAngle() {
  try {
    const result = await vtkApi.measureAngle(addForm.point1, addForm.vertex, addForm.point2)
    addForm.value = result.angle
    addForm.unit = result.unit
    ElMessage.success(`计算完成: ${result.angle.toFixed(2)} ${result.unit}`)
  } catch (error) {
    ElMessage.error('计算失败，请确保已加载3D数据')
  }
}

async function saveMeasurement() {
  if (!currentFossil.value) {
    ElMessage.warning('请先选择化石标本')
    return
  }
  if (!addForm.name.trim()) {
    ElMessage.warning('请输入测量名称')
    return
  }

  const pointsData = addForm.type === 'length'
    ? JSON.stringify({ point1: addForm.point1, point2: addForm.point2 })
    : addForm.type === 'angle'
    ? JSON.stringify({ point1: addForm.point1, vertex: addForm.vertex, point2: addForm.point2 })
    : ''

  const id = await store.createMeasurement({
    fossil_id: currentFossil.value.id,
    type: addForm.type,
    name: addForm.name,
    value: addForm.value,
    unit: addForm.unit,
    points: pointsData || undefined,
    notes: addForm.notes
  })

  if (id) {
    ElMessage.success('测量记录已保存')
    showAddDialog.value = false
  }
}

async function deleteMeasurement(measurement: Measurement) {
  try {
    await ElMessageBox.confirm(
      `确定要删除测量记录 "${measurement.name}" 吗？`,
      '确认删除',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消'
      }
    )
    const result = await store.deleteMeasurement(measurement.id)
    if (result > 0) {
      ElMessage.success('删除成功')
    }
  } catch {
  }
}

function resetAddForm() {
  addForm.type = 'length'
  addForm.name = ''
  addForm.value = 0
  addForm.unit = 'mm'
  addForm.point1 = [0, 0, 0]
  addForm.point2 = [0, 0, 0]
  addForm.vertex = [0, 0, 0]
  addForm.notes = ''
}

function onFossilChange() {
  if (selectedFossilId.value) {
    store.loadMeasurements(selectedFossilId.value)
  }
}

async function exportCSV() {
  if (store.measurements.length === 0) {
    ElMessage.warning('没有可导出的测量数据')
    return
  }

  const headers = ['ID', '化石名称', '测量名称', '类型', '数值', '单位', '备注', '创建时间']
  const rows = store.measurements.map(m => {
    const fossil = store.fossils.find(f => f.id === m.fossil_id)
    return [
      m.id,
      fossil?.name || '',
      m.name,
      getTypeLabel(m.type),
      m.value.toFixed(4),
      m.unit,
      m.notes || '',
      m.created_at
    ]
  })

  const csvContent = [
    headers.join(','),
    ...rows.map(row => row.map(cell => `"${cell}"`).join(','))
  ].join('\n')

  const BOM = '\uFEFF'
  const blob = new Blob([BOM + csvContent], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `measurements_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)

  ElMessage.success('CSV导出成功')
}

async function loadData() {
  store.loadFossils()
  store.loadMeasurements()
}

loadData()
</script>

<style scoped>
.h-full {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.h-full :deep(.el-card__body) {
  flex: 1;
  overflow: auto;
}

.fossil-info {
  margin-top: 16px;
}

.header-actions {
  float: right;
}

.point-inputs {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.point-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.point-group label {
  font-size: 12px;
  color: #606266;
}

.coord-inputs {
  display: flex;
  gap: 8px;
}

.coord-inputs .el-input-number {
  width: 100px;
}
</style>
