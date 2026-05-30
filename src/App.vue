<template>
  <el-container class="app-container">
    <el-header class="app-header">
      <div class="header-left">
        <span class="logo">🦴</span>
        <h1 class="app-title">FossilCT Reconstructor</h1>
        <span class="app-subtitle">古生物化石CT三维重建系统</span>
      </div>
      <div class="header-right">
        <el-button text @click="showAbout = true">
          <el-icon><InfoFilled /></el-icon>
          关于
        </el-button>
      </div>
    </el-header>
    <el-container>
      <el-aside width="260px" class="app-aside">
        <el-menu
          :default-active="activeMenu"
          router
          class="side-menu"
        >
          <el-menu-item index="/dashboard">
            <el-icon><DataAnalysis /></el-icon>
            <span>数据看板</span>
          </el-menu-item>
          <el-menu-item index="/import">
            <el-icon><Upload /></el-icon>
            <span>数据导入</span>
          </el-menu-item>
          <el-menu-item index="/viewer">
            <el-icon><Cpu /></el-icon>
            <span>3D 视图</span>
          </el-menu-item>
          <el-menu-item index="/measurements">
            <el-icon><Ruler /></el-icon>
            <span>形态测量</span>
          </el-menu-item>
          <el-menu-item index="/statistics">
            <el-icon><TrendCharts /></el-icon>
            <span>统计分析</span>
          </el-menu-item>
        </el-menu>
      </el-aside>
      <el-main class="app-main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
    <el-dialog v-model="showAbout" title="关于 FossilCT Reconstructor" width="480px">
      <div class="about-content">
        <p><strong>版本:</strong> 1.0.0</p>
        <p><strong>描述:</strong> 专业的古生物化石CT扫描数据三维重建与形态测量软件</p>
        <p><strong>技术栈:</strong> Electron + Vue3 + VTK + Python</p>
        <p><strong>功能特性:</strong></p>
        <ul>
          <li>支持 DICOM 序列和 TIFF 堆栈导入</li>
          <li>基于 VTK 的体渲染与表面重建</li>
          <li>阈值分割提取骨骼结构</li>
          <li>3D 交互式形态测量</li>
          <li>测量数据统计分析与 CSV 导出</li>
        </ul>
      </div>
    </el-dialog>
  </el-container>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute } from 'vue-router'
import { InfoFilled, DataAnalysis, Upload, Cpu, Ruler, TrendCharts } from '@element-plus/icons-vue'

const route = useRoute()
const showAbout = ref(false)

const activeMenu = computed(() => route.path)
</script>

<style scoped>
.app-container {
  height: 100vh;
  overflow: hidden;
}

.app-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: linear-gradient(135deg, #1e3a5f 0%, #2c5282 100%);
  color: white;
  padding: 0 24px;
  border-bottom: 1px solid #2d3748;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo {
  font-size: 28px;
}

.app-title {
  font-size: 20px;
  font-weight: 600;
  margin: 0;
}

.app-subtitle {
  font-size: 13px;
  opacity: 0.8;
}

.app-aside {
  background: #1a202c;
  border-right: 1px solid #2d3748;
}

.side-menu {
  border-right: none;
  background: transparent;
  height: calc(100vh - 60px);
}

.side-menu :deep(.el-menu-item) {
  color: #a0aec0;
  height: 52px;
  line-height: 52px;
}

.side-menu :deep(.el-menu-item:hover) {
  background: #2d3748;
  color: white;
}

.side-menu :deep(.el-menu-item.is-active) {
  background: #2c5282;
  color: white;
}

.app-main {
  background: #f7fafc;
  padding: 20px;
  overflow-y: auto;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.about-content p {
  margin: 8px 0;
}

.about-content ul {
  margin: 8px 0 0 0;
  padding-left: 20px;
}

.about-content li {
  margin: 4px 0;
}
</style>
