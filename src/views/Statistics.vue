<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">统计分析</h2>
      <div>
        <el-select
          v-model="selectedFossilId"
          placeholder="选择化石标本"
          style="width: 220px; margin-right: 12px;"
          clearable
          @change="onFossilChange"
        >
          <el-option
            v-for="fossil in store.fossils"
            :key="fossil.id"
            :label="fossil.name"
            :value="fossil.id"
          />
        </el-select>
        <el-button type="success" :disabled="filteredMeasurements.length === 0" @click="exportCSV">
          <el-icon><Download /></el-icon>
          导出CSV
        </el-button>
      </div>
    </div>

    <el-row :gutter="16" style="margin-bottom: 16px;">
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">总测量数</div>
          <div class="value">{{ filteredMeasurements.length }}</div>
          <div class="icon">📏</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">长度测量</div>
          <div class="value">{{ stats.length.count }}</div>
          <div class="icon">📐</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">角度测量</div>
          <div class="value">{{ stats.angle.count }}</div>
          <div class="icon">📊</div>
        </div>
      </el-col>
      <el-col :span="6">
        <div class="stat-card">
          <div class="label">化石标本数</div>
          <div class="value">{{ store.fossils.length }}</div>
          <div class="icon">🦴</div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="flex: 1; min-height: 0;">
      <el-col :span="12">
        <el-card class="h-full">
          <template #header>
            <span><strong>按类型统计</strong></span>
          </template>
          <div class="type-stats">
            <div v-if="filteredMeasurements.length === 0" class="empty-state">
              <div class="icon">📊</div>
              <div class="text">暂无数据</div>
            </div>
            <el-table v-else :data="typeStatsData" max-height="300">
              <el-table-column prop="type" label="测量类型" width="100">
                <template #default="{ row }">
                  <el-tag :type="row.tagType">{{ row.label }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="count" label="数量" width="80" />
              <el-table-column prop="avg" label="平均值" width="140">
                <template #default="{ row }">
                  {{ row.avg.toFixed(2) }} {{ row.unit }}
                </template>
              </el-table-column>
              <el-table-column prop="min" label="最小值" width="140">
                <template #default="{ row }">
                  {{ row.min.toFixed(2) }} {{ row.unit }}
                </template>
              </el-table-column>
              <el-table-column prop="max" label="最大值" width="140">
                <template #default="{ row }">
                  {{ row.max.toFixed(2) }} {{ row.unit }}
                </template>
              </el-table-column>
              <el-table-column prop="std" label="标准差" width="140">
                <template #default="{ row }">
                  {{ row.std.toFixed(2) }} {{ row.unit }}
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-card>
      </el-col>

      <el-col :span="12">
        <el-card class="h-full">
          <template #header>
            <span><strong>测量数据分布</strong></span>
          </template>
          <div class="chart-container">
            <div v-if="filteredMeasurements.length === 0" class="empty-state">
              <div class="icon">📈</div>
              <div class="text">暂无数据</div>
            </div>
            <canvas v-else ref="chartCanvas" width="480" height="280"></canvas>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" style="margin-top: 16px;">
      <el-col :span="24">
        <el-card>
          <template #header>
            <span><strong>详细数据</strong></span>
          </template>
          <el-table
            :data="filteredMeasurements"
            max-height="300"
            v-loading="store.loading"
          >
            <el-table-column prop="id" label="ID" width="60" />
            <el-table-column label="化石名称" min-width="140">
              <template #default="{ row }">
                {{ getFossilName(row.fossil_id) }}
              </template>
            </el-table-column>
            <el-table-column prop="name" label="测量名称" min-width="140" />
            <el-table-column prop="type" label="类型" width="80">
              <template #default="{ row }">
                <el-tag size="small">{{ getTypeLabel(row.type) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="数值" width="130">
              <template #default="{ row }">
                <strong>{{ row.value.toFixed(2) }}</strong> {{ row.unit }}
              </template>
            </el-table-column>
            <el-table-column label="标准化值 (Z-Score)" width="160">
              <template #default="{ row }">
                {{ getZScore(row).toFixed(3) }}
              </template>
            </el-table-column>
            <el-table-column label="与均值偏差" width="140">
              <template #default="{ row }">
                <span :class="getDeviationClass(row)">
                  {{ getDeviation(row) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="notes" label="备注" min-width="150" show-overflow-tooltip />
            <el-table-column prop="created_at" label="时间" width="160">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Download } from '@element-plus/icons-vue'
import { useFossilStore, type Measurement } from '@/stores/fossil'

const store = useFossilStore()
const chartCanvas = ref<HTMLCanvasElement>()

const selectedFossilId = ref<number | null>(null)

const filteredMeasurements = computed(() => {
  if (selectedFossilId.value) {
    return store.measurements.filter(m => m.fossil_id === selectedFossilId.value)
  }
  return store.measurements
})

const stats = computed(() => {
  const calculateStats = (type: string) => {
    const items = filteredMeasurements.value.filter(m => m.type === type)
    const values = items.map(m => m.value)
    
    if (values.length === 0) {
      return { count: 0, avg: 0, min: 0, max: 0, std: 0 }
    }
    
    const avg = values.reduce((a, b) => a + b, 0) / values.length
    const min = Math.min(...values)
    const max = Math.max(...values)
    const variance = values.reduce((a, b) => a + Math.pow(b - avg, 2), 0) / values.length
    const std = Math.sqrt(variance)
    
    return { count: items.length, avg, min, max, std }
  }

  return {
    length: calculateStats('length'),
    angle: calculateStats('angle'),
    area: calculateStats('area'),
    volume: calculateStats('volume')
  }
})

const typeStatsData = computed(() => {
  return [
    {
      type: 'length',
      label: '长度',
      unit: 'mm',
      tagType: 'primary',
      ...stats.value.length
    },
    {
      type: 'angle',
      label: '角度',
      unit: '°',
      tagType: 'success',
      ...stats.value.angle
    },
    {
      type: 'area',
      label: '面积',
      unit: 'mm²',
      tagType: 'warning',
      ...stats.value.area
    },
    {
      type: 'volume',
      label: '体积',
      unit: 'mm³',
      tagType: 'danger',
      ...stats.value.volume
    }
  ].filter(s => s.count > 0)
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

function getFossilName(fossilId: number): string {
  const fossil = store.fossils.find(f => f.id === fossilId)
  return fossil?.name || '--'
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

function getZScore(measurement: Measurement): number {
  const typeStats = stats.value[measurement.type as keyof typeof stats.value]
  if (!typeStats || typeStats.std === 0) return 0
  return (measurement.value - typeStats.avg) / typeStats.std
}

function getDeviation(measurement: Measurement): string {
  const typeStats = stats.value[measurement.type as keyof typeof stats.value]
  if (!typeStats || typeStats.avg === 0) return '0%'
  const deviation = ((measurement.value - typeStats.avg) / typeStats.avg) * 100
  return `${deviation >= 0 ? '+' : ''}${deviation.toFixed(1)}%`
}

function getDeviationClass(measurement: Measurement): string {
  const z = getZScore(measurement)
  if (z > 2) return 'text-red-600 font-bold'
  if (z > 1) return 'text-orange-500'
  if (z < -2) return 'text-red-600 font-bold'
  if (z < -1) return 'text-orange-500'
  return 'text-green-600'
}

function drawChart() {
  if (!chartCanvas.value || filteredMeasurements.value.length === 0) return

  const canvas = chartCanvas.value
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  const width = canvas.width
  const height = canvas.height
  const padding = { top: 30, right: 20, bottom: 50, left: 60 }
  const chartWidth = width - padding.left - padding.right
  const chartHeight = height - padding.top - padding.bottom

  ctx.clearRect(0, 0, width, height)

  const types = ['length', 'angle', 'area', 'volume']
  const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444']
  
  const barWidth = chartWidth / types.length * 0.6
  const maxCount = Math.max(...types.map(t => {
    const s = stats.value[t as keyof typeof stats.value]
    return s.count
  }))

  if (maxCount === 0) return

  ctx.fillStyle = '#f7fafc'
  ctx.fillRect(padding.left, padding.top, chartWidth, chartHeight)

  ctx.strokeStyle = '#e2e8f0'
  ctx.lineWidth = 1
  for (let i = 0; i <= 5; i++) {
    const y = padding.top + (chartHeight / 5) * i
    ctx.beginPath()
    ctx.moveTo(padding.left, y)
    ctx.lineTo(width - padding.right, y)
    ctx.stroke()
    
    const value = Math.round(maxCount - (maxCount / 5) * i)
    ctx.fillStyle = '#718096'
    ctx.font = '11px sans-serif'
    ctx.textAlign = 'right'
    ctx.fillText(value.toString(), padding.left - 8, y + 4)
  }

  types.forEach((type, i) => {
    const typeStats = stats.value[type as keyof typeof stats.value]
    const barHeight = (typeStats.count / maxCount) * chartHeight
    const x = padding.left + (chartWidth / types.length) * i + (chartWidth / types.length - barWidth) / 2
    const y = padding.top + chartHeight - barHeight

    ctx.fillStyle = colors[i]
    ctx.fillRect(x, y, barWidth, barHeight)

    ctx.fillStyle = '#1a202c'
    ctx.font = 'bold 14px sans-serif'
    ctx.textAlign = 'center'
    ctx.fillText(typeStats.count.toString(), x + barWidth / 2, y - 8)

    ctx.fillStyle = '#4a5568'
    ctx.font = '12px sans-serif'
    ctx.fillText(getTypeLabel(type), x + barWidth / 2, height - padding.bottom + 20)
  })

  ctx.fillStyle = '#2d3748'
  ctx.font = 'bold 12px sans-serif'
  ctx.textAlign = 'center'
  ctx.fillText('测量类型', width / 2, height - 10)

  ctx.save()
  ctx.translate(15, height / 2)
  ctx.rotate(-Math.PI / 2)
  ctx.fillText('数量', 0, 0)
  ctx.restore()
}

async function exportCSV() {
  if (filteredMeasurements.value.length === 0) {
    ElMessage.warning('没有可导出的数据')
    return
  }

  const headers = [
    'ID', '化石名称', '测量名称', '类型', '数值', '单位',
    '平均值', '标准差', 'Z-Score', '偏差%', '备注', '创建时间'
  ]
  
  const rows = filteredMeasurements.value.map(m => {
    const fossil = store.fossils.find(f => f.id === m.fossil_id)
    const typeStats = stats.value[m.type as keyof typeof stats.value]
    const zScore = getZScore(m)
    const deviation = typeStats.avg > 0 
      ? ((m.value - typeStats.avg) / typeStats.avg * 100).toFixed(2)
      : '0'
    
    return [
      m.id,
      fossil?.name || '',
      m.name,
      getTypeLabel(m.type),
      m.value.toFixed(4),
      m.unit,
      typeStats.avg.toFixed(4),
      typeStats.std.toFixed(4),
      zScore.toFixed(4),
      `${deviation}%`,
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
  link.download = `statistics_${new Date().toISOString().slice(0, 10)}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)

  ElMessage.success('统计数据导出成功')
}

function onFossilChange() {
  nextTick(() => drawChart())
}

watch(filteredMeasurements, () => {
  nextTick(() => drawChart())
}, { deep: true })

onMounted(async () => {
  await store.loadFossils()
  await store.loadMeasurements()
  nextTick(() => drawChart())
})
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

.stat-card {
  position: relative;
  overflow: hidden;
}

.type-stats {
  width: 100%;
}

.chart-container {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 300px;
}

.chart-container canvas {
  max-width: 100%;
}
</style>
