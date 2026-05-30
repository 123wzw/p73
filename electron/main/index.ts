import { app, BrowserWindow, ipcMain, dialog, shell } from 'electron'
import { join } from 'path'
import { PythonShell } from 'python-shell'
import Database from 'better-sqlite3'
import type { IpcMainInvokeEvent } from 'electron'

let mainWindow: BrowserWindow | null = null
let pythonProcess: PythonShell | null = null
let db: Database.Database | null = null

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 1200,
    minHeight: 768,
    show: false,
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: false
    }
  })

  mainWindow.on('ready-to-show', () => {
    mainWindow?.show()
  })

  mainWindow.webContents.setWindowOpenHandler((details) => {
    shell.openExternal(details.url)
    return { action: 'deny' }
  })

  if (process.env.VITE_DEV_SERVER_URL) {
    mainWindow.loadURL(process.env.VITE_DEV_SERVER_URL)
    mainWindow.webContents.openDevTools()
  } else {
    mainWindow.loadFile(join(__dirname, '../dist/index.html'))
  }
}

function initDatabase() {
  const dbPath = app.getPath('userData')
  db = new Database(join(dbPath, 'fossil_data.db'))
  db.pragma('journal_mode = WAL')

  db.exec(`
    CREATE TABLE IF NOT EXISTS fossils (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      species TEXT,
      age TEXT,
      location TEXT,
      description TEXT,
      data_path TEXT NOT NULL,
      data_type TEXT NOT NULL,
      slice_count INTEGER,
      voxel_spacing_x REAL,
      voxel_spacing_y REAL,
      voxel_spacing_z REAL,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS reconstructions (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      fossil_id INTEGER NOT NULL,
      name TEXT NOT NULL,
      method TEXT NOT NULL,
      threshold_min INTEGER,
      threshold_max INTEGER,
      mesh_path TEXT,
      volume REAL,
      surface_area REAL,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (fossil_id) REFERENCES fossils(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS measurements (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      fossil_id INTEGER NOT NULL,
      reconstruction_id INTEGER,
      type TEXT NOT NULL,
      name TEXT NOT NULL,
      value REAL NOT NULL,
      unit TEXT DEFAULT 'mm',
      points TEXT,
      notes TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (fossil_id) REFERENCES fossils(id) ON DELETE CASCADE,
      FOREIGN KEY (reconstruction_id) REFERENCES reconstructions(id) ON DELETE SET NULL
    );

    CREATE INDEX IF NOT EXISTS idx_fossils_name ON fossils(name);
    CREATE INDEX IF NOT EXISTS idx_measurements_fossil ON measurements(fossil_id);

    CREATE TABLE IF NOT EXISTS landmarks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      fossil_id INTEGER NOT NULL,
      reconstruction_id INTEGER,
      name TEXT NOT NULL,
      label TEXT NOT NULL,
      position TEXT NOT NULL,
      position_mm TEXT NOT NULL,
      type TEXT NOT NULL,
      confidence REAL DEFAULT 0.0,
      is_manual INTEGER DEFAULT 0,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (fossil_id) REFERENCES fossils(id) ON DELETE CASCADE,
      FOREIGN KEY (reconstruction_id) REFERENCES reconstructions(id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS gm_analyses (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      fossil_id INTEGER NOT NULL,
      name TEXT NOT NULL,
      analysis_type TEXT NOT NULL,
      source_landmarks TEXT,
      target_landmarks TEXT,
      result_data TEXT,
      notes TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY (fossil_id) REFERENCES fossils(id) ON DELETE CASCADE
    );

    CREATE INDEX IF NOT EXISTS idx_landmarks_fossil ON landmarks(fossil_id);
    CREATE INDEX IF NOT EXISTS idx_gm_analyses_fossil ON gm_analyses(fossil_id);
  `)
}

function startPythonBackend() {
  const pythonPath = process.env.NODE_ENV === 'development'
    ? 'python'
    : join(process.resourcesPath, 'python', process.platform === 'win32' ? 'python.exe' : 'python')

  const scriptPath = process.env.NODE_ENV === 'development'
    ? join(__dirname, '../../python/server.py')
    : join(process.resourcesPath, 'python', 'server.py')

  pythonProcess = new PythonShell(scriptPath, {
    pythonPath,
    args: ['--port', '8765']
  })

  pythonProcess.on('message', (message) => {
    console.log('Python:', message)
  })

  pythonProcess.on('error', (error) => {
    console.error('Python error:', error)
  })
}

app.whenReady().then(() => {
  initDatabase()
  startPythonBackend()
  createWindow()

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
    }
  })
})

app.on('window-all-closed', () => {
  if (pythonProcess) {
    pythonProcess.end()
  }
  if (db) {
    db.close()
  }
  if (process.platform !== 'darwin') {
    app.quit()
  }
})

ipcMain.handle('select-directory', async () => {
  const result = await dialog.showOpenDialog(mainWindow!, {
    properties: ['openDirectory']
  })
  return result.canceled ? null : result.filePaths[0]
})

ipcMain.handle('select-files', async (_: IpcMainInvokeEvent, filters: Electron.FileFilter[]) => {
  const result = await dialog.showOpenDialog(mainWindow!, {
    properties: ['openFile', 'multiSelections'],
    filters
  })
  return result.canceled ? null : result.filePaths
})

ipcMain.handle('save-file', async (_: IpcMainInvokeEvent, filters: Electron.FileFilter[], defaultPath?: string) => {
  const result = await dialog.showSaveDialog(mainWindow!, {
    filters,
    defaultPath
  })
  return result.canceled ? null : result.filePath
})

ipcMain.handle('db:fossil:list', () => {
  return db?.prepare('SELECT * FROM fossils ORDER BY created_at DESC').all() || []
})

ipcMain.handle('db:fossil:get', (_: IpcMainInvokeEvent, id: number) => {
  return db?.prepare('SELECT * FROM fossils WHERE id = ?').get(id) || null
})

ipcMain.handle('db:fossil:create', (_: IpcMainInvokeEvent, data: any) => {
  const stmt = db?.prepare(`
    INSERT INTO fossils (name, species, age, location, description, data_path, data_type, slice_count, voxel_spacing_x, voxel_spacing_y, voxel_spacing_z)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const result = stmt?.run(
    data.name, data.species, data.age, data.location, data.description,
    data.data_path, data.data_type, data.slice_count,
    data.voxel_spacing_x, data.voxel_spacing_y, data.voxel_spacing_z
  )
  return result?.lastInsertRowid || null
})

ipcMain.handle('db:fossil:update', (_: IpcMainInvokeEvent, id: number, data: any) => {
  const stmt = db?.prepare(`
    UPDATE fossils SET name=?, species=?, age=?, location=?, description=?, updated_at=CURRENT_TIMESTAMP
    WHERE id=?
  `)
  const result = stmt?.run(data.name, data.species, data.age, data.location, data.description, id)
  return result?.changes || 0
})

ipcMain.handle('db:fossil:delete', (_: IpcMainInvokeEvent, id: number) => {
  const result = db?.prepare('DELETE FROM fossils WHERE id = ?').run(id)
  return result?.changes || 0
})

ipcMain.handle('db:measurement:list', (_: IpcMainInvokeEvent, fossilId?: number) => {
  if (fossilId) {
    return db?.prepare('SELECT * FROM measurements WHERE fossil_id = ? ORDER BY created_at DESC').all(fossilId) || []
  }
  return db?.prepare('SELECT * FROM measurements ORDER BY created_at DESC').all() || []
})

ipcMain.handle('db:measurement:create', (_: IpcMainInvokeEvent, data: any) => {
  const stmt = db?.prepare(`
    INSERT INTO measurements (fossil_id, reconstruction_id, type, name, value, unit, points, notes)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const result = stmt?.run(
    data.fossil_id, data.reconstruction_id, data.type, data.name,
    data.value, data.unit, data.points, data.notes
  )
  return result?.lastInsertRowid || null
})

ipcMain.handle('db:measurement:delete', (_: IpcMainInvokeEvent, id: number) => {
  const result = db?.prepare('DELETE FROM measurements WHERE id = ?').run(id)
  return result?.changes || 0
})

ipcMain.handle('db:landmark:list', (_: IpcMainInvokeEvent, fossilId?: number) => {
  if (fossilId) {
    return db?.prepare('SELECT * FROM landmarks WHERE fossil_id = ? ORDER BY name').all(fossilId) || []
  }
  return db?.prepare('SELECT * FROM landmarks ORDER BY name').all() || []
})

ipcMain.handle('db:landmark:create', (_: IpcMainInvokeEvent, data: any) => {
  const stmt = db?.prepare(`
    INSERT INTO landmarks (fossil_id, reconstruction_id, name, label, position, position_mm, type, confidence, is_manual)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const result = stmt?.run(
    data.fossil_id, data.reconstruction_id, data.name, data.label,
    data.position, data.position_mm, data.type, data.confidence, data.is_manual
  )
  return result?.lastInsertRowid || null
})

ipcMain.handle('db:landmark:update', (_: IpcMainInvokeEvent, id: number, data: any) => {
  const stmt = db?.prepare(`
    UPDATE landmarks SET position = ?, position_mm = ?, is_manual = ? WHERE id = ?
  `)
  const result = stmt?.run(data.position, data.position_mm, data.is_manual, id)
  return result?.changes || 0
})

ipcMain.handle('db:landmark:delete', (_: IpcMainInvokeEvent, id: number) => {
  const result = db?.prepare('DELETE FROM landmarks WHERE id = ?').run(id)
  return result?.changes || 0
})

ipcMain.handle('db:landmark:clear', (_: IpcMainInvokeEvent, fossilId: number) => {
  const result = db?.prepare('DELETE FROM landmarks WHERE fossil_id = ?').run(fossilId)
  return result?.changes || 0
})

ipcMain.handle('db:gm_analysis:list', (_: IpcMainInvokeEvent, fossilId?: number) => {
  if (fossilId) {
    return db?.prepare('SELECT * FROM gm_analyses WHERE fossil_id = ? ORDER BY created_at DESC').all(fossilId) || []
  }
  return db?.prepare('SELECT * FROM gm_analyses ORDER BY created_at DESC').all() || []
})

ipcMain.handle('db:gm_analysis:create', (_: IpcMainInvokeEvent, data: any) => {
  const stmt = db?.prepare(`
    INSERT INTO gm_analyses (fossil_id, name, analysis_type, source_landmarks, target_landmarks, result_data, notes)
    VALUES (?, ?, ?, ?, ?, ?, ?)
  `)
  const result = stmt?.run(
    data.fossil_id, data.name, data.analysis_type,
    data.source_landmarks, data.target_landmarks, data.result_data, data.notes
  )
  return result?.lastInsertRowid || null
})

ipcMain.handle('db:gm_analysis:delete', (_: IpcMainInvokeEvent, id: number) => {
  const result = db?.prepare('DELETE FROM gm_analyses WHERE id = ?').run(id)
  return result?.changes || 0
})

ipcMain.handle('db:reconstruction:list', (_: IpcMainInvokeEvent, fossilId?: number) => {
  if (fossilId) {
    return db?.prepare('SELECT * FROM reconstructions WHERE fossil_id = ? ORDER BY created_at DESC').all(fossilId) || []
  }
  return db?.prepare('SELECT * FROM reconstructions ORDER BY created_at DESC').all() || []
})

ipcMain.handle('db:reconstruction:create', (_: IpcMainInvokeEvent, data: any) => {
  const stmt = db?.prepare(`
    INSERT INTO reconstructions (fossil_id, name, method, threshold_min, threshold_max, mesh_path, volume, surface_area)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
  `)
  const result = stmt?.run(
    data.fossil_id, data.name, data.method, data.threshold_min, data.threshold_max,
    data.mesh_path, data.volume, data.surface_area
  )
  return result?.lastInsertRowid || null
})
