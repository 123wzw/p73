<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">数据看板</h2>
    </div>

    <el-row :gutter="16" class="stats-row">
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">化石标本总数</div>
          <div class="value">{{ store.totalFossils }}</div>
          <div class="icon">🦴</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">重建模型总数</div>
          <div class="value">{{ store.totalReconstructions }}</div>
          <div class="icon">🧊</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">测量记录总数</div>
          <div class="value">{{ store.totalMeasurements }}</div>
          <div class="icon">📏</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">数据总大小</div>
          <div class="value">-- GB</div>
          <div class="icon">💾</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="flex: 1; min-height: 0;">
      <el-col :span="14">
        <el-card class="h-full">
          <template #header>
            <span><strong>最近导入的化石</strong></span>
            <el-button type="primary" size="small" style="float: right;" @click="goToImport">
              <el-icon><Plus /></el-icon>
              导入新数据
            </el-button>
          </template>
          <el-table v-loading="store.loading" :data="store.fossils" max-height="400">
            <el-table-column prop="name" label="标本名称" min-width="150" />
            <el-table-column prop="species" label="物种" min-width="120" />
            <el-table-column prop="data_type" label="数据类型" width="100">
              <template #default="{ row }">
                <el-tag :type="row.data_type === 'dicom' ? 'primary' : 'success'">
                  {{ row.data_type.toUpperCase() }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="slice_count" label="切片数" width="100" />
            <el-table-column prop="created_at" label="导入时间" width="180">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template #default="{ row }">
                <el-button size="small" type="primary" link @click="openViewer(row)">
                  查看3D
                </el-button>
                <el-button size="small" type="danger" link @click="deleteFossil(row)">
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="store.fossils.length === 0 && !store.loading" class="empty-state">
            <div class="icon">📂</div>
            <div class="text">暂无化石数据，点击右上角按钮导入</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="10">
        <el-card class="h-full">
          <template #header>
            <span><strong>最近测量记录</strong></span>
          </template>
          <el-table v-loading="store.loading" :data="recentMeasurements" max-height="400">
            <el-table-column prop="name" label="测量名称" min-width="120" />
            <el-table-column prop="type" label="类型" width="80">
              <template #default="{ row }">
                <el-tag size="small">{{ getMeasurementTypeLabel(row.type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="数值" width="120">
              <template #default="{ row }">
                {{ row.value.toFixed(2) }} {{ row.unit }}
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" width="160">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
          </el-table>
          <div v-if="recentMeasurements.length === 0 && !store.loading" class="empty-state">
            <div class="icon">📏</div>
            <div class="text">暂无测量记录</div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useFossilStore, type Fossil } from '@/stores/fossil'

const router = useRouter()
const store = useFossilStore()

const recentMeasurements = computed(() => {
  return store.measurements.slice(0, 10)
})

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

function getMeasurementTypeLabel(type: string): string {
  const labels: Record<string, string> = {
    length: '长度',
    angle: '角度',
    area: '面积',
    volume: '体积'
  }
  return labels[type] || type
}

function goToImport() {
  router.push('/import')
}

function openViewer(fossil: Fossil) {
  store.setCurrentFossil(fossil)
  router.push('/viewer')
}

async function deleteFossil(fossil: Fossil) {
  try {
    await ElMessageBox.confirm(
      `确定要删除化石标本 "${fossil.name}" 吗？相关的重建和测量数据也会被删除。`,
      '确认删除',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消'
      }
    )
    
    const result = await store.deleteFossil(fossil.id)
    if (result > 0) {
      ElMessage.success('删除成功')
    }
  } catch {
  }
}

onMounted(async () => {
  await store.loadFossils()
  await store.loadMeasurements()
  await store.loadReconstructions()
})
</script>

<style scoped>
.stats-row {
  margin-bottom: 16px;
}

.stat-card {
  position: relative;
  overflow: hidden;
}

.h-full {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.h-full :deep(.el-card__body) {
  flex: 1;
  overflow: auto;
}
</style>
