/**
 * 后端接口的原始返回结构，对应仓库根目录 docs/api_contract.md v0.2。
 * 字段一律 snake_case，页面里不要直接用，先过 adapter/student.ts。
 */

export interface ApiResponse<T> {
  code: number
  message: string
  data: T
}

export interface PageResult<T> {
  list: T[]
  total: number
  page: number
  page_size: number
}

/** 图表用的「名称-数值」点 */
export interface RawPoint {
  label: string
  value: number
}

export type MetricKey = 'academic' | 'reading' | 'sport' | 'routine' | 'consumption' | 'diversity'

/* ----------------------------- 学生列表 ----------------------------- */

export interface RawStudentRow {
  student_id: string
  name: string
  gender: string
  major: string
  enroll_year: number
  total_score: number
  level: string
  /** 学业维度分，列表里原来想按它排序 */
  academic: number
}

/* ----------------------------- 个体画像 ----------------------------- */

export interface RawBasic {
  student_id: string
  name: string
  gender: string
  major: string
  enroll_year: number
  enroll_date: string
}

export interface RawMetric {
  key: MetricKey
  label: string
  value: number
  desc: string
}

export interface RawPortrait {
  basic: RawBasic
  total_score: number
  level: string
  tags: string[]
  metrics: RawMetric[]
  /** v0.2 新增：没有任何记录支撑的维度，这些维度的 value 固定是 0 */
  missing_metrics: MetricKey[]
  /** 数据截止日期，年级和「近 8 周」都按这一天算 */
  as_of: string
  metric_version: string
}

/* ----------------------------- 各维度明细 ----------------------------- */

export interface RawScoreDetail {
  /** 按考试月份聚合，label 形如 '2025-01' */
  trend: RawPoint[]
  courses: RawPoint[]
  best_course: string
  weak_course: string
}

export interface RawConsumeDetail {
  structure: { label: string; value: number; amount: number }[]
  /** 固定 24 项，label 为 '0'..'23' */
  hourly: RawPoint[]
  summary: {
    /** 总金额 ÷ 首尾自然日数（含无消费日） */
    avg_daily: number
    /** 总金额 ÷ 有消费的不同日期数 */
    avg_daily_active: number
    days_with_consume: number
    span_days: number
    /** 有消费日数 ÷ 首尾自然日数，0-1 */
    coverage_rate: number
    total_amount: number
    record_count: number
    breakfast_rate: number
    night_rate: number
  }
}

export interface RawLibraryDetail {
  top: RawPoint[]
  total: number
  avg_days: number
  /** 近 90 天借阅册数 */
  recent_total: number
  window_days: number
  /** 只包含已完成学年 */
  annual: { label: string; count: number; score: number }[]
  completed_years: number
  annual_avg: number
}

export interface RawSportDetail {
  types: RawPoint[]
  total_minutes: number
  total_calories: number
  /** 近 90 天，固定 13 项 */
  weekly: RawPoint[]
  window_days: number
}

/* ----------------------------- 群体分析 ----------------------------- */

export interface RawOverview {
  students: number
  avg_score: number
  alert_count: number
  top_major: string
  avg_metrics: RawPoint[]
}

export interface RawMajorCompare {
  major: string
  students: number
  avg_score: number
  /** 六维平均分，顺序与 RawPortrait.metrics 一致 */
  dims: RawPoint[]
}

export interface RawAlert {
  student_id: string
  name: string
  major: string
  total_score: number
  level: string
  reason: string
}

export interface RawFilters {
  majors: string[]
  grades: string[]
  genders: string[]
}

/* ----------------------------- 请求参数 ----------------------------- */

export interface StudentQuery {
  major?: string
  grade?: string
  gender?: string
  keyword?: string
  page?: number
  page_size?: number
}

/** 三个 analytics 接口吃同样的筛选条件，只是不分页 */
export type AnalyticsQuery = Pick<StudentQuery, 'major' | 'grade' | 'gender' | 'keyword'>
