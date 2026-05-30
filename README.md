# FossilCT Reconstructor - 古生物化石CT三维重建软件

## 项目简介

FossilCT Reconstructor 是一款专业的古生物化石CT扫描数据三维重建与形态测量软件，基于 Electron + Vue3 + VTK 技术栈开发，支持 Windows 和 macOS 跨平台运行。

## 功能特性

### 🦴 数据导入
- 支持 DICOM 医疗影像序列导入
- 支持 TIFF 图像堆栈导入
- 自动解析体素间距和元数据
- 实时切片预览和直方图分析

### 🧊 三维重建
- 基于 VTK 的体渲染可视化
- 阈值分割提取骨骼结构
- Marching Cubes 表面重建
- 网格平滑与简化
- 导出 STL/OBJ/PLY 格式

### 📏 形态测量
- 两点距离测量
- 三点角度测量
- 面积和体积计算
- 测量记录管理

### 📊 统计分析
- 按测量类型分类统计
- 平均值、标准差、极值计算
- Z-Score 标准化分析
- 数据可视化图表
- CSV 格式导出

### 💾 数据管理
- SQLite 本地数据库存储
- 化石标本元数据管理
- 测量结果持久化存储

## 技术架构

```
┌─────────────────────────────────────────────────┐
│                  Electron 主进程                │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │
│  │ 窗口管理 │  │ IPC 通信 │  │ SQLite 数据库 │  │
│  └──────────┘  └──────────┘  └──────────────┘  │
└───────────────────────┬─────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────┐
│                  渲染进程 (Vue3)                │
│  ┌─────────┐  ┌──────────┐  ┌────────────────┐ │
│  │ 界面UI  │  │ 状态管理 │  │ VTK.js 3D渲染  │ │
│  └─────────┘  └──────────┘  └────────────────┘ │
└───────────────────────┬─────────────────────────┘
                        │ HTTP API
┌───────────────────────▼─────────────────────────┐
│              Python 后端 (Flask)                │
│  ┌───────────────────────────────────────────┐  │
│  │  VTK 体渲染  │  表面重建  │  阈值分割      │  │
│  └───────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

## 快速开始

### 环境要求

- Node.js >= 18.x
- Python >= 3.9
- Git

### 安装依赖

```bash
# 安装 Node.js 依赖
npm install

# 安装 Python 依赖
cd python
pip install -r requirements.txt
cd ..
```

### 开发模式

```bash
npm run dev
```

### 构建生产版本

```bash
# Windows
npm run build:win

# macOS
npm run build:mac

# 所有平台
npm run build
```

## 项目结构

```
p73/
├── electron/                    # Electron 主进程
│   ├── main/
│   │   └── index.ts            # 主进程入口
│   └── preload/
│       └── index.ts            # 预加载脚本
├── python/                      # Python 后端服务
│   ├── server.py               # Flask 服务器
│   └── requirements.txt        # Python 依赖
├── src/                         # 前端源码
│   ├── api/                    # API 接口层
│   │   └── vtk.ts              # VTK 后端 API
│   ├── views/                  # 页面组件
│   │   ├── Dashboard.vue       # 数据看板
│   │   ├── Import.vue          # 数据导入
│   │   ├── Viewer.vue          # 3D 视图
│   │   ├── Measurements.vue    # 形态测量
│   │   └── Statistics.vue      # 统计分析
│   ├── stores/                 # Pinia 状态管理
│   │   └── fossil.ts           # 化石数据 store
│   ├── router/                 # Vue Router
│   │   └── index.ts
│   ├── styles/                 # 全局样式
│   │   └── global.css
│   ├── App.vue
│   └── main.ts
├── index.html
├── package.json
├── tsconfig.json
├── vite.config.ts
└── README.md
```

## 数据库表结构

### fossils (化石标本表)
- id, name, species, age, location, description
- data_path, data_type, slice_count
- voxel_spacing_x/y/z
- created_at, updated_at

### reconstructions (重建结果表)
- id, fossil_id, name, method
- threshold_min, threshold_max, mesh_path
- volume, surface_area, created_at

### measurements (测量记录表)
- id, fossil_id, reconstruction_id
- type (length/angle/area/volume)
- name, value, unit, points, notes
- created_at

## API 接口

### 数据加载
- `POST /api/load/dicom` - 加载 DICOM 序列
- `POST /api/load/tiff` - 加载 TIFF 堆栈
- `GET /api/volume/metadata` - 获取体数据元数据

### 数据访问
- `GET /api/volume/slice` - 获取切片图像
- `GET /api/volume/histogram` - 获取灰度直方图

### 分割与重建
- `POST /api/segmentation/threshold` - 阈值分割
- `POST /api/reconstruction/surface` - 表面重建
- `GET /api/mesh/download` - 下载网格模型

### 测量
- `POST /api/measurement/distance` - 计算两点距离
- `POST /api/measurement/angle` - 计算三点角度

## 许可证

MIT License
