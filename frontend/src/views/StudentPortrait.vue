<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { EChartsOption } from 'echarts'
import { api } from '@/api'
import {
  scoreText,
  toConsumeView,
  toLibraryView,
  toPortrait,
  toScoreView,
  toSportView,
} from '@/adapter/student'
import { useAsync } from '@/composables/useAsync'
import { CHART_COLORS } from '@/constants'
import BaseChart from '@/components/BaseChart.vue'
import ChartCard from '@/components/ChartCard.vue'

const route = useRoute()
const router = useRouter()
const studentId = String(route.params.id ?? '')

/** 一次把画像页要的 5 个接口并发拉下来，共用一个 loading / error */
const { data, loading, error, run } = useAsync(async () => {
  const [portrait, scores, consume, library, sport] = await Promise.all([
    api.getPortrait(studentId),
    api.getScores(studentId),
    api.getConsume(studentId),
    api.getLibrary(studentId),
    api.getSport(studentId),
  ])
  return {
    portrait: toPortrait(portrait),
    scores: toScoreView(scores),
    consume: toConsumeView(consume),
    library: toLibraryView(library),
    sport: toSportView(sport),
  }
})

onMounted(run)

/* ------------------------------ 图表配置 ------------------------------ */

const radarOption = computed<EChartsOption | null>(() => {
  const p = data.value?.portrait
  if (!p) return null
  // 没证据的维度不画进来：画成 0 会被当成「这一项很差」，但其实是没记录
  const visible = p.metrics.filter((m) => !m.missing)
  if (visible.length < 3) return null
  return {
    tooltip: { trigger: 'item' },
    radar: {
      indicator: visible.map((m) => ({ name: m.label, max: 100 })),
      radius: '64%',
      center: ['50%', '55%'],
      splitNumber: 4,
      axisName: { color: '#5b6473', fontSize: 12 },
      axisLine: { lineStyle: { color: '#e6ebf4' } },
      splitLine: { lineStyle: { color: '#e6ebf4' } },
      splitArea: { areaStyle: { color: ['rgba(76,110,245,0.02)', 'rgba(76,110,245,0.06)'] } },
    },
    series: [
      {
        type: 'radar',
        symbolSize: 5,
        data: [{ value: visible.map((m) => m.value), name: '六维能力' }],
        areaStyle: { color: 'rgba(76,110,245,0.18)' },
        lineStyle: { color: '#4c6ef5', width: 2 },
        itemStyle: { color: '#4c6ef5' },
      },
    ],
  }
})

const scoreTrendOption = computed<EChartsOption | null>(() => {
  const s = data.value?.scores
  if (!s || s.trend.length === 0) return null
  const values = s.trend.map((p) => p.value)
  // 纵轴不用固定 40-100，否则成绩稳定在 85 分的学生会挤在最上面一条线上
  const floor = Math.max(30, Math.floor((Math.min(...values) - 6) / 5) * 5)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 8, right: 30, top: 24, bottom: 4, containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: s.trend.map((p) => p.label),
      axisLine: { lineStyle: { color: '#e9edf3' } },
      axisTick: { show: false },
      axisLabel: { color: '#98a1b0', hideOverlap: true },
    },
    yAxis: {
      type: 'value',
      min: floor,
      max: 100,
      splitLine: { lineStyle: { color: '#f2f4f9' } },
      axisLabel: { color: '#98a1b0' },
    },
    series: [
      {
        type: 'line',
        smooth: true,
        symbolSize: 7,
        data: s.trend.map((p) => p.value),
        lineStyle: { width: 2.5, color: '#4c6ef5' },
        itemStyle: { color: '#4c6ef5', borderWidth: 2, borderColor: '#fff' },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: 'rgba(76,110,245,0.28)' },
              { offset: 1, color: 'rgba(76,110,245,0)' },
            ],
          },
        },
      },
    ],
  }
})

/** 只有一个学期时画趋势没有意义，改成各科平均分柱状图 */
const courseBarOption = computed<EChartsOption | null>(() => {
  const courses = data.value?.scores.courses ?? []
  if (!courses.length) return null
  const rows = [...courses].reverse()
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: '{b}：{c} 分' },
    grid: { left: 8, right: 46, top: 16, bottom: 4, containLabel: true },
    xAxis: {
      type: 'value',
      min: 0,
      max: 100,
      splitLine: { lineStyle: { color: '#f2f4f9' } },
      axisLabel: { color: '#98a1b0' },
    },
    yAxis: {
      type: 'category',
      data: rows.map((p) => p.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#5b6473', width: 110, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        data: rows.map((p) => p.value),
        barWidth: '55%',
        showBackground: true,
        backgroundStyle: { color: '#f4f6fb', borderRadius: 4 },
        itemStyle: { borderRadius: [0, 4, 4, 0], color: '#4c6ef5' },
        label: {
          show: true,
          position: 'right',
          formatter: '{c}',
          color: '#5b6473',
          fontSize: 11,
        },
      },
    ],
  }
})

const hasTrend = computed(() => (data.value?.scores.trend.length ?? 0) >= 2)
const scoreOption = computed<EChartsOption | null>(() =>
  hasTrend.value ? scoreTrendOption.value : courseBarOption.value,
)
const scoreTitle = computed(() => (hasTrend.value ? '学业成绩趋势' : '各科成绩'))
const scoreSubtitle = computed(() =>
  hasTrend.value ? '按学期聚合的平均分' : '各课程历史平均分（暂无多学期记录）',
)

const consumeOption = computed<EChartsOption | null>(() => {
  const c = data.value?.consume
  if (!c || c.structure.length === 0) return null
  return {
    tooltip: { trigger: 'item', formatter: '{b}：{c} 次（{d}%）' },
    color: CHART_COLORS,
    legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { color: '#5b6473' } },
    series: [
      {
        type: 'pie',
        radius: ['46%', '68%'],
        center: ['50%', '44%'],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: '#fff', borderWidth: 2 },
        label: { formatter: '{b}\n{d}%', color: '#5b6473', fontSize: 11, lineHeight: 15 },
        labelLine: { length: 10, length2: 8 },
        data: c.structure.map((s) => ({ name: s.label, value: s.value })),
      },
    ],
  }
})

const hourlyOption = computed<EChartsOption | null>(() => {
  const c = data.value?.consume
  if (!c) return null
  return {
    tooltip: { trigger: 'axis', formatter: '{b} 点：{c} 次' },
    grid: { left: 8, right: 16, top: 24, bottom: 4, containLabel: true },
    xAxis: {
      type: 'category',
      data: c.hourly.map((p) => p.label),
      axisLine: { lineStyle: { color: '#e9edf3' } },
      axisTick: { show: false },
      axisLabel: { color: '#98a1b0', interval: 2 },
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f2f4f9' } },
      axisLabel: { color: '#98a1b0' },
    },
    series: [
      {
        type: 'bar',
        data: c.hourly.map((p) => p.value),
        barWidth: '55%',
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: {
            type: 'linear',
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: '#7b93f8' },
              { offset: 1, color: '#dbe3ff' },
            ],
          },
        },
      },
    ],
  }
})

const libraryOption = computed<EChartsOption | null>(() => {
  const l = data.value?.library
  if (!l) return null
  const top = [...l.top].reverse()
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: '{b}：{c} 次' },
    grid: { left: 8, right: 40, top: 16, bottom: 4, containLabel: true },
    xAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: '#f2f4f9' } },
      axisLabel: { color: '#98a1b0' },
    },
    yAxis: {
      type: 'category',
      data: top.map((p) => p.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#5b6473', width: 110, overflow: 'truncate' },
    },
    series: [
      {
        type: 'bar',
        data: top.map((p) => p.value),
        barWidth: '55%',
        showBackground: true,
        backgroundStyle: { color: '#f4f6fb', borderRadius: 4 },
        itemStyle: { borderRadius: [0, 4, 4, 0], color: '#4c6ef5' },
        label: { show: true, position: 'right', color: '#98a1b0', fontSize: 11 },
      },
    ],
  }
})

const sportOption = computed<EChartsOption | null>(() => {
  const s = data.value?.sport
  if (!s) return null
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: '{b}：{c} 次' },
    grid: { left: 8, right: 36, top: 16, bottom: 4, containLabel: true },
    xAxis: {
      type: 'value',
      splitLine: { lineStyle: { color: '#f2f4f9' } },
      axisLabel: { color: '#98a1b0' },
    },
    yAxis: {
      type: 'category',
      data: [...s.types].reverse().map((p) => p.label),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#5b6473' },
    },
    series: [
      {
        type: 'bar',
        data: [...s.types].reverse().map((p) => p.value),
        barWidth: '55%',
        showBackground: true,
        backgroundStyle: { color: '#f4f6fb', borderRadius: 4 },
        itemStyle: { borderRadius: [0, 4, 4, 0], color: '#12b886' },
        label: { show: true, position: 'right', color: '#98a1b0', fontSize: 11 },
      },
    ],
  }
})

const metricBars = computed(() => data.value?.portrait.metrics ?? [])

/** 六个维度全都没有记录时，综合分 0 分是因为没数据，不是真的差 */
const noEvidence = computed(() => {
  const p = data.value?.portrait
  return !!p && p.metrics.length > 0 && p.missing.length === p.metrics.length
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <el-button text class="back" @click="router.push('/students')">← 返回列表</el-button>
    </div>

    <el-result
      v-if="error"
      icon="error"
      :title="error"
      sub-title="确认后端已启动，或者把 VITE_USE_MOCK 切回 true 先看页面"
    >
      <template #extra>
        <el-button type="primary" @click="run">重新加载</el-button>
      </template>
    </el-result>
    <el-skeleton v-else-if="loading" :rows="8" animated />

    <template v-else-if="data">
      <!-- 顶部身份卡 -->
      <section class="hero panel">
        <div class="hero-id">
          <div class="avatar">{{ data.portrait.name.slice(0, 1) }}</div>
          <div class="hero-text">
            <h1 class="hero-name">
              {{ data.portrait.name }}
              <el-tag :type="data.portrait.levelType" effect="light" round size="small">
                {{ data.portrait.level }}
              </el-tag>
            </h1>
            <p class="hero-meta text-muted">
              {{ data.portrait.id }} · {{ data.portrait.major }} · {{ data.portrait.grade }} ·
              {{ data.portrait.gender }}
            </p>
            <div class="hero-tags">
              <el-tag v-for="t in data.portrait.tags" :key="t" size="small" effect="plain" round>
                {{ t }}
              </el-tag>
            </div>
          </div>
        </div>

        <div class="hero-score">
          <p class="hero-score-label">综合成长分</p>
          <p class="hero-score-value num">{{ scoreText(data.portrait.totalScore) }}</p>
          <p class="hero-score-hint">数据截至 {{ data.portrait.asOf }}</p>
        </div>
      </section>

      <!-- 六维指标条 -->
      <section class="metrics panel">
        <div v-for="m in metricBars" :key="m.key" class="metric" :class="{ 'metric--missing': m.missing }">
          <div class="metric-top">
            <el-tooltip :content="m.desc" placement="top" :show-after="200">
              <span class="metric-label">{{ m.label }}</span>
            </el-tooltip>
            <span class="metric-value num">{{ m.missing ? '—' : scoreText(m.value) }}</span>
          </div>
          <el-progress
            :percentage="m.missing ? 0 : m.value"
            :stroke-width="6"
            :show-text="false"
            :color="m.missing ? '#cdd3de' : '#4c6ef5'"
          />
        </div>
      </section>

      <p v-if="noEvidence" class="text-muted note">
        这个学生暂时没有可用于计算的记录，各维度显示为空，综合分按 0 处理。
      </p>
      <p v-else-if="data.portrait.missing.length" class="text-muted note">
        灰色维度没有对应记录，综合分已按剩余维度重新归一。
      </p>

      <div class="grid-2">
        <ChartCard
          title="六维能力雷达"
          subtitle="各维度归一化到 0-100，面积越大越均衡"
          :empty="!radarOption"
          :height="300"
        >
          <BaseChart v-if="radarOption" :option="radarOption" :height="300" />
        </ChartCard>

        <ChartCard :title="scoreTitle" :subtitle="scoreSubtitle" :height="300">
          <template #extra>
            <span v-if="data.scores.bestCourse" class="chip">
              最高 {{ data.scores.bestCourse }} · 最低 {{ data.scores.weakCourse }}
            </span>
          </template>
          <BaseChart v-if="scoreOption" :option="scoreOption" :height="300" />
          <el-empty v-else :image-size="60" description="暂无成绩记录" />
        </ChartCard>
      </div>

      <div class="grid-2">
        <ChartCard title="消费结构" subtitle="按消费品类的次数占比" :empty="!consumeOption" :height="300">
          <BaseChart v-if="consumeOption" :option="consumeOption" :height="300" />
        </ChartCard>

        <ChartCard
          title="作息时段分布"
          subtitle="一天 24 小时的消费次数，峰值即作息重心"
          :height="300"
        >
          <BaseChart v-if="hourlyOption" :option="hourlyOption" :height="300" />
        </ChartCard>
      </div>

      <div class="grid-2">
        <ChartCard
          title="借阅偏好 Top 10"
          subtitle="在校累计借阅次数排名"
          :height="320"
          :empty="data.library.top.length === 0"
        >
          <BaseChart v-if="libraryOption && data.library.top.length" :option="libraryOption" :height="320" />
        </ChartCard>

        <ChartCard
          title="运动画像"
          subtitle="近 90 天运动类型分布与消耗"
          :height="320"
          :empty="data.sport.types.length === 0"
        >
          <template #extra>
            <span class="chip">
              近{{ data.sport.windowDays }}天 {{ data.sport.totalMinutes }} 分钟 ·
              {{ data.sport.totalCalories }} 千卡
            </span>
          </template>
          <BaseChart v-if="sportOption && data.sport.types.length" :option="sportOption" :height="320" />
        </ChartCard>
      </div>

      <div class="grid-2">
        <section class="panel mini">
          <h3 class="mini-title">消费概览</h3>
          <div class="mini-grid">
            <div class="mini-item">
              <span class="text-muted">有消费日日均</span>
              <strong class="num">{{ data.consume.avgDailyActive.toFixed(2) }} 元</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">按自然日日均</span>
              <strong class="num">{{ data.consume.avgDaily.toFixed(2) }} 元</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">记录覆盖</span>
              <strong class="num">{{ data.consume.daysWithConsume }}/{{ data.consume.spanDays }} 天</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">累计消费</span>
              <strong class="num">{{ data.consume.totalAmount.toFixed(2) }} 元</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">早餐覆盖率</span>
              <strong class="num">{{ Math.round(data.consume.breakfastRate * 100) }}%</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">夜宵占比</span>
              <strong class="num">{{ Math.round(data.consume.nightRate * 100) }}%</strong>
            </div>
          </div>
          <p
            v-if="data.consume.coverageRate > 0 && data.consume.coverageRate < 0.5"
            class="text-muted note"
          >
            只有 {{ data.consume.daysWithConsume }} 天有消费记录（覆盖
            {{ Math.round(data.consume.coverageRate * 100) }}%），「按自然日」会把没消费的日子也算进去，
            请优先看有消费日日均。
          </p>
        </section>

        <section class="panel mini">
          <h3 class="mini-title">阅读概览</h3>
          <div class="mini-grid">
            <div class="mini-item">
              <span class="text-muted">累计借阅</span>
              <strong class="num">{{ data.library.total }} 册</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">年均借阅</span>
              <strong class="num">{{ data.library.annualAvg.toFixed(1) }} 册/学年</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">近{{ data.library.windowDays }}天借阅</span>
              <strong class="num">{{ data.library.recentTotal }} 册</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">平均借期</span>
              <strong class="num">{{ Math.round(data.library.avgDays * 10) / 10 }} 天</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">成绩峰值课程</span>
              <strong>{{ data.scores.bestCourse || '—' }}</strong>
            </div>
            <div class="mini-item">
              <span class="text-muted">待补强课程</span>
              <strong>{{ data.scores.weakCourse || '—' }}</strong>
            </div>
          </div>
          <p v-if="data.library.completedYears === 0" class="text-muted note">
            尚未完成一个完整学年，阅读分暂不计入；累计借阅和近 90 天借阅仍会显示。
          </p>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: center;
}

.back {
  padding-left: 0;
  color: var(--text-2);
}

.hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 22px 24px;
}

.hero-id {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
}

.avatar {
  width: 58px;
  height: 58px;
  border-radius: 18px;
  display: grid;
  place-items: center;
  font-size: 24px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #7b93f8, #4c6ef5);
  flex: none;
}

.hero-name {
  font-size: 22px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 8px;
  letter-spacing: -0.01em;
}

.hero-meta {
  margin-top: 2px;
  font-size: 13px;
}

.hero-tags {
  margin-top: 8px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.hero-score {
  text-align: right;
  padding-left: 24px;
  border-left: 1px solid var(--line);
  flex: none;
}

.hero-score-label {
  font-size: 12px;
  color: var(--text-3);
}

.hero-score-value {
  font-size: 44px;
  font-weight: 750;
  line-height: 1.1;
  color: var(--brand);
  letter-spacing: -0.03em;
}

.hero-score-hint {
  font-size: 11px;
  color: var(--text-3);
}

.metrics {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 18px;
  padding: 16px 20px;
}

.metric-top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 6px;
}

.metric-label {
  font-size: 12.5px;
  color: var(--text-2);
  border-bottom: 1px dashed transparent;
  cursor: help;
}

.metric-label:hover {
  border-bottom-color: var(--line);
}

.metric-value {
  font-size: 15px;
  font-weight: 650;
}

.metric--missing .metric-label,
.metric--missing .metric-value {
  color: var(--text-3);
}

.note {
  margin-top: -4px;
  font-size: 12px;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.chip {
  font-size: 12px;
  color: var(--text-2);
  background: #f4f6fb;
  border-radius: 20px;
  padding: 3px 10px;
  white-space: nowrap;
}

.mini {
  padding: 16px 20px;
}

.mini-title {
  font-size: 15px;
  font-weight: 650;
  margin-bottom: 12px;
}

.mini-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px 20px;
}

.mini-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 13px;
}

.mini-item strong {
  font-size: 15px;
  font-weight: 650;
}

@media (max-width: 1100px) {
  .metrics {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 860px) {
  .grid-2 {
    grid-template-columns: minmax(0, 1fr);
  }

  .hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .hero-score {
    border-left: none;
    padding-left: 0;
    text-align: left;
  }

  .metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
