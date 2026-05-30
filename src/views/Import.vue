<template>
  <div class="page-container">
    <div class="page-header">
      <h2 class="page-title">数据导入</h2>
    </div>

    <el-row :gutter="16" style="flex: 1; min-height: 0;">
      <el-col :span="12">
        <el-card class="h-full">
          <template #header>
            <span><strong>导入选项</strong></span>
          </template>

          <el-form :model="formData" label-width="100px" class="import-form">
            <el-form-item label="数据类型">
              <el-radio-group v-model="formData.dataType" @change="onDataTypeChange">
                <el-radio value="dicom">DICOM 序列</el-radio>
                <el-radio value="tiff">TIFF 堆栈</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item v-if="formData.dataType === 'dicom'" label="DICOM目录">
              <el-input v-model="formData.dataPath" placeholder="选择包含DICOM文件的目录" readonly>
                <template #append>
                  <el-button @click="selectDicomDirectory">
                    <el-icon><FolderOpened /></el-icon>
                    浏览
                  </el-button>
                </template>
              </el-input>
            </el-form-item>

            <el-form-item v-if="formData.dataType === 'tiff'" label="TIFF数据">
              <div class="tiff-import-options">
                <el-radio-group v-model="formData.tiffImportMode" size="small">
                  <el-radio-button value="files">选择文件</el-radio-button>
                  <el-radio-button value="directory">选择目录</el-radio-button>
                </el-radio-group>
              </div>
              <el-input
                v-if="formData.tiffImportMode === 'files'"
                v-model="formData.filesPreview"
                placeholder="选择TIFF图像文件"
                readonly
              >
                <template #append>
                  <el-button @click="selectTiffFiles">
                    <el-icon><Picture /></el-icon>
                    选择文件
                  </el-button>
                </template>
              </el-input>
              <el-input
                v-else
                v-model="formData.tiffDirectory"
                placeholder="选择包含TIFF文件的目录"
                readonly
              >
                <template #append>
                  <el-button @click="selectTiffDirectory">
                    <el-icon><FolderOpened /></el-icon>
                    浏览
                  </el-button>
                </template>
              </el-input>
              <div v-if="formData.tiffFiles.length > 0" class="file-count">
                已加载 {{ formData.tiffFiles.length }} 个文件
              </div>
            </el-form-item>

            <el-divider />

            <el-form-item label="标本名称">
              <el-input v-model="formData.name" placeholder="输入标本名称" />
            </el-form-item>

            <el-form-item label="物种">
              <el-input v-model="formData.species" placeholder="例如：霸王龙" />
            </el-form-item>

            <el-form-item label="年代">
              <el-input v-model="formData.age" placeholder="例如：白垩纪晚期" />
            </el-form-item>

            <el-form-item label="出土地点">
              <el-input v-model="formData.location" placeholder="例如：中国辽宁" />
            </el-form-item>

            <el-form-item label="描述">
              <el-input
                v-model="formData.description"
                type="textarea"
                :rows="3"
                placeholder="输入标本描述信息"
              />
            </el-form-item>

            <el-form-item>
              <el-button
                type="primary"
                :loading="loading"
                :disabled="!canImport"
                @click="startImport"
                size="large"
              >
                <el-icon v-if="!loading"><Upload /></el-icon>
                {{ loading ? '导入中...' : '开始导入' }}
              </el-button>
              <el-button @click="resetForm" size="large">
                重置
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <el-col :span="12">
        <el-card class="h-full">
          <template #header>
            <span><strong>数据预览</strong></span>
          </template>

          <div v-if="!previewData" class="empty-state">
            <div class="icon">🖼️</div>
            <div class="text">导入数据后将显示预览</div>
          </div>

          <div v-else class="preview-container">
            <div class="preview-info">
              <el-descriptions :column="1" border size="small">
                <el-descriptions-item label="数据类型">
                  {{ formData.dataType.toUpperCase() }}
                </el-descriptions-item>
                <el-descriptions-item label="尺寸">
                  {{ previewData.dimensions?.join(' × ') || '--' }}
                </el-descriptions-item>
                <el-descriptions-item label="切片数">
                  {{ previewData.slice_count || '--' }}
                </el-descriptions-item>
                <el-descriptions-item label="体素间距">
                  X: {{ previewData.voxel_spacing_x?.toFixed(3) || '--' }} mm
                  Y: {{ previewData.voxel_spacing_y?.toFixed(3) || '--' }} mm
                  Z: {{ previewData.voxel_spacing_z?.toFixed(3) || '--' }} mm
                </el-descriptions-item>
              </el-descriptions>
            </div>

            <div v-if="sliceImage" class="slice-preview">
              <div class="slice-controls">
                <span>Z轴切片:</span>
                <el-slider
                  v-model="currentSlice"
                  :min="0"
                  :max="(previewData.slice_count || 1) - 1"
                  :step="1"
                  @change="loadSlice"
                />
              </div>
              <div class="slice-image">
                <img :src="`data:image/png;base64,${sliceImage}`" alt="Slice Preview" />
              </div>
            </div>

            <div v-if="histogramData" class="histogram-container">
              <h4>灰度直方图</h4>
              <div class="histogram-chart">
                <canvas ref="histogramCanvas" width="400" height="150"></canvas>
              </div>
              <div class="histogram-stats">
                <span>最小值: {{ histogramData.min_value.toFixed(0) }}</span>
                <span>最大值: {{ histogramData.max_value.toFixed(0) }}</span>
                <span>均值: {{ histogramData.mean_value.toFixed(1) }}</span>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { FolderOpened, Picture, Upload } from '@element-plus/icons-vue'
import { vtkApi, type VolumeMetadata, type HistogramData } from '@/api/vtk'
import { useFossilStore } from '@/stores/fossil'

const router = useRouter()
const store = useFossilStore()
const histogramCanvas = ref<HTMLCanvasElement>()

const loading = ref(false)
const previewData = ref<VolumeMetadata | null>(null)
const sliceImage = ref<string>('')
const histogramData = ref<HistogramData | null>(null)
const currentSlice = ref(0)

const formData = reactive({
  dataType: 'dicom' as 'dicom' | 'tiff',
  dataPath: '',
  tiffImportMode: 'files' as 'files' | 'directory',
  tiffDirectory: '',
  tiffFiles: [] as string[],
  name: '',
  species: '',
  age: '',
  location: '',
  description: ''
})

const filesPreview = computed(() => {
  if (formData.tiffFiles.length === 0) return ''
  if (formData.tiffFiles.length === 1) return formData.tiffFiles[0]
  return `${formData.tiffFiles[0]} ... (${formData.tiffFiles.length} 个文件)`
})

const canImport = computed(() => {
  if (!formData.name.trim()) return false
  if (formData.dataType === 'dicom' && !formData.dataPath) return false
  if (formData.dataType === 'tiff' && formData.tiffFiles.length === 0) return false
  if (formData.dataType === 'tiff' && formData.tiffImportMode === 'directory' && !formData.tiffDirectory) return false
  return true
})

function onDataTypeChange() {
  formData.dataPath = ''
  formData.tiffImportMode = 'files'
  formData.tiffDirectory = ''
  formData.tiffFiles = []
  previewData.value = null
  sliceImage.value = ''
  histogramData.value = null
}

async function selectDicomDirectory() {
  const path = await window.electronAPI.selectDirectory()
  if (path) {
    formData.dataPath = path
    await loadDicomData(path)
  }
}

async function selectTiffFiles() {
  const files = await window.electronAPI.selectFiles([
    { name: 'TIFF Images', extensions: ['tif', 'tiff'] }
  ])
  if (files && files.length > 0) {
    formData.tiffFiles = files
    await loadTiffData(files)
  }
}

async function selectTiffDirectory() {
  const path = await window.electronAPI.selectDirectory()
  if (path) {
    formData.tiffDirectory = path
    try {
      const fs = require('fs')
      const pathModule = require('path')
      const allFiles = fs.readdirSync(path)
      const tiffFiles = allFiles
        .filter((f: string) => /\.(tif|tiff)$/i.test(f))
        .map((f: string) => pathModule.join(path, f))
      
      if (tiffFiles.length === 0) {
        ElMessage.warning('目录中未找到 TIFF 文件')
        return
      }
      
      formData.tiffFiles = tiffFiles
      ElMessage.info(`发现 ${tiffFiles.length} 个 TIFF 文件，正在加载...`)
      await loadTiffData(tiffFiles)
    } catch (error) {
      console.error('Read TIFF directory error:', error)
      ElMessage.error('读取目录失败')
    }
  }
}

async function loadDicomData(directory: string) {
  loading.value = true
  try {
    const result = await vtkApi.loadDicom(directory)
    if (result.success) {
      previewData.value = result.metadata
      currentSlice.value = Math.floor((result.metadata.slice_count - 1) / 2)
      await loadSlice()
      await loadHistogram()
      if (!formData.name) {
        formData.name = directory.split(/[\\/]/).pop() || '未命名标本'
      }
    } else {
      ElMessage.error('加载DICOM数据失败')
    }
  } catch (error) {
    console.error('Load DICOM error:', error)
    ElMessage.error('加载DICOM数据失败')
  } finally {
    loading.value = false
  }
}

async function loadTiffData(files: string[]) {
  loading.value = true
  try {
    const result = await vtkApi.loadTiff(files)
    if (result.success) {
      previewData.value = result.metadata
      currentSlice.value = Math.floor((result.metadata.slice_count - 1) / 2)
      await loadSlice()
      await loadHistogram()
      if (!formData.name) {
        const firstFile = files[0]
        const fileName = firstFile.split(/[\\/]/).pop() || ''
        formData.name = fileName.replace(/\.[^.]+$/, '') + ' 堆栈'
      }
    } else {
      ElMessage.error('加载TIFF数据失败')
    }
  } catch (error) {
    console.error('Load TIFF error:', error)
    ElMessage.error('加载TIFF数据失败')
  } finally {
    loading.value = false
  }
}

async function loadSlice() {
  if (!previewData.value) return
  try {
    const result = await vtkApi.getSlice('z', currentSlice.value)
    sliceImage.value = result.image
  } catch (error) {
    console.error('Load slice error:', error)
  }
}

async function loadHistogram() {
  try {
    const result = await vtkApi.getHistogram(256)
    histogramData.value = result
    await nextTick()
    drawHistogram()
  } catch (error) {
    console.error('Load histogram error:', error)
  }
}

function drawHistogram() {
  if (!histogramCanvas.value || !histogramData.value) return

  const canvas = histogramCanvas.value
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  const { histogram, min_value, max_value } = histogramData.value
  const width = canvas.width
  const height = canvas.height
  const padding = 10

  ctx.clearRect(0, 0, width, height)

  const maxCount = Math.max(...histogram)
  const barWidth = (width - 2 * padding) / histogram.length

  ctx.fillStyle = '#2c5282'
  histogram.forEach((count, i) => {
    const barHeight = (count / maxCount) * (height - 2 * padding)
    const x = padding + i * barWidth
    const y = height - padding - barHeight
    ctx.fillRect(x, y, barWidth - 1, barHeight)
  })

  ctx.fillStyle = '#718096'
  ctx.font = '10px sans-serif'
  ctx.fillText(min_value.toFixed(0), padding, height - 2)
  ctx.textAlign = 'right'
  ctx.fillText(max_value.toFixed(0), width - padding, height - 2)
}

async function startImport() {
  if (!previewData.value) {
    ElMessage.warning('请先加载并预览数据')
    return
  }

  loading.value = true
  try {
    let dataPath: string
    if (formData.dataType === 'dicom') {
      dataPath = formData.dataPath
    } else if (formData.tiffImportMode === 'directory') {
      dataPath = formData.tiffDirectory
    } else {
      dataPath = formData.tiffFiles[0]
    }

    const id = await store.createFossil({
      name: formData.name,
      species: formData.species,
      age: formData.age,
      location: formData.location,
      description: formData.description,
      data_path: dataPath,
      data_type: formData.dataType,
      slice_count: previewData.value.slice_count,
      voxel_spacing_x: previewData.value.voxel_spacing_x,
      voxel_spacing_y: previewData.value.voxel_spacing_y,
      voxel_spacing_z: previewData.value.voxel_spacing_z
    })

    if (id) {
      ElMessage.success('导入成功！')
      store.setCurrentFossil(store.fossils.find(f => f.id === id) || null)
      router.push('/viewer')
    }
  } catch (error) {
    console.error('Import error:', error)
    ElMessage.error('导入失败')
  } finally {
    loading.value = false
  }
}

function resetForm() {
  formData.dataType = 'dicom'
  formData.dataPath = ''
  formData.tiffImportMode = 'files'
  formData.tiffDirectory = ''
  formData.tiffFiles = []
  formData.name = ''
  formData.species = ''
  formData.age = ''
  formData.location = ''
  formData.description = ''
  previewData.value = null
  sliceImage.value = ''
  histogramData.value = null
}

watch(histogramData, () => {
  if (histogramData.value) {
    nextTick(() => drawHistogram())
  }
})
</script>

<style scoped>
.import-form {
  max-width: 100%;
}

.file-count {
  margin-top: 8px;
  font-size: 13px;
  color: #718096;
}

.tiff-import-options {
  margin-bottom: 8px;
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

.preview-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.preview-info {
  margin-bottom: 10px;
}

.slice-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.slice-controls .el-slider {
  flex: 1;
}

.slice-image {
  text-align: center;
  background: #1a202c;
  padding: 10px;
  border-radius: 8px;
}

.slice-image img {
  max-width: 100%;
  max-height: 300px;
  object-fit: contain;
}

.histogram-container h4 {
  margin: 0 0 10px 0;
  font-size: 14px;
  color: #2d3748;
}

.histogram-chart {
  text-align: center;
  background: #f7fafc;
  padding: 10px;
  border-radius: 8px;
  margin-bottom: 8px;
}

.histogram-chart canvas {
  max-width: 100%;
}

.histogram-stats {
  display: flex;
  justify-content: space-around;
  font-size: 12px;
  color: #718096;
}
</style>
