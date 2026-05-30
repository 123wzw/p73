import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('@/views/Dashboard.vue'),
    meta: { title: '数据看板' }
  },
  {
    path: '/import',
    name: 'Import',
    component: () => import('@/views/Import.vue'),
    meta: { title: '数据导入' }
  },
  {
    path: '/viewer',
    name: 'Viewer',
    component: () => import('@/views/Viewer.vue'),
    meta: { title: '3D 视图' }
  },
  {
    path: '/measurements',
    name: 'Measurements',
    component: () => import('@/views/Measurements.vue'),
    meta: { title: '形态测量' }
  },
  {
    path: '/statistics',
    name: 'Statistics',
    component: () => import('@/views/Statistics.vue'),
    meta: { title: '统计分析' }
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach((to, _from, next) => {
  document.title = `${to.meta.title || 'FossilCT'} - FossilCT Reconstructor`
  next()
})

export default router
