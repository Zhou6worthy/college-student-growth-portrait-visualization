/**
 * 适配层：后端 snake_case → 页面用的 camelCase。
 * 后端改字段名时只改这里，不用去各个页面里搜。
 */

import type {
  AnalyticsQuery,
  RawAlert,
  RawConsumeDetail,
  RawLibraryDetail,
  RawMajorCompare,
  RawOverview,
  RawPoint,
  RawPortrait,
  RawScoreDetail,
  RawSportDetail,
  RawStudentRow,
} from '@/api/types'
import { GRADES, LEVEL_TYPE } from '@/constants'

export interface StudentRow {
  id: string
  name: string
  gender: string
  major: string
  grade: string
  enrollYear: number
  totalScore: number
  level: string
  levelType: 'success' | 'primary' | 'warning' | 'danger'
  academic: number
}

export interface MetricItem {
  key: string
  label: string
  value: number
  desc: string
  /** 后端标记为无证据的维度，页面上显示成灰色 */
  missing: boolean
}

export interface Portrait {
  id: string
  name: string
  gender: string
  major: string
  grade: string
  enrollDate: string
  totalScore: number
  level: string
  levelType: StudentRow['levelType']
  tags: string[]
  metrics: MetricItem[]
  missing: string[]
  asOf: string
  metricVersion: string
}

export interface AlertRow {
  id: string
  name: string
  major: string
  totalScore: number
  level: string
  levelType: StudentRow['levelType']
  reason: string
}

export interface MajorRow {
  major: string
  students: number
  avgScore: number
  dims: RawPoint[]
}

export interface Overview {
  students: number
  avgScore: number
  alertCount: number
  topMajor: string
  avgMetrics: RawPoint[]
}

export interface ScoreView {
  trend: RawPoint[]
  courses: RawPoint[]
  bestCourse: string
  weakCourse: string
}

export interface ConsumeView {
  structure: { label: string; value: number; amount: number }[]
  hourly: RawPoint[]
  avgDaily: number
  avgDailyActive: number
  daysWithConsume: number
  spanDays: number
  coverageRate: number
  totalAmount: number
  recordCount: number
  breakfastRate: number
  nightRate: number
}

export interface LibraryView {
  top: RawPoint[]
  total: number
  avgDays: number
  recentTotal: number
  windowDays: number
  annual: { label: string; count: number; score: number }[]
  completedYears: number
  annualAvg: number
}

export interface SportView {
  types: RawPoint[]
  totalMinutes: number
  totalCalories: number
  weekly: RawPoint[]
  windowDays: number
}

/** 学年从 9 月开始，8 月底还按上一学年算 */
function academicYear(date: Date): number {
  return date.getMonth() + 1 >= 9 ? date.getFullYear() : date.getFullYear() - 1
}

function parseDate(value: string): Date | null {
  const d = new Date(`${value}T00:00:00`)
  return Number.isNaN(d.getTime()) ? null : d
}

/**
 * 年级。原来是 (今年 - 入学年份) 直接对表，春节那学期会多算一级，
 * v0.2 改成按入学日期和参考日期算学年。
 */
export function gradeOfDate(enrollDate: string, asOf: string): string {
  const start = parseDate(enrollDate)
  const ref = parseDate(asOf)
  if (!start || !ref) return '—'
  if (ref < start) return '未入学'
  return GRADES[academicYear(ref) - academicYear(start)] ?? '已毕业'
}

/** 列表接口只回了 enroll_year，没有具体入学日期，只能按今天推 */
export function gradeOfEnrollYear(enrollYear: number, today = new Date()): string {
  const index = academicYear(today) - enrollYear
  if (index < 0) return '未入学'
  return GRADES[index] ?? '已毕业'
}

export function levelType(level: string): StudentRow['levelType'] {
  return LEVEL_TYPE[level] ?? 'primary'
}

/** B 的接口给的是 69.57 这种两位小数，列表和卡片统一留一位 */
export function scoreText(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—'
  return String(Math.round(value * 10) / 10)
}

export function toStudentRow(raw: RawStudentRow): StudentRow {
  return {
    id: raw.student_id,
    name: raw.name,
    gender: raw.gender,
    major: raw.major,
    grade: gradeOfEnrollYear(raw.enroll_year),
    enrollYear: raw.enroll_year,
    totalScore: raw.total_score,
    level: raw.level,
    levelType: levelType(raw.level),
    academic: raw.academic,
  }
}

export function toPortrait(raw: RawPortrait): Portrait {
  const missing = raw.missing_metrics ?? []
  return {
    id: raw.basic.student_id,
    name: raw.basic.name,
    gender: raw.basic.gender,
    major: raw.basic.major,
    grade: gradeOfDate(raw.basic.enroll_date, raw.as_of),
    enrollDate: raw.basic.enroll_date,
    totalScore: raw.total_score,
    level: raw.level,
    levelType: levelType(raw.level),
    tags: raw.tags,
    missing,
    asOf: raw.as_of,
    metricVersion: raw.metric_version,
    metrics: raw.metrics.map((m) => ({
      key: m.key,
      label: m.label,
      value: m.value,
      desc: m.desc,
      missing: missing.includes(m.key),
    })),
  }
}

export function toScoreView(raw: RawScoreDetail): ScoreView {
  return {
    trend: raw.trend,
    courses: raw.courses,
    bestCourse: raw.best_course,
    weakCourse: raw.weak_course,
  }
}

export function toConsumeView(raw: RawConsumeDetail): ConsumeView {
  return {
    structure: raw.structure,
    hourly: raw.hourly,
    avgDaily: raw.summary.avg_daily,
    // 旧静态数据没有新增字段时，退回按自然日的口径，页面仍能打开
    avgDailyActive: raw.summary.avg_daily_active ?? raw.summary.avg_daily,
    daysWithConsume: raw.summary.days_with_consume ?? 0,
    spanDays: raw.summary.span_days ?? 0,
    coverageRate: raw.summary.coverage_rate ?? 0,
    totalAmount: raw.summary.total_amount,
    recordCount: raw.summary.record_count,
    breakfastRate: raw.summary.breakfast_rate,
    nightRate: raw.summary.night_rate,
  }
}

export function toLibraryView(raw: RawLibraryDetail): LibraryView {
  return {
    top: raw.top,
    total: raw.total,
    avgDays: raw.avg_days,
    recentTotal: raw.recent_total ?? 0,
    windowDays: raw.window_days ?? 90,
    annual: raw.annual ?? [],
    completedYears: raw.completed_years ?? 0,
    annualAvg: raw.annual_avg ?? 0,
  }
}

export function toSportView(raw: RawSportDetail): SportView {
  return {
    types: raw.types,
    totalMinutes: raw.total_minutes,
    totalCalories: raw.total_calories,
    weekly: raw.weekly,
    windowDays: raw.window_days ?? 90,
  }
}

export function toAlert(raw: RawAlert): AlertRow {
  return {
    id: raw.student_id,
    name: raw.name,
    major: raw.major,
    totalScore: raw.total_score,
    level: raw.level,
    levelType: levelType(raw.level),
    reason: raw.reason,
  }
}

export function toMajorRow(raw: RawMajorCompare): MajorRow {
  return { major: raw.major, students: raw.students, avgScore: raw.avg_score, dims: raw.dims }
}

export function toOverview(raw: RawOverview): Overview {
  return {
    students: raw.students,
    avgScore: raw.avg_score,
    alertCount: raw.alert_count,
    topMajor: raw.top_major,
    avgMetrics: raw.avg_metrics,
  }
}

/** 把页面上的筛选状态收成接口参数，空串一律当成「没选」 */
export function toQuery(source: {
  major?: string
  grade?: string
  gender?: string
  keyword?: string
}): AnalyticsQuery {
  return {
    major: source.major || undefined,
    grade: source.grade || undefined,
    gender: source.gender || undefined,
    keyword: source.keyword?.trim() || undefined,
  }
}
