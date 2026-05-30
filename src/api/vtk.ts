import axios from 'axios'

const api = axios.create({
  baseURL: 'http://127.0.0.1:8765/api',
  timeout: 300000
})

export interface VolumeMetadata {
  dimensions: number[]
  spacing: number[]
  origin: number[]
  data_type: string
  slice_count: number
  voxel_spacing_x: number
  voxel_spacing_y: number
  voxel_spacing_z: number
}

export interface HistogramData {
  histogram: number[]
  bin_edges: number[]
  min_value: number
  max_value: number
  mean_value: number
  std_value: number
}

export interface SliceData {
  image: string
  min_value: number
  max_value: number
  shape: number[]
}

export interface MeshInfo {
  vertex_count: number
  face_count: number
  volume: number
  surface_area: number
}

export const vtkApi = {
  async healthCheck(): Promise<{ status: string; vtk_version: string }> {
    const response = await api.get('/health')
    return response.data
  },

  async loadDicom(directory: string): Promise<{ success: boolean; metadata: VolumeMetadata }> {
    const response = await api.post('/load/dicom', { directory })
    return response.data
  },

  async loadTiff(files: string[]): Promise<{ success: boolean; metadata: VolumeMetadata }> {
    const response = await api.post('/load/tiff', { files })
    return response.data
  },

  async getVolumeMetadata(): Promise<VolumeMetadata> {
    const response = await api.get('/volume/metadata')
    return response.data
  },

  async getSlice(axis: 'x' | 'y' | 'z', index: number): Promise<SliceData> {
    const response = await api.get('/volume/slice', {
      params: { axis, index }
    })
    return response.data
  },

  async getHistogram(bins: number = 256): Promise<HistogramData> {
    const response = await api.get('/volume/histogram', {
      params: { bins }
    })
    return response.data
  },

  async thresholdSegmentation(
    thresholdMin: number,
    thresholdMax: number
  ): Promise<{ success: boolean; voxel_count: number; preview: string }> {
    const response = await api.post('/segmentation/threshold', {
      threshold_min: thresholdMin,
      threshold_max: thresholdMax
    })
    return response.data
  },

  async surfaceReconstruction(
    thresholdMin: number,
    thresholdMax: number,
    smoothIterations: number = 20,
    targetReduction: number = 0.5
  ): Promise<{ success: boolean; mesh: MeshInfo }> {
    const response = await api.post('/reconstruction/surface', {
      threshold_min: thresholdMin,
      threshold_max: thresholdMax,
      smooth_iterations: smoothIterations,
      target_reduction: targetReduction
    })
    return response.data
  },

  async downloadMesh(format: 'stl' | 'obj' | 'ply' = 'stl'): Promise<Blob> {
    const response = await api.get('/mesh/download', {
      params: { format },
      responseType: 'blob'
    })
    return response.data
  },

  async measureDistance(point1: number[], point2: number[]): Promise<{ distance: number; unit: string }> {
    const response = await api.post('/measurement/distance', {
      point1,
      point2
    })
    return response.data
  },

  async measureAngle(
    point1: number[],
    vertex: number[],
    point2: number[]
  ): Promise<{ angle: number; unit: string }> {
    const response = await api.post('/measurement/angle', {
      point1,
      vertex,
      point2
    })
    return response.data
  },

  async detectLandmarks(
    boneType: string = 'femur',
    threshold: number = 100
  ): Promise<{ success: boolean; landmarks: Landmark[]; count: number }> {
    const response = await api.post('/landmarks/detect', {
      bone_type: boneType,
      threshold
    })
    return response.data
  },

  async saveLandmarks(
    fossilId: number,
    landmarks: Landmark[]
  ): Promise<{ success: boolean; count: number }> {
    const response = await api.post('/landmarks/save', {
      fossil_id: fossilId,
      landmarks
    })
    return response.data
  },

  async runProcrustes(
    configurations: number[][][]
  ): Promise<{
    success: boolean
    aligned_configurations: number[][][]
    consensus_shape: number[][]
    result: { n_iterations: number; converged: boolean }
  }> {
    const response = await api.post('/gm/procrustes', {
      configurations
    })
    return response.data
  },

  async computeTPS(
    sourcePoints: number[][],
    targetPoints: number[][],
    gridResolution: number[] = [8, 8, 8],
    smoothing: number = 1.0
  ): Promise<{ success: boolean; deformation: TPSResult }> {
    const response = await api.post('/gm/tps', {
      source_points: sourcePoints,
      target_points: targetPoints,
      grid_resolution: gridResolution,
      smoothing
    })
    return response.data
  },

  async analyzeShapeVariation(
    configurations: number[][][]
  ): Promise<{ success: boolean; analysis: ShapeVariationResult }> {
    const response = await api.post('/gm/shape_variation', {
      configurations
    })
    return response.data
  },

  async computeCentroidSize(
    coordinates: number[][]
  ): Promise<{ success: boolean; centroid_size: number }> {
    const response = await api.post('/gm/centroid_size', {
      coordinates
    })
    return response.data
  },

  async computeInterlandmarkDistances(
    coordinates: number[][]
  ): Promise<{
    success: boolean
    distances: { pairs: { i: number; j: number; distance: number }[]; mean_distance: number }
  }> {
    const response = await api.post('/gm/interlandmark_distances', {
      coordinates
    })
    return response.data
  }
}

export interface Landmark {
  name: string
  label: string
  position: number[]
  position_mm: number[]
  type: 'anatomical' | 'mathematical' | 'surface'
  confidence: number
}

export interface TPSResult {
  grid_points: number[][]
  deformed_points: number[][]
  displacement: number[][]
  displacement_magnitude: number[]
  displacement_grid: number[]
  grid_resolution: number[]
  bounds: { min: number[]; max: number[] }
  max_displacement: number
  mean_displacement: number
}

export interface ShapeVariationResult {
  procrustes: { n_iterations: number; converged: boolean }
  consensus_shape: number[][]
  aligned_configurations: number[][][]
  pca: {
    eigenvalues: number[]
    eigenvectors: number[][]
    explained_variance: number[]
    cumulative_variance: number[]
  }
  n_landmarks: number
  n_dimensions: number
}

export default vtkApi
