<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    subtitle?: string
    loading?: boolean
    error?: string | null
    empty?: boolean
    height?: number
  }>(),
  { loading: false, error: null, empty: false, height: 300 },
)
</script>

<template>
  <section class="chart-card panel">
    <header class="cc-head">
      <div class="cc-title-wrap">
        <h3 class="cc-title">{{ title }}</h3>
        <p v-if="subtitle" class="cc-sub">{{ subtitle }}</p>
      </div>
      <slot name="extra" />
    </header>

    <div class="cc-body" :style="{ minHeight: `${height}px` }">
      <el-skeleton v-if="loading" animated :rows="4" />
      <el-empty v-else-if="error" :image-size="64" :description="error" />
      <el-empty v-else-if="empty" :image-size="64" description="暂无数据" />
      <slot v-else />
    </div>
  </section>
</template>

<style scoped>
.chart-card {
  display: flex;
  flex-direction: column;
  padding: 16px 18px 12px;
  min-width: 0;
}

.cc-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.cc-title {
  font-size: 15px;
  font-weight: 650;
  color: var(--text-1);
}

.cc-sub {
  margin-top: 2px;
  font-size: 12px;
  color: var(--text-3);
}

.cc-body {
  margin-top: 8px;
  min-height: 60px;
}
</style>
