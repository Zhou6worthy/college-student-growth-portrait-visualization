<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { computed } from 'vue'

const route = useRoute()

const navs = [
  { name: 'students', path: '/students', label: '学生列表' },
  { name: 'overview', path: '/overview', label: '群体分析' },
]

const activePath = computed(() => {
  if (route.path.startsWith('/students')) return '/students'
  return route.path
})

/** 顶栏右上角的小标签：让演示时一眼看出现在连的是 mock、离线包还是真接口 */
const offline = import.meta.env.VITE_MOCK_INLINE === 'true'
const mockMode = import.meta.env.VITE_USE_MOCK !== 'false'
const modeLabel = offline ? '离线演示' : mockMode ? 'Mock 数据' : '真实接口'
</script>

<template>
  <div class="layout">
    <header class="header">
      <div class="header-inner">
        <div class="brand">
          <span class="brand-mark">成</span>
          <div class="brand-text">
            <strong>大学生成长画像</strong>
            <small>Growth Portrait · 可视化看板</small>
          </div>
        </div>

        <nav class="nav">
          <RouterLink
            v-for="nav in navs"
            :key="nav.name"
            :to="nav.path"
            class="nav-item"
            :class="{ 'nav-item--active': activePath === nav.path }"
          >
            {{ nav.label }}
          </RouterLink>
        </nav>

        <el-tag class="mock-tag" type="info" effect="plain" size="small">
          {{ modeLabel }}
        </el-tag>
      </div>
    </header>

    <main class="main">
      <RouterView />
    </main>

    <footer class="footer">
      软件工程课程设计 · 数据层 A ／ 指标接口层 B ／ 前端展示层 C
    </footer>
  </div>
</template>

<style scoped>
.layout {
  min-height: 100%;
  display: flex;
  flex-direction: column;
}

.header {
  position: sticky;
  top: 0;
  z-index: 10;
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--line);
}

.header-inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 0 24px;
  height: 62px;
  display: flex;
  align-items: center;
  gap: 28px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-mark {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: #fff;
  font-weight: 700;
  background: linear-gradient(135deg, #5b7cfa, #4c6ef5);
  box-shadow: 0 6px 16px -6px rgba(76, 110, 245, 0.7);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}

.brand-text strong {
  font-size: 15px;
  letter-spacing: 0.2px;
}

.brand-text small {
  font-size: 11px;
  color: var(--text-3);
}

.nav {
  display: flex;
  gap: 4px;
  margin-left: 8px;
}

.nav-item {
  padding: 7px 14px;
  border-radius: 9px;
  font-size: 14px;
  color: var(--text-2);
  transition: background 0.15s, color 0.15s;
}

.nav-item:hover {
  background: #f2f4f9;
  color: var(--text-1);
}

.nav-item--active {
  background: var(--brand-weak);
  color: var(--brand);
  font-weight: 600;
}

.mock-tag {
  margin-left: auto;
}

.main {
  flex: 1;
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 22px 24px 40px;
}

.footer {
  padding: 18px 24px 28px;
  text-align: center;
  font-size: 12px;
  color: var(--text-3);
}

@media (max-width: 720px) {
  .header-inner {
    gap: 12px;
    padding: 0 14px;
  }

  .brand-text small,
  .mock-tag {
    display: none;
  }

  .main {
    padding: 16px 14px 32px;
  }
}
</style>
