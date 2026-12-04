<script setup lang="ts">
withDefaults(
  defineProps<{
    label: string
    value: string | number
    unit?: string
    hint?: string
    tone?: 'default' | 'brand' | 'warn'
  }>(),
  { unit: '', hint: '', tone: 'default' },
)
</script>

<template>
  <div class="stat panel" :class="`stat--${tone}`">
    <p class="stat-label">{{ label }}</p>
    <p class="stat-value num">
      {{ value }}<span v-if="unit" class="stat-unit">{{ unit }}</span>
    </p>
    <p v-if="hint" class="stat-hint">{{ hint }}</p>
  </div>
</template>

<style scoped>
.stat {
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.stat-label {
  font-size: 13px;
  color: var(--text-2);
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.25;
}

.stat-unit {
  margin-left: 2px;
  font-size: 14px;
  font-weight: 500;
  color: var(--text-2);
}

.stat-hint {
  font-size: 12px;
  color: var(--text-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stat--brand .stat-value {
  color: var(--brand);
}

.stat--warn .stat-value {
  color: #e8590c;
}
</style>
