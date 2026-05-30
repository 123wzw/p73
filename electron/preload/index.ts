import { contextBridge, ipcRenderer } from 'electron'

contextBridge.exposeInMainWorld('electronAPI', {
  selectDirectory: () => ipcRenderer.invoke('select-directory'),
  selectFiles: (filters: Electron.FileFilter[]) => ipcRenderer.invoke('select-files', filters),
  saveFile: (filters: Electron.FileFilter[], defaultPath?: string) => ipcRenderer.invoke('save-file', filters, defaultPath),
  
  db: {
    fossil: {
      list: () => ipcRenderer.invoke('db:fossil:list'),
      get: (id: number) => ipcRenderer.invoke('db:fossil:get', id),
      create: (data: any) => ipcRenderer.invoke('db:fossil:create', data),
      update: (id: number, data: any) => ipcRenderer.invoke('db:fossil:update', id, data),
      delete: (id: number) => ipcRenderer.invoke('db:fossil:delete', id)
    },
    measurement: {
      list: (fossilId?: number) => ipcRenderer.invoke('db:measurement:list', fossilId),
      create: (data: any) => ipcRenderer.invoke('db:measurement:create', data),
      delete: (id: number) => ipcRenderer.invoke('db:measurement:delete', id)
    },
    reconstruction: {
      list: (fossilId?: number) => ipcRenderer.invoke('db:reconstruction:list', fossilId),
      create: (data: any) => ipcRenderer.invoke('db:reconstruction:create', data)
    },
    landmark: {
      list: (fossilId?: number) => ipcRenderer.invoke('db:landmark:list', fossilId),
      create: (data: any) => ipcRenderer.invoke('db:landmark:create', data),
      update: (id: number, data: any) => ipcRenderer.invoke('db:landmark:update', id, data),
      delete: (id: number) => ipcRenderer.invoke('db:landmark:delete', id),
      clear: (fossilId: number) => ipcRenderer.invoke('db:landmark:clear', fossilId)
    },
    gmAnalysis: {
      list: (fossilId?: number) => ipcRenderer.invoke('db:gm_analysis:list', fossilId),
      create: (data: any) => ipcRenderer.invoke('db:gm_analysis:create', data),
      delete: (id: number) => ipcRenderer.invoke('db:gm_analysis:delete', id)
    }
  }
})

declare global {
  interface Window {
    electronAPI: {
      selectDirectory: () => Promise<string | null>
      selectFiles: (filters: Electron.FileFilter[]) => Promise<string[] | null>
      saveFile: (filters: Electron.FileFilter[], defaultPath?: string) => Promise<string | null>
      db: {
        fossil: {
          list: () => Promise<any[]>
          get: (id: number) => Promise<any>
          create: (data: any) => Promise<number | null>
          update: (id: number, data: any) => Promise<number>
          delete: (id: number) => Promise<number>
        }
        measurement: {
          list: (fossilId?: number) => Promise<any[]>
          create: (data: any) => Promise<number | null>
          delete: (id: number) => Promise<number>
        }
        reconstruction: {
          list: (fossilId?: number) => Promise<any[]>
          create: (data: any) => Promise<number | null>
        }
        landmark: {
          list: (fossilId?: number) => Promise<any[]>
          create: (data: any) => Promise<number | null>
          update: (id: number, data: any) => Promise<number>
          delete: (id: number) => Promise<number>
          clear: (fossilId: number) => Promise<number>
        }
        gmAnalysis: {
          list: (fossilId?: number) => Promise<any[]>
          create: (data: any) => Promise<number | null>
          delete: (id: number) => Promise<number>
        }
      }
    }
  }
}
