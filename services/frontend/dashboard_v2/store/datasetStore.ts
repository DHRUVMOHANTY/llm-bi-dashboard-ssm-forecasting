import { create } from 'zustand'
import type { Dataset } from '@/shared/schema_types'

interface DatasetState {
  selectedDataset: Dataset | null
  uploadProgress: number
  setSelectedDataset: (dataset: Dataset | null) => void
  setUploadProgress: (progress: number) => void
}

export const useDatasetStore = create<DatasetState>((set) => ({
  selectedDataset: null,
  uploadProgress: 0,
  setSelectedDataset: (dataset) => set({ selectedDataset: dataset }),
  setUploadProgress: (progress) => set({ uploadProgress: progress }),
}))
