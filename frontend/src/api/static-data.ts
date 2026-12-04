/**
 * 静态部署的数据源。
 *
 * 构建时由 scripts/export_static_data.py 用 B 的 metrics/ 从真实 SQLite 导出，
 * 浏览器这边只做「筛选、分页、聚合」三件事，语义照 api/main.py 抄，
 * 所以同一个筛选条件下，页面上看到的数字和本地起 FastAPI 一致。
 */

import type {
  AnalyticsQuery,
  ApiResponse,
  MetricKey,
  PageResult,
  RawAlert,
  RawConsumeDetail,
  RawFilters,
  RawLibraryDetail,
  RawMajorCompare,
  RawOverview,
  RawPoint,
  RawPortrait,
  RawScoreDetail,
  RawSportDetail,
  RawStudentRow,
} from './types'
import { gradeOfDate } from '@/adapter/student'

interface StaticStudent {
  portrait: RawPortrait
  reason: string
}

interface StaticCore {
  as_of: string
  metric_version: string
  filters: RawFilters
  metrics: { key: MetricKey; label: string; desc: string }[]
  students: StaticStudent[]
}

type DetailKind = 'scores' | 'consume' | 'library' | 'sport'

interface StaticDetail {
  scores: RawScoreDetail
  consume: RawConsumeDetail
  library: RawLibraryDetail
  sport: RawSportDetail
}

interface StaticDetails {
  [studentId: string]: StaticDetail
}

export interface StaticResult {
  status: number
  body: ApiResponse<unknown>
}

const ok = (data: unknown): StaticResult => ({ status: 200, body: { code: 0, message: 'ok', data } })
const fail = (message: string, code = 404): StaticResult => ({
  status: code,
  body: { code, message, data: null },
})

let corePromise: Promise<StaticCore> | null = null
let detailsPromise: Promise<StaticDetails> | null = null

async function loadJson<T>(name: string): Promise<T> {
  const res = await fetch(`${import.meta.env.BASE_URL}data/${name}`, { cache: 'no-cache' })
  if (!res.ok) {
    throw new Error(`静态数据 ${name} 加载失败（HTTP ${res.status}），先在本地跑 scripts/export_static_data.py`)
  }
  return (await res.json()) as T
}

export function loadCore(): Promise<StaticCore> {
  corePromise ??= loadJson<StaticCore>('core.json')
  return corePromise
}

/** 明细单独一个文件，列表页和群体分析页不用等它 */
function loadDetails(): Promise<StaticDetails> {
  detailsPromise ??= loadJson<StaticDetails>('details.json')
  return detailsPromise
}

type Query = AnalyticsQuery & { page?: number; page_size?: number }

function select(core: StaticCore, q: Query): StaticStudent[] {
  return core.students.filter(({ portrait }) => {
    const basic = portrait.basic
    if (q.major && basic.major !== q.major) return false
    if (q.gender && basic.gender !== q.gender) return false
    // 年级筛选和画像页用同一套学年规则，避免同一学生在两处显示不同年级
    if (q.grade && gradeOfDate(basic.enroll_date, core.as_of) !== q.grade) return false
    if (q.keyword && !basic.name.includes(q.keyword) && !basic.student_id.includes(q.keyword)) return false
    return true
  })
}

function valueOf(portrait: RawPortrait, key: MetricKey): number {
  return portrait.metrics.find((m) => m.key === key)?.value ?? 0
}

const round2 = (value: number) => Math.round(value * 100) / 100

/** Python 的 sorted() 按码点比较，localeCompare 会按拼音排，两边顺序就对不上了 */
function byCodePoint(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0
}

function average(values: number[]): number {
  return values.length ? round2(values.reduce((a, b) => a + b, 0) / values.length) : 0
}

/** 对应 metrics.growth.summarize_group：综合分只算有证据的学生，各维度只算该维度有证据的 */
function summarize(rows: StaticStudent[], core: StaticCore) {
  const portraits = rows.map((r) => r.portrait)
  const scored = portraits.filter((p) => p.missing_metrics.length < p.metrics.length)

  const avgMetrics: RawPoint[] = core.metrics.map(({ key, label }) => ({
    label,
    value: average(
      portraits.filter((p) => !p.missing_metrics.includes(key)).map((p) => valueOf(p, key)),
    ),
  }))

  return {
    students: portraits.length,
    avg_score: average(scored.map((p) => p.total_score)),
    avg_metrics: avgMetrics,
  }
}

/** 对应 api/main.py 的 major_groups：按专业名升序分组 */
function majorGroups(rows: StaticStudent[], core: StaticCore): RawMajorCompare[] {
  const groups = new Map<string, StaticStudent[]>()
  rows.forEach((row) => {
    const major = row.portrait.basic.major
    groups.set(major, [...(groups.get(major) ?? []), row])
  })

  return [...groups.entries()]
    .sort((a, b) => byCodePoint(a[0], b[0]))
    .map(([major, list]) => {
      const summary = summarize(list, core)
      return { major, students: summary.students, avg_score: summary.avg_score, dims: summary.avg_metrics }
    })
}

function alertRows(rows: StaticStudent[]): RawAlert[] {
  return rows
    .filter((row) => row.reason)
    .map(({ portrait, reason }) => ({
      student_id: portrait.basic.student_id,
      name: portrait.basic.name,
      major: portrait.basic.major,
      total_score: portrait.total_score,
      level: portrait.level,
      reason,
    }))
    .sort((a, b) => a.total_score - b.total_score || byCodePoint(a.student_id, b.student_id))
}

/** 对应 api/main.py 的 list_item：列表不带 enroll_date */
function listRow({ portrait }: StaticStudent): RawStudentRow {
  const basic = portrait.basic
  return {
    student_id: basic.student_id,
    name: basic.name,
    gender: basic.gender,
    major: basic.major,
    enroll_year: basic.enroll_year,
    total_score: portrait.total_score,
    level: portrait.level,
    academic: valueOf(portrait, 'academic'),
  }
}

export async function resolveStatic(pathname: string, params: URLSearchParams): Promise<StaticResult> {
  const path = pathname.replace(/^\/api/, '') || '/'
  const core = await loadCore()

  const query: Query = {
    major: params.get('major') || undefined,
    grade: params.get('grade') || undefined,
    gender: params.get('gender') || undefined,
    keyword: params.get('keyword')?.trim() || undefined,
  }
  const rows = select(core, query)

  if (path === '/meta/filters') return ok(core.filters)

  if (path === '/students') {
    const page = Number(params.get('page') ?? 1)
    const pageSize = Number(params.get('page_size') ?? 10)
    const valid =
      Number.isInteger(page) && page >= 1 && Number.isInteger(pageSize) && pageSize >= 1 && pageSize <= 100
    if (!valid) return fail('请求参数不合法，请检查分页和筛选条件', 422)

    const start = (page - 1) * pageSize
    const data: PageResult<RawStudentRow> = {
      list: rows.slice(start, start + pageSize).map(listRow),
      total: rows.length,
      page,
      page_size: pageSize,
    }
    return ok(data)
  }

  if (path === '/analytics/overview') {
    const summary = summarize(rows, core)
    const groups = majorGroups(rows, core)
    // 全维度都没证据的专业不参与「平均分最高专业」的排名
    const withEvidence = new Set(
      rows
        .filter((r) => r.portrait.missing_metrics.length < r.portrait.metrics.length)
        .map((r) => r.portrait.basic.major),
    )
    const ranked = groups
      .filter((g) => withEvidence.has(g.major))
      .sort((a, b) => b.avg_score - a.avg_score || byCodePoint(a.major, b.major))

    const data: RawOverview = {
      ...summary,
      alert_count: rows.filter((r) => r.reason).length,
      top_major: ranked[0]?.major ?? '',
    }
    return ok(data)
  }

  if (path === '/analytics/majors') return ok(majorGroups(rows, core))
  if (path === '/analytics/alerts') return ok(alertRows(rows))

  const detail = /^\/students\/([^/]+)\/(portrait|scores|consume|library|sport)$/.exec(path)
  if (detail) {
    const id = detail[1]!
    const kind = detail[2] as 'portrait' | DetailKind
    const student = core.students.find((s) => s.portrait.basic.student_id === id)
    if (!student) return fail('学生不存在', 404)
    if (kind === 'portrait') return ok(student.portrait)

    const details = await loadDetails()
    const bundle = details[id]
    return bundle ? ok(bundle[kind]) : fail('学生不存在', 404)
  }

  return fail('静态站点未实现该接口', 404)
}
