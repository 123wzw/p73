<template>
  <div class="viewer-container">
    <div class="viewer-toolbar">
      <div class="toolbar-left">
        <el-select v-model="selectedFossilId" placeholder="选择化石标本" @change="onFossilChange" style="width: 180px;">
          <el-option
            v-for="fossil in store.fossils"
            :key="fossil.id"
            :label="fossil.name"
            :value="fossil.id"
          />
        </el-select>
        <el-tag v-if="currentFossil" type="info" size="large">
          {{ currentFossil.data_type.toUpperCase() }} | {{ currentFossil.slice_count }} 切片
        </el-tag>
      </div>
      <div class="toolbar-center">
        <el-radio-group v-model="viewLayout" size="small" @change="onLayoutChange">
          <el-radio-button value="single">单视图</el-radio-button>
          <el-radio-button value="quad">四视图</el-radio-button>
        </el-radio-group>
        <el-radio-group v-if="viewLayout === 'single'" v-model="singleViewType" size="small" @change="onSingleViewChange">
          <el-radio-button value="perspective">透视</el-radio-button>
          <el-radio-button value="front">前视</el-radio-button>
          <el-radio-button value="side">侧视</el-radio-button>
          <el-radio-button value="top">顶视</el-radio-button>
        </el-radio-group>
      </div>
      <div class="toolbar-right">
        <el-button size="small" @click="resetCamera">
          <el-icon><Refresh /></el-icon>
          重置视图
        </el-button>
        <el-button size="small" type="primary" :disabled="!currentFossil" @click="showSegmentDialog = true">
          <el-icon><MagicStick /></el-icon>
          阈值分割
        </el-button>
        <el-button size="small" :disabled="!currentFossil" @click="showLandmarkDialog = true">
          <el-icon><Location /></el-icon>
          识别 Landmark
        </el-button>
        <el-button size="small" :disabled="!currentFossil" @click="showGmDialog = true">
          <el-icon><DataAnalysis /></el-icon>
          GM 分析
        </el-button>
        <el-button size="small" type="success" :disabled="!hasMesh" @click="exportMesh">
          <el-icon><Download /></el-icon>
          导出模型
        </el-button>
      </div>
    </div>

    <div class="viewer-content" :class="{ 'quad-view': viewLayout === 'quad' }">
      <div
        v-for="(view, key) in activeViews"
        :key="key"
        class="viewer-pane"
        :class="{ 'single-pane': viewLayout === 'single' }"
      >
        <div class="pane-header">
          <span class="pane-title">{{ view.label }}</span>
          <el-button-group size="mini">
            <el-button text @click="synchronizeCamera(key)">
              <el-icon><Link /></el-icon>
            </el-button>
            <el-button text @click="resetSingleCamera(key)">
              <el-icon><Refresh /></el-icon>
            </el-button>
          </el-button-group>
        </div>
        <div :ref="el => setViewRef(key, el)" class="vtk-container"></div>
      </div>
      <div v-if="!currentFossil" class="viewer-overlay">
        <div class="empty-state">
          <div class="icon">🧊</div>
          <div class="text">请先选择或导入化石标本</div>
          <el-button type="primary" @click="goToImport">
            导入数据
          </el-button>
        </div>
      </div>
    </div>

    <div class="viewer-sidebar">
      <el-collapse v-model="activePanels">
        <el-collapse-item title="显示设置" name="display">
          <el-form label-position="top">
            <el-form-item label="背景颜色">
              <el-color-picker v-model="backgroundColor" size="small" />
            </el-form-item>
            <el-form-item label="模型颜色">
              <el-color-picker v-model="meshColor" size="small" />
            </el-form-item>
            <el-form-item label="模型透明度">
              <el-slider v-model="meshOpacity" :min="0" :max="1" :step="0.01" />
            </el-form-item>
            <el-form-item label="Landmark 显示">
              <el-switch v-model="showLandmarks" />
            </el-form-item>
            <el-form-item label="Landmark 大小">
              <el-slider v-model="landmarkSize" :min="2" :max="20" :step="1" @change="updateLandmarkDisplay" />
            </el-form-item>
            <el-form-item label="TPS 变形网格">
              <el-switch v-model="tpsGridVisible" @change="updateTPSGridDisplay" />
            </el-form-item>
          </el-form>
        </el-collapse-item>

        <el-collapse-item title="切面视图" name="slices">
          <div class="slice-viewer">
            <div class="slice-tabs">
              <el-radio-group v-model="activeSliceAxis" size="small">
                <el-radio-button value="z">Z轴</el-radio-button>
                <el-radio-button value="y">Y轴</el-radio-button>
                <el-radio-button value="x">X轴</el-radio-button>
              </el-radio-group>
            </div>
            <el-slider
              v-model="sliceIndex"
              :min="0"
              :max="maxSliceIndex"
              :step="1"
              @change="updateSlice"
            />
            <div class="slice-display" v-if="sliceImage">
              <img :src="`data:image/png;base64,${sliceImage}`" alt="Slice" />
            </div>
          </div>
        </el-collapse-item>

        <el-collapse-item title="Landmark 列表" name="landmarks">
          <div v-if="detectedLandmarks.length === 0" class="empty-state" style="padding: 20px;">
            <div class="icon" style="font-size: 32px;">📍</div>
            <div class="text">点击"识别 Landmark"开始</div>
          </div>
          <el-table v-else :data="detectedLandmarks" max-height="300" size="small">
            <el-table-column prop="label" label="名称" min-width="80" />
            <el-table-column prop="type" label="类型" width="60">
              <template #default="{ row }">
                <el-tag size="small" :type="row.type === 'anatomical' ? 'primary' : row.type === 'mathematical' ? 'success' : 'info'">
                  {{ row.type === 'anatomical' ? '解剖' : row.type === 'mathematical' ? '几何' : '表面' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="位置" min-width="100">
              <template #default="{ row }">
                <span class="coord-text">
                  {{ row.position_mm?.map(v => v.toFixed(1)).join(', ') }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="60">
              <template #default="{ $index }">
                <el-button size="small" text type="danger" @click="removeLandmark($index)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-collapse-item>

        <el-collapse-item title="重建信息" name="info">
          <el-descriptions :column="1" border size="small" v-if="currentFossil">
            <el-descriptions-item label="标本名称">
              {{ currentFossil.name }}
            </el-descriptions-item>
            <el-descriptions-item label="物种">
              {{ currentFossil.species || '--' }}
            </el-descriptions-item>
            <el-descriptions-item label="数据尺寸">
              {{ formatDimensions(currentFossil) }}
            </el-descriptions-item>
          </el-descriptions>
          <el-descriptions :column="1" border size="small" v-if="meshInfo">
            <el-descriptions-item label="顶点数">
              {{ meshInfo.vertex_count.toLocaleString() }}
            </el-descriptions-item>
            <el-descriptions-item label="面片数">
              {{ meshInfo.face_count.toLocaleString() }}
            </el-descriptions-item>
            <el-descriptions-item label="体积">
              {{ meshInfo.volume.toFixed(2) }} mm³
            </el-descriptions-item>
            <el-descriptions-item label="表面积">
              {{ meshInfo.surface_area.toFixed(2) }} mm²
            </el-descriptions-item>
          </el-descriptions>
        </el-collapse-item>
      </el-collapse>
    </div>

    <el-dialog
      v-model="showSegmentDialog"
      title="阈值分割与表面重建"
      width="600px"
      @close="onSegmentDialogClose"
    >
      <div v-loading="segmentLoading" class="segment-dialog">
        <div class="histogram-section">
          <h4>灰度直方图</h4>
          <canvas ref="histogramCanvas" width="520" height="120" class="histogram-canvas"></canvas>
          <div class="threshold-range">
            <span>阈值范围: {{ thresholdMin }} - {{ thresholdMax }}</span>
          </div>
        </div>
        <el-form label-width="120px">
          <el-form-item label="下限阈值">
            <el-slider
              v-model="thresholdMin"
              :min="histogramMin"
              :max="histogramMax"
              :step="1"
              @change="previewSegmentation"
            />
          </el-form-item>
          <el-form-item label="上限阈值">
            <el-slider
              v-model="thresholdMax"
              :min="histogramMin"
              :max="histogramMax"
              :step="1"
              @change="previewSegmentation"
            />
          </el-form-item>
          <el-form-item label="平滑迭代">
            <el-slider v-model="smoothIterations" :min="0" :max="50" :step="1" />
          </el-form-item>
          <el-form-item label="网格简化">
            <el-slider v-model="targetReduction" :min="0" :max="0.9" :step="0.05" />
          </el-form-item>
        </el-form>
        <div v-if="segmentPreview" class="preview-section">
          <h4>分割预览 (Z轴投影)</h4>
          <img :src="`data:image/png;base64,${segmentPreview}`" alt="Segmentation Preview" />
          <p class="voxel-count">
            体素数量: {{ segmentVoxelCount.toLocaleString() }}
            <el-tag
              v-if="segmentVoxelCount > MAX_VOXELS_ERROR"
              type="danger"
              size="small"
              style="margin-left: 8px;"
            >
              超出安全范围
            </el-tag>
            <el-tag
              v-else-if="segmentVoxelCount > MAX_VOXELS_WARNING"
              type="warning"
              size="small"
              style="margin-left: 8px;"
            >
              内存警告
            </el-tag>
          </p>
        </div>
      </div>
      <template #footer>
        <el-button @click="showSegmentDialog = false">取消</el-button>
        <el-button type="primary" :loading="reconstructLoading" @click="startReconstruction">
          开始重建
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="showLandmarkDialog"
      title="骨骼 Landmark 自动识别"
      width="500px"
    >
      <div v-loading="landmarkLoading" class="landmark-dialog">
        <el-form label-width="120px">
          <el-form-item label="骨骼类型">
            <el-select v-model="boneType" placeholder="选择骨骼类型">
              <el-option label="股骨" value="femur" />
              <el-option label="肱骨" value="humerus" />
              <el-option label="椎骨" value="vertebra" />
              <el-option label="通用骨骼" value="generic" />
            </el-select>
          </el-form-item>
          <el-form-item label="分割阈值">
            <el-input-number v-model="landmarkThreshold" :min="0" :max="65535" />
          </el-form-item>
        </el-form>
        <el-alert
          v-if="detectedLandmarks.length > 0"
          :title="`成功识别 ${detectedLandmarks.length} 个 Landmark`"
          type="success"
          :closable="false"
          style="margin: 16px 0;"
        />
      </div>
      <template #footer>
        <el-button @click="showLandmarkDialog = false">取消</el-button>
        <el-button type="primary" :loading="landmarkLoading" @click="runLandmarkDetection">
          开始识别
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="showGmDialog"
      title="几何形态测量学 (GM) 分析"
      width="600px"
    >
      <div v-loading="gmLoading" class="gm-dialog">
        <el-tabs v-model="gmActiveTab">
          <el-tab-pane label="Procrustes 叠加" name="procrustes">
            <el-form label-width="120px">
              <el-form-item label="参考构型">
                <el-select v-model="gmReferenceConfig" placeholder="选择参考构型">
                  <el-option
                    v-for="(cfg, idx) in gmConfigurations"
                    :key="idx"
                    :label="`构型 ${idx + 1} (${cfg.length} 个点)`"
                    :value="idx"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="当前构型">
                <el-tag>当前 landmark ({{ detectedLandmarks.length }} 个点)</el-tag>
              </el-form-item>
            </el-form>
            <div v-if="procrustesResult" class="result-display">
              <h4>叠加结果</h4>
              <el-descriptions :column="1" border size="small">
                <el-descriptions-item label="迭代次数">
                  {{ procrustesResult.n_iterations }}
                </el-descriptions-item>
                <el-descriptions-item label="是否收敛">
                  {{ procrustesResult.converged ? '是' : '否' }}
                </el-descriptions-item>
              </el-descriptions>
            </div>
          </el-tab-pane>
          <el-tab-pane label="TPS 变形网格" name="tps">
            <el-form label-width="120px">
              <el-form-item label="源构型">
                <el-tag>当前 landmark</el-tag>
              </el-form-item>
              <el-form-item label="目标构型">
                <el-select v-model="tpsTargetConfig" placeholder="选择目标构型">
                  <el-option
                    v-for="(cfg, idx) in gmConfigurations"
                    :key="idx"
                    :label="`构型 ${idx + 1}`"
                    :value="idx"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="网格分辨率">
                <el-slider v-model="tpsGridResolution" :min="4" :max="16" :step="2" />
              </el-form-item>
              <el-form-item label="平滑系数">
                <el-slider v-model="tpsSmoothing" :min="0" :max="10" :step="0.5" />
              </el-form-item>
            </el-form>
            <div v-if="tpsResult" class="result-display">
              <h4>TPS 变形结果</h4>
              <el-descriptions :column="1" border size="small">
                <el-descriptions-item label="最大变形">
                  {{ tpsResult.max_displacement.toFixed(3) }} mm
                </el-descriptions-item>
                <el-descriptions-item label="平均变形">
                  {{ tpsResult.mean_displacement.toFixed(3) }} mm
                </el-descriptions-item>
              </el-descriptions>
            </div>
          </el-tab-pane>
          <el-tab-pane label="形状变异分析" name="variation">
            <div v-if="shapeVariationResult" class="result-display">
              <h4>PCA 分析结果</h4>
              <el-table :data="pcaTableData" size="small">
                <el-table-column prop="pc" label="主成分" width="80" />
                <el-table-column prop="eigenvalue" label="特征值" width="100" />
                <el-table-column prop="explained" label="解释方差%" width="120" />
                <el-table-column prop="cumulative" label="累积%" width="100" />
              </el-table>
            </div>
            <el-alert
              v-else
              title="需要至少 2 组构型才能进行形状变异分析"
              type="info"
              :closable="false"
            />
          </el-tab-pane>
        </el-tabs>
      </div>
      <template #footer>
        <el-button @click="showGmDialog = false">关闭</el-button>
        <el-button type="primary" :loading="gmLoading" @click="runGmAnalysis">
          运行分析
        </el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showExportDialog" title="导出3D模型" width="360px">
      <el-form label-width="80px">
        <el-form-item label="文件格式">
          <el-radio-group v-model="exportFormat">
            <el-radio value="stl">STL</el-radio>
            <el-radio value="obj">OBJ</el-radio>
            <el-radio value="ply">PLY</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="文件名">
          <el-input v-model="exportFileName" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showExportDialog = false">取消</el-button>
        <el-button type="primary" @click="doExport">导出</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, nextTick, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, MagicStick, Download, Location, DataAnalysis, Link, Delete } from '@element-plus/icons-vue'
import { useFossilStore, type Fossil } from '@/stores/fossil'
import { vtkApi, type Landmark, type TPSResult, type ShapeVariationResult } from '@/api/vtk'

const router = useRouter()
const store = useFossilStore()
const histogramCanvas = ref<HTMLCanvasElement>()

const selectedFossilId = ref<number | null>(null)
const viewLayout = ref<'single' | 'quad'>('single')
const singleViewType = ref<'perspective' | 'front' | 'side' | 'top'>('perspective')
const activePanels = ref(['display', 'slices', 'landmarks', 'info'])
const activeSliceAxis = ref<'x' | 'y' | 'z'>('z')
const sliceIndex = ref(0)
const sliceImage = ref('')

const backgroundColor = ref('#1a202c')
const meshColor = ref('#8b6914')
const meshOpacity = ref(1.0)
const showLandmarks = ref(true)
const landmarkSize = ref(8)

const showSegmentDialog = ref(false)
const segmentLoading = ref(false)
const reconstructLoading = ref(false)
const thresholdMin = ref(100)
const thresholdMax = ref(3000)
const smoothIterations = ref(20)
const targetReduction = ref(0.5)
const histogramMin = ref(0)
const histogramMax = ref(65535)
const segmentPreview = ref('')
const segmentVoxelCount = ref(0)

const showLandmarkDialog = ref(false)
const landmarkLoading = ref(false)
const boneType = ref('femur')
const landmarkThreshold = ref(100)
const detectedLandmarks = ref<Landmark[]>([])

const showGmDialog = ref(false)
const gmLoading = ref(false)
const gmActiveTab = ref('procrustes')
const gmReferenceConfig = ref(0)
const tpsTargetConfig = ref(0)
const tpsGridResolution = ref(8)
const tpsSmoothing = ref(1.0)
const gmConfigurations = ref<number[][][]>([])
const procrustesResult = ref<{ n_iterations: number; converged: boolean } | null>(null)
const tpsResult = ref<TPSResult | null>(null)
const shapeVariationResult = ref<ShapeVariationResult | null>(null)

const showExportDialog = ref(false)
const exportFormat = ref<'stl' | 'obj' | 'ply'>('stl')
const exportFileName = ref('fossil_model')
const meshInfo = ref<any>(null)

const MAX_VOXELS_WARNING = 30_000_000
const MAX_VOXELS_ERROR = 50_000_000

const viewRefs = reactive<Record<string, HTMLElement | null>>({})
const viewContexts = reactive<Record<string, any>>({})
const cameraSyncEnabled = ref(true)
const landmarkActors = ref<any[]>([])
const tpsActors = ref<any[]>([])
const tpsGridVisible = ref(true)

const activeViews = computed(() => {
  if (viewLayout.value === 'single') {
    const labelMap: Record<string, string> = {
      perspective: '透视视图',
      front: '前视图 (XZ)',
      side: '侧视图 (YZ)',
      top: '顶视图 (XY)'
    }
    return {
      main: { label: labelMap[singleViewType.value], type: singleViewType.value }
    }
  }
  return {
    perspective: { label: '透视视图', type: 'perspective' },
    front: { label: '前视图 (XZ)', type: 'front' },
    side: { label: '侧视图 (YZ)', type: 'side' },
    top: { label: '顶视图 (XY)', type: 'top' }
  }
})

const pcaTableData = computed(() => {
  if (!shapeVariationResult.value) return []
  const pca = shapeVariationResult.value.pca
  return pca.eigenvalues.map((ev, i) => ({
    pc: `PC${i + 1}`,
    eigenvalue: ev.toFixed(4),
    explained: `${pca.explained_variance[i].toFixed(1)}%`,
    cumulative: `${pca.cumulative_variance[i].toFixed(1)}%`
  }))
})

function setViewRef(key: string, el: HTMLElement | null) {
  viewRefs[key] = el
}

const currentFossil = computed<Fossil | null>(() => {
  if (!selectedFossilId.value) return null
  return store.fossils.find(f => f.id === selectedFossilId.value) || null
})

const maxSliceIndex = computed(() => {
  if (!currentFossil.value) return 0
  return (currentFossil.value.slice_count || 1) - 1
})

const hasMesh = computed(() => meshInfo.value !== null)

function formatDimensions(fossil: Fossil): string {
  if (fossil.voxel_spacing_x && fossil.slice_count) {
    const dimX = Math.round(fossil.voxel_spacing_x * 512)
    const dimY = Math.round((fossil.voxel_spacing_y || fossil.voxel_spacing_x) * 512)
    const dimZ = Math.round((fossil.voxel_spacing_z || 1) * fossil.slice_count)
    return `${dimX} × ${dimY} × ${dimZ} mm`
  }
  return '--'
}

async function initVTKViews() {
  try {
    const vtkFullScreenRenderWindow = (await import('@kitware/vtk.js/Rendering/Misc/FullScreenRenderWindow')).default
    const vtkVolume = (await import('@kitware/vtk.js/Rendering/Core/Volume')).default
    const vtkVolumeMapper = (await import('@kitware/vtk.js/Rendering/Core/VolumeMapper')).default
    const vtkColorTransferFunction = (await import('@kitware/vtk.js/Rendering/Core/ColorTransferFunction')).default
    const vtkPiecewiseFunction = (await import('@kitware/vtk.js/Common/DataModel/PiecewiseFunction')).default

    const views = viewLayout.value === 'single'
      ? ['main']
      : ['perspective', 'front', 'side', 'top']

    for (const key of views) {
      const container = viewRefs[key]
      if (!container) continue

      const hex = backgroundColor.value.replace('#', '')
      const bg = [
        parseInt(hex.substring(0, 2), 16) / 255,
        parseInt(hex.substring(2, 4), 16) / 255,
        parseInt(hex.substring(4, 6), 16) / 255
      ]

      const fullScreenRenderer = vtkFullScreenRenderWindow.newInstance({
        rootContainer: container,
        background: bg
      })

      const renderer = fullScreenRenderer.getRenderer()
      const renderWindow = fullScreenRenderer.getRenderWindow()
      const interactor = renderWindow.getInteractor()

      const colorTransferFunction = vtkColorTransferFunction.newInstance()
      colorTransferFunction.addRGBPoint(0, 0.0, 0.0, 0.0)
      colorTransferFunction.addRGBPoint(100, 0.3, 0.3, 0.3)
      colorTransferFunction.addRGBPoint(1000, 0.8, 0.7, 0.5)
      colorTransferFunction.addRGBPoint(3000, 1.0, 0.9, 0.7)

      const opacityTransferFunction = vtkPiecewiseFunction.newInstance()
      opacityTransferFunction.addPoint(0, 0.0)
      opacityTransferFunction.addPoint(50, 0.0)
      opacityTransferFunction.addPoint(500, 0.2)
      opacityTransferFunction.addPoint(3000, 0.8)

      const mapper = vtkVolumeMapper.newInstance()
      const volumeActor = vtkVolume.newInstance()
      volumeActor.setMapper(mapper)

      const property = volumeActor.getProperty()
      property.setColor(0, colorTransferFunction)
      property.setScalarOpacity(0, opacityTransferFunction)
      property.setInterpolationTypeToLinear()

      renderer.addVolume(volumeActor)

      viewContexts[key] = {
        renderer,
        renderWindow,
        interactor,
        volumeActor,
        mapper,
        colorTransferFunction,
        opacityTransferFunction
      }

      const viewType = viewLayout.value === 'single' ? singleViewType.value : key
      applyViewPreset(viewType, renderer, renderWindow)

      if (cameraSyncEnabled.value && key !== 'perspective' && key !== 'main') {
        interactor.onAnimation(() => {
          syncCamerasFrom(key)
        })
      }

      renderer.resetCamera()
      renderWindow.render()
    }
  } catch (error) {
    console.error('VTK initialization error:', error)
  }
}

function applyViewPreset(type: string, renderer: any, renderWindow: any) {
  const camera = renderer.getActiveCamera()
  switch (type) {
    case 'front':
      camera.setPosition(0, -1, 0)
      camera.setFocalPoint(0, 0, 0)
      camera.setViewUp(0, 0, 1)
      break
    case 'side':
      camera.setPosition(1, 0, 0)
      camera.setFocalPoint(0, 0, 0)
      camera.setViewUp(0, 0, 1)
      break
    case 'top':
      camera.setPosition(0, 0, 1)
      camera.setFocalPoint(0, 0, 0)
      camera.setViewUp(0, 1, 0)
      break
    case 'perspective':
    default:
      camera.setPosition(1, -1, 0.8)
      camera.setFocalPoint(0, 0, 0)
      camera.setViewUp(0, 0, 1)
  }
  renderer.resetCamera()
  renderWindow?.render()
}

function syncCamerasFrom(sourceKey: string) {
  if (!cameraSyncEnabled.value) return

  const source = viewContexts[sourceKey]
  if (!source) return

  const sourceCamera = source.renderer.getActiveCamera()
  const sourcePos = sourceCamera.getPosition()
  const sourceFocal = sourceCamera.getFocalPoint()
  const sourceViewUp = sourceCamera.getViewUp()

  for (const [key, ctx] of Object.entries(viewContexts)) {
    if (key === sourceKey) continue
    const targetCamera = ctx.renderer.getActiveCamera()
    targetCamera.setPosition(sourcePos)
    targetCamera.setFocalPoint(sourceFocal)
    targetCamera.setViewUp(sourceViewUp)
    ctx.renderWindow.render()
  }
}

function synchronizeCamera(key: string) {
  syncCamerasFrom(key)
  ElMessage.success('视图已同步')
}

function resetSingleCamera(key: string) {
  const ctx = viewContexts[key]
  if (!ctx) return
  const viewType = viewLayout.value === 'single' ? singleViewType.value : key
  applyViewPreset(viewType, ctx.renderer, ctx.renderWindow)
}

function resetCamera() {
  for (const [key, ctx] of Object.entries(viewContexts)) {
    const viewType = viewLayout.value === 'single' ? singleViewType.value : key
    applyViewPreset(viewType, ctx.renderer, ctx.renderWindow)
  }
}

function onLayoutChange() {
  cleanupVTK()
  nextTick(() => {
    initVTKViews()
  })
}

function onSingleViewChange() {
  const ctx = viewContexts['main']
  if (ctx) {
    applyViewPreset(singleViewType.value, ctx.renderer, ctx.renderWindow)
  }
}

function cleanupVTK() {
  for (const key of Object.keys(viewContexts)) {
    const ctx = viewContexts[key]
    if (ctx?.renderWindow) {
      ctx.renderWindow.delete()
    }
    delete viewContexts[key]
  }
  landmarkActors.value = []
  tpsActors.value = []
}

async function updateLandmarkDisplay() {
  const vtkActor = (await import('@kitware/vtk.js/Rendering/Core/Actor')).default
  const vtkSphereSource = (await import('@kitware/vtk.js/Filters/Sources/SphereSource')).default
  const vtkMapper = (await import('@kitware/vtk.js/Rendering/Core/Mapper')).default

  for (const ctx of Object.values(viewContexts)) {
    for (const actor of landmarkActors.value) {
      ctx.renderer.removeActor(actor)
    }
  }
  landmarkActors.value = []

  if (!showLandmarks.value || detectedLandmarks.value.length === 0) {
    for (const ctx of Object.values(viewContexts)) {
      ctx.renderWindow.render()
    }
    return
  }

  const colors = {
    anatomical: [0.9, 0.2, 0.2],
    mathematical: [0.2, 0.9, 0.2],
    surface: [0.2, 0.6, 0.9]
  }

  const radius = landmarkSize.value * 0.5

  for (const landmark of detectedLandmarks.value) {
    const sphere = vtkSphereSource.newInstance({
      center: landmark.position_mm,
      radius,
      thetaResolution: 16,
      phiResolution: 16
    })

    const mapper = vtkMapper.newInstance()
    mapper.setInputConnection(sphere.getOutputPort())

    const actor = vtkActor.newInstance()
    actor.setMapper(mapper)

    const color = colors[landmark.type as keyof typeof colors] || [1, 1, 1]
    actor.getProperty().setColor(color[0], color[1], color[2])

    landmarkActors.value.push(actor)

    for (const ctx of Object.values(viewContexts)) {
      ctx.renderer.addActor(actor)
    }
  }

  for (const ctx of Object.values(viewContexts)) {
    ctx.renderWindow.render()
  }
}

async function updateTPSGridDisplay() {
  const vtkActor = (await import('@kitware/vtk.js/Rendering/Core/Actor')).default
  const vtkGlyph3D = (await import('@kitware/vtk.js/Filters/General/Glyph3D')).default
  const vtkArrowSource = (await import('@kitware/vtk.js/Filters/Sources/ArrowSource')).default
  const vtkPolyData = (await import('@kitware/vtk.js/Common/DataModel/PolyData')).default
  const vtkPoints = (await import('@kitware/vtk.js/Common/Core/Points')).default
  const vtkDataArray = (await import('@kitware/vtk.js/Common/Core/DataArray')).default
  const vtkMapper = (await import('@kitware/vtk.js/Rendering/Core/Mapper')).default
  const vtkLookupTable = (await import('@kitware/vtk.js/Rendering/Core/LookupTable')).default

  for (const ctx of Object.values(viewContexts)) {
    for (const actor of tpsActors.value) {
      ctx.renderer.removeActor(actor)
    }
  }
  tpsActors.value = []

  if (!tpsResult.value || !tpsGridVisible.value) {
    for (const ctx of Object.values(viewContexts)) {
      ctx.renderWindow.render()
    }
    return
  }

  const tps = tpsResult.value
  const gridPoints = tps.grid_points
  const displacements = tps.displacement
  const magnitudes = tps.displacement_magnitude

  const maxMag = tps.max_displacement || 1

  const lut = vtkLookupTable.newInstance()
  lut.setHueRange(0.66, 0.0)
  lut.setNumberOfColors(256)
  lut.setRange(0, maxMag)
  lut.build()

  const points = vtkPoints.newInstance()
  const vectors = vtkDataArray.newInstance({
    numberOfComponents: 3,
    values: new Float32Array(displacements.length * 3)
  })
  const magArray = vtkDataArray.newInstance({
    numberOfComponents: 1,
    values: new Float32Array(magnitudes)
  })

  for (let i = 0; i < gridPoints.length; i++) {
    points.setPoint(i, gridPoints[i])
    const vec = displacements[i]
    vectors.setTuple(i, vec)
    magArray.setTuple(i, magnitudes[i])
  }

  const polyData = vtkPolyData.newInstance()
  polyData.setPoints(points)
  polyData.getPointData().setVectors(vectors)
  polyData.getPointData().setScalars(magArray)

  const arrow = vtkArrowSource.newInstance({
    shaftRadius: 0.05,
    tipRadius: 0.15,
    tipLength: 0.35
  })

  const glyph = vtkGlyph3D.newInstance()
  glyph.setInputData(polyData)
  glyph.setSourceConnection(arrow.getOutputPort())
  glyph.setScaleFactor(2.0)
  glyph.setOrient(true)
  glyph.setScaleModeToScaleByVector()

  const mapper = vtkMapper.newInstance()
  mapper.setInputConnection(glyph.getOutputPort())
  mapper.setLookupTable(lut)
  mapper.setColorModeToMapScalars()
  mapper.setScalarVisibility(true)

  const actor = vtkActor.newInstance()
  actor.setMapper(mapper)

  tpsActors.value.push(actor)

  for (const ctx of Object.values(viewContexts)) {
    ctx.renderer.addActor(actor)
    ctx.renderWindow.render()
  }
}

async function loadFossilData(fossil: Fossil) {
  try {
    if (fossil.data_type === 'dicom') {
      await vtkApi.loadDicom(fossil.data_path)
    } else {
      ElMessage.info('TIFF 数据需要从"数据导入"页面重新加载以启用3D重建功能')
    }

    const histogram = await vtkApi.getHistogram(256)
    histogramMin.value = Math.floor(histogram.min_value)
    histogramMax.value = Math.ceil(histogram.max_value)
    thresholdMin.value = Math.floor(histogram.mean_value * 0.5)
    thresholdMax.value = Math.ceil(histogram.max_value * 0.8)

    sliceIndex.value = Math.floor(maxSliceIndex.value / 2)
    await updateSlice()
    drawHistogram()

    ElMessage.success(`已加载: ${fossil.name}`)
  } catch (error) {
    console.error('Load fossil data error:', error)
    ElMessage.error('加载化石数据失败，请确认后端服务运行正常')
  }
}

function onFossilChange() {
  if (currentFossil.value) {
    meshInfo.value = null
    detectedLandmarks.value = []
    loadFossilData(currentFossil.value)
  }
}

async function updateSlice() {
  if (!currentFossil.value) return
  try {
    const result = await vtkApi.getSlice(activeSliceAxis.value, sliceIndex.value)
    sliceImage.value = result.image
  } catch (error) {
    console.error('Update slice error:', error)
  }
}

watch(activeSliceAxis, () => {
  sliceIndex.value = Math.floor(maxSliceIndex.value / 2)
  updateSlice()
})

function drawHistogram() {
  if (!histogramCanvas.value) return
  const canvas = histogramCanvas.value
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  const width = canvas.width
  const height = canvas.height
  const padding = 20

  ctx.clearRect(0, 0, width, height)
  ctx.fillStyle = '#e2e8f0'
  ctx.fillRect(padding, padding, width - 2 * padding, height - 2 * padding)
}

async function previewSegmentation() {
  if (!currentFossil.value) return
  try {
    const result = await vtkApi.thresholdSegmentation(thresholdMin.value, thresholdMax.value)
    segmentPreview.value = result.preview
    segmentVoxelCount.value = result.voxel_count
  } catch (error) {
    console.error('Preview segmentation error:', error)
  }
}

async function startReconstruction() {
  if (!currentFossil.value) return

  if (segmentVoxelCount.value > MAX_VOXELS_ERROR) {
    ElMessage.error(
      `体素数量过大 (${segmentVoxelCount.value.toLocaleString()})，请提高下限阈值或降低上限阈值`
    )
    return
  }

  if (segmentVoxelCount.value > MAX_VOXELS_WARNING) {
    try {
      await ElMessageBox.confirm(
        `当前阈值范围内体素数量为 ${segmentVoxelCount.value.toLocaleString()}，` +
        `可能导致内存占用过大。是否仍然继续？`,
        '内存警告',
        { type: 'warning' }
      )
    } catch {
      return
    }
  }

  reconstructLoading.value = true
  try {
    const result = await vtkApi.surfaceReconstruction(
      thresholdMin.value, thresholdMax.value,
      smoothIterations.value, targetReduction.value
    )

    if (result.success) {
      meshInfo.value = result.mesh
      ElMessage.success('表面重建完成！')
      showSegmentDialog.value = false
    }
  } catch (error: any) {
    console.error('Reconstruction error:', error)
    const msg = error?.response?.data?.error || '表面重建失败'
    ElMessage.error(msg)
  } finally {
    reconstructLoading.value = false
  }
}

function onSegmentDialogClose() {
  segmentPreview.value = ''
  segmentVoxelCount.value = 0
}

async function runLandmarkDetection() {
  if (!currentFossil.value) return

  landmarkLoading.value = true
  try {
    const result = await vtkApi.detectLandmarks(boneType.value, landmarkThreshold.value)
    if (result.success) {
      detectedLandmarks.value = result.landmarks
      ElMessage.success(`成功识别 ${result.count} 个 Landmark`)
      await updateLandmarkDisplay()
    }
  } catch (error: any) {
    console.error('Landmark detection error:', error)
    ElMessage.error(error?.response?.data?.error || 'Landmark 识别失败')
  } finally {
    landmarkLoading.value = false
  }
}

async function removeLandmark(index: number) {
  detectedLandmarks.value.splice(index, 1)
  await updateLandmarkDisplay()
}

async function runGmAnalysis() {
  if (detectedLandmarks.value.length < 3) {
    ElMessage.warning('至少需要 3 个 Landmark 才能进行 GM 分析')
    return
  }

  gmLoading.value = true
  try {
    const coords = detectedLandmarks.value.map(lm => lm.position_mm)

    if (gmActiveTab.value === 'procrustes') {
      if (gmConfigurations.value.length === 0) {
        gmConfigurations.value = [coords]
        ElMessage.info('已保存当前构型为参考，请加载另一组数据进行比较')
      } else {
        gmConfigurations.value.push(coords)
        const allConfigs = [...gmConfigurations.value, coords]
        const result = await vtkApi.runProcrustes(allConfigs)
        if (result.success) {
          procrustesResult.value = result.result
          ElMessage.success('Procrustes 叠加完成')
        }
      }
    } else if (gmActiveTab.value === 'tps') {
      if (gmConfigurations.value.length > 0 && tpsTargetConfig.value < gmConfigurations.value.length) {
        const target = gmConfigurations.value[tpsTargetConfig.value]
        const resolution = [tpsGridResolution.value, tpsGridResolution.value, tpsGridResolution.value]
        const result = await vtkApi.computeTPS(coords, target, resolution, tpsSmoothing.value)
        if (result.success) {
          tpsResult.value = result.deformation
          ElMessage.success('TPS 变形计算完成')
          await updateTPSGridDisplay()
        }
      } else {
        ElMessage.warning('请先保存一组目标构型')
      }
    } else if (gmActiveTab.value === 'variation') {
      if (gmConfigurations.value.length >= 2) {
        const allConfigs = [...gmConfigurations.value, coords]
        const result = await vtkApi.analyzeShapeVariation(allConfigs)
        if (result.success) {
          shapeVariationResult.value = result.analysis
          ElMessage.success('形状变异分析完成')
        }
      } else {
        ElMessage.warning('需要至少 2 组构型（先保存其他构型）')
      }
    }
  } catch (error: any) {
    console.error('GM analysis error:', error)
    ElMessage.error(error?.response?.data?.error || 'GM 分析失败')
  } finally {
    gmLoading.value = false
  }
}

async function exportMesh() {
  if (!meshInfo.value) return
  showExportDialog.value = true
}

async function doExport() {
  try {
    const blob = await vtkApi.downloadMesh(exportFormat.value)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${exportFileName.value}.${exportFormat.value}`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
    ElMessage.success('模型导出成功')
    showExportDialog.value = false
  } catch (error) {
    console.error('Export error:', error)
    ElMessage.error('导出失败')
  }
}

function goToImport() {
  router.push('/import')
}

watch(backgroundColor, (color) => {
  const hex = color.replace('#', '')
  const r = parseInt(hex.substring(0, 2), 16) / 255
  const g = parseInt(hex.substring(2, 4), 16) / 255
  const b = parseInt(hex.substring(4, 6), 16) / 255
  for (const ctx of Object.values(viewContexts)) {
    ctx.renderer.setBackground(r, g, b)
    ctx.renderWindow.render()
  }
})

watch(showLandmarks, () => {
  updateLandmarkDisplay()
})

onMounted(async () => {
  await store.loadFossils()
  await nextTick()
  await initVTKViews()

  if (store.currentFossil) {
    selectedFossilId.value = store.currentFossil.id
    await loadFossilData(store.currentFossil)
  } else if (store.fossils.length > 0) {
    selectedFossilId.value = store.fossils[0].id
    await loadFossilData(store.fossils[0])
  }
})

onUnmounted(() => {
  cleanupVTK()
})
</script>

<style scoped>
.viewer-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f7fafc;
}

.viewer-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 16px;
  background: white;
  border-bottom: 1px solid #e2e8f0;
  flex-wrap: wrap;
  gap: 10px;
}

.toolbar-left, .toolbar-center, .toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.viewer-content {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr;
  position: relative;
  background: #1a202c;
}

.viewer-content.quad-view {
  grid-template-columns: 1fr 1fr;
  grid-template-rows: 1fr 1fr;
  gap: 2px;
}

.viewer-pane {
  position: relative;
  background: #1a202c;
  overflow: hidden;
}

.viewer-pane.single-pane {
  height: 100%;
}

.pane-header {
  position: absolute;
  top: 8px;
  left: 8px;
  right: 8px;
  z-index: 10;
  display: flex;
  justify-content: space-between;
  align-items: center;
  pointer-events: none;
}

.pane-title {
  color: white;
  font-size: 12px;
  font-weight: 600;
  background: rgba(0, 0, 0, 0.6);
  padding: 4px 10px;
  border-radius: 4px;
  pointer-events: none;
}

.pane-header .el-button-group {
  pointer-events: auto;
}

.vtk-container {
  width: 100%;
  height: 100%;
}

.viewer-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(26, 32, 44, 0.95);
  z-index: 20;
}

.viewer-sidebar {
  width: 340px;
  background: white;
  border-left: 1px solid #e2e8f0;
  overflow-y: auto;
  padding: 12px;
}

.coord-text {
  font-family: 'Consolas', monospace;
  font-size: 11px;
  color: #4a5568;
}

.slice-viewer {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.slice-display {
  background: #1a202c;
  padding: 8px;
  border-radius: 4px;
  text-align: center;
}

.slice-display img {
  max-width: 100%;
  max-height: 200px;
}

.segment-dialog, .landmark-dialog, .gm-dialog {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.histogram-canvas {
  max-width: 100%;
  background: #f7fafc;
  border-radius: 4px;
}

.threshold-range {
  margin-top: 8px;
  font-size: 13px;
  color: #4a5568;
}

.preview-section {
  text-align: center;
  padding-top: 16px;
  border-top: 1px solid #e2e8f0;
}

.preview-section h4 {
  margin: 0 0 8px 0;
  font-size: 14px;
  color: #2d3748;
}

.preview-section img {
  max-width: 100%;
  max-height: 150px;
  border-radius: 4px;
}

.voxel-count {
  margin: 8px 0 0 0;
  font-size: 12px;
  color: #718096;
}

.result-display h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #2d3748;
}
</style>
