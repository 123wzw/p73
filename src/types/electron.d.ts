export interface ElectronAPI {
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

declare global {
  interface Window {
    electronAPI: ElectronAPI
  }
}

export {}
