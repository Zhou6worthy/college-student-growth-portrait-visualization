<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import type { EChartsOption } from 'echarts'
import { api } from '@/api'
import { GRADES } from '@/constants'
import { scoreText, toAlert, toMajorRow, toOverview, toQuery } from '@/adapter/student'
import { useAsync } from '@/composables/useAsync'
import BaseChart from '@/components/BaseChart.vue'
import ChartCard from '@/components/ChartCard.vue'
import StatCard from '@/components/StatCard.vue'

const filters = ref({ majors: [] as string[], grades: [...GRADES], genders: ['男', '女'] })

const query = reactive({ major: '', grade: '', gender: '', keyword: '' })

const { data, loading, error, run } = useAsync(async () => {
  const params = toQuery(query)
  const [overview, majors, alerts] = await Promise.all([
    api.getOverview(params),
    api.getMajorCompare(params),
    api.getAlerts(params),
  ])
  return {
    overview: toOverview(overview),
    majors: majors.map(toMajorRow),
    alerts: alerts.map(toAlert),
  }
})

async function loadFilters() {
  try {
    filters.value = await api.getFilters()
  } catch {
    // 用兜底枚举，筛选不到数据时页面会显示空状态
  }
}

onMounted(() => {
  loadFilters()
  run()
})

function search() {
  run()
}

function reset() {
  query.major = ''
  query.grade = ''
  query.gender = ''
  query.keyword = ''
  run()
}

const majorCount = computed(() => data.value?.majors.length ?? 0)
const isEmpty = computed(() => !loading.value && !!data.value && data.value.overview.students === 0)

/** 专业排行：横向条形图，从低到高排，最高的在最上面 */
const majorBarOption = computed<EChartsOption | null>(() => {
  const rows = data.value?.majors
  if (!rows?.length) return null
  const sorted = [...rows].sort((a, b) => a.avgScore - b.avgScore)
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: '{b}：{c} 分' },
    grid: { left: 8, right: 44, top: 12, bottom: 4, containLabel: true },
    xAxis: {
      type: 'value',
      min: 40,
      max: 100,
      splitLine: { lineStyle: { color: '#f2f4f9' } },
      axisLabel: { color: '#98a1b0' },
    },
    yAxis: {
      type: 'category',
      data: sorted.map((r) => r.major),
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#5b6473', fontSize: 12 },
    },
    series: [
      {
        type: 'bar',
        data: sorted.map((r) => r.avgScore),
        barWidth: '52%',
        showBackground: true,
        backgroundStyle: { color: '#f4f6fb', borderRadius: 4 },
        itemStyle: { borderRadius: [0, 4, 4, 0], color: '#4c6ef5' },
        label: { show: true, position: 'right', color: '#5b6473', fontSize: 11 },
      },
    ],
  }
})

/** 全校六维平均 */
const radarOption = computed<EChartsOption | null>(() => {
  const metrics = data.value?.overview.avgMetrics
  if (!metrics?.length) return null
  return {
    tooltip: { trigger: 'item' },
    radar: {
      indicator: metrics.map((m) => ({ name: m.label, max: 100 })),
      radius: '64%',
      center: ['50%', '55%'],
      splitNumber: 4,
      axisName: { color: '#5b6473', fontSize: 12 },
      axisLine: { lineStyle: { color: '#eef0f5' } },
      splitLine: { lineStyle: { color: '#eef0f5' } },
      splitArea: { areaStyle: { color: ['rgba(18,184,134,0.03)', 'rgba(18,184,134,0.08)'] } },
    },
    series: [
      {
        type: 'radar',
        symbolSize: 5,
        data: [{ value: metrics.map((m) => m.value), name: '全校平均' }],
        areaStyle: { color: 'rgba(18,184,134,0.18)' },
        lineStyle: { color: '#12b886', width: 2 },
        itemStyle: { color: '#12b886' },
      },
    ],
  }
})

/** 每个专业最强 / 最弱维度，放在表格里比再画一张图更直观 */
const majorRows = computed(() =>
  (data.value?.majors ?? []).map((row) => {
    const sorted = [...row.dims].sort((a, b) => b.value - a.value)
    return {
      ...row,
      best: sorted[0],
      weak: sorted[sorted.length - 1],
    }
  }),
)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">群体分析</h1>
        <p class="page-subtitle">
          共 {{ data?.overview.students ?? 0 }} 名学生的整体分布、专业差异与预警名单
        </p>
      </div>
    </div>

    <section class="filter-bar panel">
      <el-select v-model="query.major" placeholder="全部专业" clearable class="filter-item">
        <el-option v-for="m in filters.majors" :key="m" :label="m" :value="m" />
      </el-select>
      <el-select v-model="query.grade" placeholder="全部年级" clearable class="filter-item filter-item--sm">
        <el-option v-for="g in filters.grades" :key="g" :label="g" :value="g" />
      </el-select>
      <el-select v-model="query.gender" placeholder="全部性别" clearable class="filter-item filter-item--sm">
        <el-option v-for="g in filters.genders" :key="g" :label="g" :value="g" />
      </el-select>
      <el-input
        v-model="query.keyword"
        placeholder="姓名或学号"
        clearable
        class="filter-item"
        @keyup.enter="search"
      />
      <el-button type="primary" @click="search">查询</el-button>
      <el-button text @click="reset">重置</el-button>
    </section>

    <div v-if="error" class="load-error">
      <el-alert type="error" :title="error" :closable="false" show-icon />
      <el-button link type="primary" @click="run">重试</el-button>
    </div>

    <template v-else>
      <el-alert
        v-if="isEmpty"
        type="info"
        title="当前筛选条件下没有学生，换一组条件试试"
        :closable="false"
        show-icon
      />

      <div class="stat-row">
        <StatCard
          label="学生总数"
          :value="data?.overview.students ?? '—'"
          unit="人"
          :hint="`${majorCount} 个专业`"
        />
        <StatCard
          label="平均综合分"
          :value="scoreText(data?.overview.avgScore)"
          unit="分"
          tone="brand"
          hint="六维加权平均"
        />
        <StatCard
          label="预警人数"
          :value="data?.overview.alertCount ?? '—'"
          unit="人"
          tone="warn"
          hint="学业 / 作息 / 运动异常"
        />
        <StatCard
          label="平均分最高专业"
          :value="data?.overview.topMajor || '—'"
          hint="按专业平均综合分"
        />
      </div>

      <div class="grid-2">
        <ChartCard title="各专业平均综合分" subtitle="横向越长越好，点击列表可下钻到个人" :loading="loading">
          <BaseChart v-if="majorBarOption" :option="majorBarOption" :height="280" />
          <el-empty v-else :image-size="60" description="暂无数据" />
        </ChartCard>

        <ChartCard title="全校六维平均" subtitle="雷达面积反映整体能力结构是否均衡" :loading="loading">
          <BaseChart v-if="radarOption" :option="radarOption" :height="280" />
          <el-empty v-else :image-size="60" description="暂无数据" />
        </ChartCard>
      </div>

      <section class="panel table-panel">
        <div class="panel-head">
          <h3 class="panel-title">专业维度对比</h3>
          <span class="text-muted">共 {{ majorRows.length }} 个专业</span>
        </div>
        <el-table v-loading="loading" :data="majorRows" style="width: 100%">
          <el-table-column prop="major" label="专业" min-width="200" />
          <el-table-column prop="students" label="人数" width="90" align="center" />
          <el-table-column prop="avgScore" label="平均综合分" width="130" sortable>
            <template #default="{ row }">
              <span class="num score">{{ scoreText(row.avgScore) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="优势维度" width="150">
            <template #default="{ row }">
              <el-tag type="success" effect="light" size="small" round>
                {{ row.best.label }} {{ row.best.value }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="短板维度" width="150">
            <template #default="{ row }">
              <el-tag type="warning" effect="light" size="small" round>
                {{ row.weak.label }} {{ row.weak.value }}
              </el-tag>
            </template>
          </el-table-column>
          <template #empty>
            <el-empty :image-size="60" description="没有符合条件的专业" />
          </template>
        </el-table>
      </section>

      <section class="panel table-panel">
        <div class="panel-head">
          <h3 class="panel-title">预警名单</h3>
          <span class="text-muted">按综合分从低到高，供辅导员干预参考</span>
        </div>
        <el-table v-loading="loading" :data="data?.alerts ?? []" style="width: 100%" max-height="420">
          <el-table-column prop="id" label="学号" width="130" />
          <el-table-column prop="name" label="姓名" width="100" />
          <el-table-column prop="major" label="专业" min-width="180" show-overflow-tooltip />
          <el-table-column prop="totalScore" label="综合分" width="100" sortable align="center">
            <template #default="{ row }">
              <span class="num">{{ scoreText(row.totalScore) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="等级" width="100">
            <template #default="{ row }">
              <el-tag :type="row.levelType" effect="light" size="small" round>{{ row.level }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="预警原因" min-width="180" />
          <template #empty>
            <el-empty :image-size="60" description="暂无预警学生" />
          </template>
        </el-table>
      </section>
    </template>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
}

.stat-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 14px 16px;
}

.filter-item {
  width: 200px;
}

.filter-item--sm {
  width: 130px;
}

.load-error {
  display: flex;
  align-items: center;
  gap: 12px;
}

.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.table-panel {
  padding: 4px 6px 12px;
}

.panel-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 12px 12px 8px;
}

.panel-title {
  font-size: 15px;
  font-weight: 650;
}

.score {
  font-weight: 600;
}

@media (max-width: 1000px) {
  .stat-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .grid-2 {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
