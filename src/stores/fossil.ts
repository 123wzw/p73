import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export interface Fossil {
  id: number
  name: string
  species?: string
  age?: string
  location?: string
  description?: string
  data_path: string
  data_type: 'dicom' | 'tiff'
  slice_count?: number
  voxel_spacing_x?: number
  voxel_spacing_y?: number
  voxel_spacing_z?: number
  created_at: string
  updated_at: string
}

export interface Measurement {
  id: number
  fossil_id: number
  reconstruction_id?: number
  type: 'length' | 'angle' | 'area' | 'volume'
  name: string
  value: number
  unit: string
  points?: string
  notes?: string
  created_at: string
}

export interface Reconstruction {
  id: number
  fossil_id: number
  name: string
  method: string
  threshold_min?: number
  threshold_max?: number
  mesh_path?: string
  volume?: number
  surface_area?: number
  created_at: string
}

export const useFossilStore = defineStore('fossil', () => {
  const fossils = ref<Fossil[]>([])
  const measurements = ref<Measurement[]>([])
  const reconstructions = ref<Reconstruction[]>([])
  const currentFossil = ref<Fossil | null>(null)
  const loading = ref(false)

  const totalFossils = computed(() => fossils.value.length)
  const totalMeasurements = computed(() => measurements.value.length)
  const totalReconstructions = computed(() => reconstructions.value.length)

  async function loadFossils() {
    loading.value = true
    try {
      fossils.value = await window.electronAPI.db.fossil.list()
    } finally {
      loading.value = false
    }
  }

  async function loadMeasurements(fossilId?: number) {
    loading.value = true
    try {
      measurements.value = await window.electronAPI.db.measurement.list(fossilId)
    } finally {
      loading.value = false
    }
  }

  async function loadReconstructions(fossilId?: number) {
    loading.value = true
    try {
      reconstructions.value = await window.electronAPI.db.reconstruction.list(fossilId)
    } finally {
      loading.value = false
    }
  }

  async function createFossil(data: Partial<Fossil>) {
    const id = await window.electronAPI.db.fossil.create(data)
    if (id) {
      await loadFossils()
      return id
    }
    return null
  }

  async function deleteFossil(id: number) {
    const result = await window.electronAPI.db.fossil.delete(id)
    if (result > 0) {
      fossils.value = fossils.value.filter(f => f.id !== id)
      if (currentFossil.value?.id === id) {
        currentFossil.value = null
      }
    }
    return result
  }

  async function createMeasurement(data: Partial<Measurement>) {
    const id = await window.electronAPI.db.measurement.create(data)
    if (id) {
      await loadMeasurements(data.fossil_id)
      return id
    }
    return null
  }

  async function deleteMeasurement(id: number) {
    const result = await window.electronAPI.db.measurement.delete(id)
    if (result > 0) {
      measurements.value = measurements.value.filter(m => m.id !== id)
    }
    return result
  }

  async function createReconstruction(data: Partial<Reconstruction>) {
    const id = await window.electronAPI.db.reconstruction.create(data)
    if (id) {
      await loadReconstructions(data.fossil_id)
      return id
    }
    return null
  }

  function setCurrentFossil(fossil: Fossil | null) {
    currentFossil.value = fossil
  }

  return {
    fossils,
    measurements,
    reconstructions,
    currentFossil,
    loading,
    totalFossils,
    totalMeasurements,
    totalReconstructions,
    loadFossils,
    loadMeasurements,
    loadReconstructions,
    createFossil,
    deleteFossil,
    createMeasurement,
    deleteMeasurement,
    createReconstruction,
    setCurrentFossil
  }
})
