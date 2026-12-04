import { createRouter, createWebHashHistory } from 'vue-router'

/**
 * 用 hash 模式：静态部署时不用配 rewrite，双击 dist/index.html 也能跑。
 * 以后同域部署再换 createWebHistory。
 */
const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/students' },
    {
      path: '/students',
      name: 'students',
      component: () => import('@/views/StudentList.vue'),
      meta: { title: '学生列表' },
    },
    {
      path: '/students/:id',
      name: 'portrait',
      component: () => import('@/views/StudentPortrait.vue'),
      meta: { title: '成长画像' },
    },
    {
      path: '/overview',
      name: 'overview',
      component: () => import('@/views/GroupOverview.vue'),
      meta: { title: '群体分析' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/students' },
  ],
})

router.afterEach((to) => {
  const title = (to.meta.title as string | undefined) ?? ''
  document.title = title ? `${title} · 大学生成长画像` : '大学生成长画像'
})

export default router
