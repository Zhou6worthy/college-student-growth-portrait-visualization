<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'
import { GRADES } from '@/constants'
import { scoreText, toQuery, toStudentRow } from '@/adapter/student'
import type { StudentRow } from '@/adapter/student'
import { useAsync } from '@/composables/useAsync'

const router = useRouter()

// 枚举接口挂了也得能查，先给一份兜底值
const filters = ref({ majors: [] as string[], grades: [...GRADES], genders: ['男', '女'] })

const query = reactive({
  major: '',
  grade: '',
  gender: '',
  keyword: '',
  page: 1,
  page_size: 10,
})

const { data, loading, error, run } = useAsync(async () => {
  const res = await api.getStudents({
    ...toQuery(query),
    page: query.page,
    page_size: query.page_size,
  })
  return { list: res.list.map(toStudentRow), total: res.total }
})

async function loadFilters() {
  try {
    filters.value = await api.getFilters()
  } catch {
    // 下拉框保留兜底值，主流程不受影响
  }
}

onMounted(() => {
  loadFilters()
  run()
})

function search() {
  query.page = 1
  run()
}

function reset() {
  query.major = ''
  query.grade = ''
  query.gender = ''
  query.keyword = ''
  query.page = 1
  run()
}

function openRow(row: StudentRow) {
  router.push(`/students/${row.id}`)
}

function barColor(score: number) {
  if (score >= 80) return '#12b886'
  if (score >= 70) return '#4c6ef5'
  if (score >= 60) return '#f59f00'
  return '#f76707'
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">学生列表</h1>
        <p class="page-subtitle">按专业、年级、性别筛选，点击任意一行查看个体成长画像</p>
      </div>
      <RouterLink to="/overview">
        <el-button plain>群体分析 →</el-button>
      </RouterLink>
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
        placeholder="搜索姓名或学号"
        clearable
        class="filter-item"
        @keyup.enter="search"
      />
      <el-button type="primary" @click="search">查询</el-button>
      <el-button text @click="reset">重置</el-button>
    </section>

    <section class="table-panel panel">
      <div class="table-head">
        <span class="text-muted">共 {{ data?.total ?? 0 }} 名学生</span>
      </div>

      <el-table
        v-loading="loading"
        :data="data?.list ?? []"
        row-key="id"
        style="width: 100%"
        @row-click="openRow"
      >
        <el-table-column prop="id" label="学号" width="130" />
        <el-table-column prop="name" label="姓名" width="100" />
        <el-table-column prop="gender" label="性别" width="80" />
        <el-table-column prop="major" label="专业" min-width="180" show-overflow-tooltip />
        <el-table-column prop="grade" label="年级" width="90" />
        <el-table-column prop="totalScore" label="综合成长分" width="170">
          <template #default="{ row }">
            <div class="score-cell">
              <span class="num score-num">{{ scoreText(row.totalScore) }}</span>
              <el-progress
                :percentage="row.totalScore"
                :stroke-width="6"
                :show-text="false"
                :color="barColor(row.totalScore)"
              />
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="level" label="等级" width="100">
          <template #default="{ row }">
            <el-tag :type="row.levelType" effect="light" size="small" round>{{ row.level }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="110" align="right">
          <template #default="{ row }">
            <el-button link type="primary" @click.stop="openRow(row as StudentRow)">查看画像</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <el-empty :image-size="70" description="没有符合条件的学生" />
        </template>
      </el-table>

      <div v-if="error" class="table-error">
        {{ error }}
        <el-button link type="primary" @click="run">重试</el-button>
      </div>

      <div class="table-foot">
        <el-pagination
          v-model:current-page="query.page"
          v-model:page-size="query.page_size"
          :total="data?.total ?? 0"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="run"
          @size-change="search"
        />
      </div>
    </section>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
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

.table-panel {
  padding: 6px 6px 14px;
}

.table-head {
  padding: 10px 12px 6px;
  font-size: 13px;
}

.table-foot {
  display: flex;
  justify-content: flex-end;
  padding: 12px 12px 0;
}

.table-error {
  padding: 8px 14px;
  color: #e8590c;
  font-size: 13px;
}

.score-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

/* el-progress 在 flex 里宽度是 0，得手动让它撑满剩余空间 */
.score-cell :deep(.el-progress) {
  flex: 1;
  min-width: 0;
}

.score-num {
  /* 后端给一位小数，26px 会折行成 "67." / "2" */
  min-width: 34px;
  white-space: nowrap;
  text-align: right;
  font-weight: 600;
}

:deep(.el-table__row) {
  cursor: pointer;
}

@media (max-width: 720px) {
  .filter-item,
  .filter-item--sm {
    width: 100%;
  }
}
</style>
