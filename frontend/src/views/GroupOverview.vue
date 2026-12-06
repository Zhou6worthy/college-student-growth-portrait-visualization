<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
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

/** 接口把多个原因拼成「学业预警 / 综合分偏低」，这里按分隔符拆成独立标签 */
const ALERT_SEPARATOR = ' / '

function reasonTags(reason: string): string[] {
  return reason
    .split(ALERT_SEPARATOR)
    .map((tag) => tag.trim())
    .filter(Boolean)
}

/** 下拉选项：综合分偏低排第一（默认看它），学业预警其次，其余按命中人数排 */
const alertCategories = computed(() => {
  const rows = data.value?.alerts ?? []
  const counter = new Map<string, number>()
  rows.forEach((row) => reasonTags(row.reason).forEach((tag) => counter.set(tag, (counter.get(tag) ?? 0) + 1)))

  const preferred = ['综合分偏低', '学业预警']
  return [...counter.entries()]
    .sort((a, b) => {
      const rankA = preferred.indexOf(a[0])
      const rankB = preferred.indexOf(b[0])
      const ra = rankA === -1 ? preferred.length : rankA
      const rb = rankB === -1 ? preferred.length : rankB
      return ra - rb || b[1] - a[1]
    })
    .map(([label, count]) => ({ label, value: label, count }))
})

/** 多选：选一个就是那类，两个都选就是「同时命中」的交集 */
const alertFilters = ref<string[]>(['综合分偏低'])

const visibleAlerts = computed(() => {
  const rows = data.value?.alerts ?? []
  if (!alertFilters.value.length) return rows
  return rows.filter((row) => {
    const tags = reasonTags(row.reason)
    return alertFilters.value.every((tag) => tags.includes(tag))
  })
})

// 切了顶部筛选后，已选的类别可能整个不存在了：能留的留下，一个都不剩就回到默认
watch(alertCategories, (list) => {
  const valid = list.map((item) => item.value)
  const kept = alertFilters.value.filter((value) => valid.includes(value))
  if (kept.length) {
    alertFilters.value = kept
    return
  }
  const fallback = valid.includes('综合分偏低') ? '综合分偏低' : valid[0]
  alertFilters.value = fallback ? [fallback] : []
})

// 名单最多一百多行，一次全渲染在低端设备上滚动会卡，这里做前端分页
const ALERT_PAGE_SIZE = 10
const alertPage = ref(1)

const pagedAlerts = computed(() => {
  const start = (alertPage.value - 1) * ALERT_PAGE_SIZE
  return visibleAlerts.value.slice(start, start + ALERT_PAGE_SIZE)
})

// 换筛选条件后结果集变了，页码要回到第一页
watch(visibleAlerts, () => {
  alertPage.value = 1
})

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
        <div class="panel-head alert-head">
          <div class="alert-head-left">
            <h3 class="panel-title">预警名单</h3>
            <span class="text-muted">
              {{ visibleAlerts.length }} 人{{ alertFilters.length > 1 ? '（同时命中）' : '' }} ·
              按综合分从低到高
            </span>
          </div>
          <el-select
            v-model="alertFilters"
            multiple
            collapse-tags
            collapse-tags-tooltip
            clearable
            size="small"
            placeholder="全部原因"
            class="alert-select"
          >
            <el-option
              v-for="item in alertCategories"
              :key="item.value"
              :label="`${item.label}（${item.count}）`"
              :value="item.value"
            />
          </el-select>
        </div>

        <el-table v-loading="loading" :data="pagedAlerts" style="width: 100%">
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

        <div v-if="visibleAlerts.length > ALERT_PAGE_SIZE" class="alert-pager">
          <el-pagination
            v-model:current-page="alertPage"
            :page-size="ALERT_PAGE_SIZE"
            :total="visibleAlerts.length"
            layout="prev, pager, next"
            background
            small
          />
        </div>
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

/* 预警名单头部：左边标题+人数，右边原因下拉 */
.alert-head {
  align-items: center;
}

.alert-head-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.alert-select {
  width: 240px;
}

.alert-pager {
  display: flex;
  justify-content: flex-end;
  padding: 10px 12px 2px;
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
