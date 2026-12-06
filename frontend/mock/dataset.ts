/**
 * 本地 mock 数据集：按 A 的 5 张表造 100 个学生，再算 6 维指标。
 * 口径照 B 的 metrics/growth.py 抄了一份，B 的接口起来之后这里只在离线演示时用。
 * 随机数固定种子，保证每次刷新数据一致，截图和写文档时不会对不上。
 */

import type {
  MetricKey,
  RawAlert,
  RawBasic,
  RawConsumeDetail,
  RawFilters,
  RawLibraryDetail,
  RawMajorCompare,
  RawMetric,
  RawOverview,
  RawPoint,
  RawPortrait,
  RawScoreDetail,
  RawSportDetail,
  RawStudentRow,
} from '../src/api/types'

/* ------------------------------ 伪随机数 ------------------------------ */

function createRng(seed: number): () => number {
  let s = seed >>> 0
  return () => {
    s = (s + 0x6d2b79f5) >>> 0
    let t = s
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const rng = createRng(20261106)
const rand = (min: number, max: number) => min + rng() * (max - min)
const randInt = (min: number, max: number) => Math.floor(rand(min, max + 1))
const pick = <T>(list: T[]): T => list[randInt(0, list.length - 1)]!
const clamp = (v: number, min = 0, max = 100) => Math.min(max, Math.max(min, v))
const round1 = (v: number) => Math.round(v * 10) / 10

/* ------------------------------ 常量字典 ------------------------------ */

const SURNAMES = '王李张刘陈杨赵黄周吴徐孙马朱胡郭何高林罗郑梁谢宋唐许邓冯韩曹曾彭萧蔡潘田董袁于余'.split('')

const GIVEN_NAMES = [
  '子涵', '雨轩', '思远', '嘉怡', '浩然', '梓萱', '一鸣', '若曦', '宇辰', '佳琪',
  '明轩', '欣怡', '天佑', '静怡', '博文', '语桐', '承泽', '思彤', '昱辰', '雅琪',
  '泽宇', '书瑶', '俊熙', '梦琪', '子墨', '亦菲', '星辰', '安琪', '子谦', '雅雯',
  '景行', '心怡', '皓轩', '清越', '若尘', '嘉懿', '文轩', '诗涵', '志远', '佳文',
]

const MAJORS = ['计算机科学与技术', '软件工程', '人工智能', '数据科学与大数据技术', '网络空间安全']

const COURSES = ['高等数学', '大学英语', 'Python 编程', '数据结构', '操作系统', '计算机网络']

const BOOKS = [
  '算法导论', '深入理解计算机系统', 'Python 编程：从入门到实践', '数据结构与算法分析',
  '计算机网络：自顶向下方法', '操作系统概念', '数据库系统概念', '机器学习', '深度学习',
  '统计学习方法', '人类简史', '活着', '平凡的世界', '三体', '百年孤独', '明朝那些事儿',
  '经济学原理', '社会心理学', '影响力', '被讨厌的勇气', '思考，快与慢', '代码整洁之道',
  '重构：改善既有代码的设计', '程序员的自我修养', '数字电路与逻辑设计', '线性代数',
  '概率论与数理统计', '大学物理', '中国哲学简史', '西方美术史',
]

const LOCATIONS = ['一食堂', '二食堂', '三食堂', '校园超市', '水果店', '咖啡厅']
const SPORT_TYPES = ['跑步', '篮球', '羽毛球', '游泳', '健身']

const NOW = new Date()
const THIS_YEAR = NOW.getFullYear()
const METRIC_VERSION = 'v2-mock'

/* ------------------------------ 表结构 ------------------------------ */

interface ScoreRec {
  student_id: string
  course_name: string
  score: number
  /** YYYY-MM-DD */
  exam_date: string
}

interface ConsumeRec {
  student_id: string
  amount: number
  /** 0-23 */
  hour: number
  /** YYYY-MM-DD */
  date: string
  location: string
  item_category: string
  meal_type: '早餐' | '午餐' | '晚餐' | '夜宵'
}

interface LibraryRec {
  student_id: string
  book_name: string
  borrow_date: string
  /** 借阅天数 */
  days: number
}

interface SportRec {
  student_id: string
  sport_type: string
  duration_minutes: number
  calories: number
  /** 距离今天几天前 */
  daysAgo: number
  hour: number
}

export interface StudentRecord {
  basic: RawBasic
  scores: ScoreRec[]
  consumes: ConsumeRec[]
  libraries: LibraryRec[]
  sports: SportRec[]
}

/* ------------------------------ 生成逻辑 ------------------------------ */

const pad = (n: number, len = 2) => String(n).padStart(len, '0')
const dateStr = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`

/** 参考日期。后端读 GROWTH_AS_OF，mock 里固定成"今天"，年级和近 8 周都按它算 */
const AS_OF = dateStr(NOW)

function daysAgoDate(days: number): Date {
  const d = new Date(NOW)
  d.setDate(d.getDate() - days)
  return d
}

/** 综合画像 6 维指标的定义：改口径只需要改这一处 */
const METRIC_META: { key: RawMetric['key']; label: string; desc: string }[] = [
  { key: 'academic', label: '学业表现', desc: '各科成绩加权平均后的归一化得分' },
  { key: 'reading', label: '阅读素养', desc: '图书馆借阅册数与借阅频次的综合得分' },
  { key: 'sport', label: '运动健康', desc: '运动时长、频次与消耗热量的综合得分' },
  { key: 'routine', label: '作息规律', desc: '早餐覆盖率与夜宵占比折算的作息得分' },
  { key: 'consumption', label: '消费理性', desc: '日均消费与合理区间的偏离度' },
  { key: 'diversity', label: '生活丰富度', desc: '近90天消费地点、消费品类和运动类型的次数分布均衡度' },
]

const GRADE_TEXT = ['大一', '大二', '大三', '大四']

/** 学年从 9 月切换，8 月底还属上一学年 */
function academicYear(d: Date): number {
  return d.getMonth() + 1 >= 9 ? d.getFullYear() : d.getFullYear() - 1
}

/** 和前端 adapter 里那套算法保持一致，别一边改一边忘 */
function gradeOfDate(enrollDate: string): string {
  const start = new Date(`${enrollDate}T00:00:00`)
  const ref = new Date(`${AS_OF}T00:00:00`)
  if (ref < start) return '未入学'
  return GRADE_TEXT[academicYear(ref) - academicYear(start)] ?? '已毕业'
}

function levelOf(score: number): string {
  if (score >= 80) return '优秀'
  if (score >= 70) return '良好'
  if (score >= 60) return '合格'
  return '待提升'
}

function buildStudent(index: number): StudentRecord {
  const enrollYear = 2023 + (index % 4) // 2026 级 = 大一，2023 级 = 大四
  const gender = rng() > 0.5 ? '男' : '女'
  const major = pick(MAJORS)
  const name = pick(SURNAMES) + pick(GIVEN_NAMES)
  const studentId = `${enrollYear}${pad(index + 1, 4)}`
  const enrollMonthDay = [9, 4] as const

  // 每个学生有四个「潜在因子」，让数据看起来像真的：成绩好的通常也更爱读书
  const ability = rng() * 0.7 + 0.15 // 学业基础
  const diligence = rng() * 0.6 + 0.2 // 阅读/作息
  const fitness = rng() * 0.7 + 0.15 // 运动
  const regular = rng() * 0.6 + 0.25 // 作息规律

  const basic: RawBasic = {
    student_id: studentId,
    name,
    gender,
    major,
    enroll_year: enrollYear,
    enroll_date: `${enrollYear}-${pad(enrollMonthDay[0])}-${pad(enrollMonthDay[1])}`,
  }

  /* 1. 成绩：按学期推进，越到高年级略有提升 */
  const scores: ScoreRec[] = []
  // 考试日期：入学后的每个 1 月（上学期）和 6 月（下学期）；
  // 当年入学的新生还没考过期末，只给一次期中考，避免画像页空白
  const examDates: string[] = []
  const termCount = (THIS_YEAR - enrollYear) * 2
  if (termCount <= 0) {
    examDates.push(`${enrollYear}-11-05`)
  } else {
    for (let term = 0; term < termCount; term++) {
      const examYear = enrollYear + Math.floor(term / 2) + 1
      const examMonth = term % 2 === 0 ? 1 : 6
      examDates.push(`${examYear}-${pad(examMonth)}-20`)
    }
  }

  examDates.forEach((examDate, term) => {
    COURSES.forEach((course, ci) => {
      if (rng() > 0.88) return // 偶尔有缺考/无记录，模拟真实数据的缺失
      const courseBias = ((ci % 3) - 1) * 4
      const base = 58 + ability * 34 + courseBias + term * 1.3
      const score = clamp(Math.round(base + (rng() - 0.5) * 16), 30, 100)
      scores.push({ student_id: studentId, course_name: course, score, exam_date: examDate })
    })
  })

  /* 2. 消费：近一年，按餐次分布 */
  const consumes: ConsumeRec[] = []
  const consumeDays = randInt(70, 150)
  for (let i = 0; i < consumeDays; i++) {
    const ago = randInt(0, 364)
    const date = dateStr(daysAgoDate(ago))
    const slot = rng()
    let meal: ConsumeRec['meal_type']
    let hour: number
    let location: string
    let category: string
    let amount: number

    if (slot < 0.22 + regular * 0.24) {
      meal = '早餐'
      hour = randInt(7, 9)
      location = pick(['一食堂', '二食堂', '三食堂'])
      category = '正餐'
      amount = round1(rand(4, 10))
    } else if (slot < 0.62) {
      meal = '午餐'
      hour = randInt(11, 13)
      location = pick(LOCATIONS)
      category = rng() > 0.75 ? '饮品' : '正餐'
      amount = round1(rand(10, 30))
    } else if (slot < 0.9) {
      meal = '晚餐'
      hour = randInt(17, 19)
      location = pick(LOCATIONS)
      category = rng() > 0.8 ? '水果' : '正餐'
      amount = round1(rand(10, 26))
    } else {
      meal = '夜宵'
      hour = randInt(21, 23)
      location = pick(['校园超市', '咖啡厅'])
      category = pick(['零食', '饮品'])
      amount = round1(rand(5, 20))
    }

    if (category === '日用品') amount = round1(rand(15, 80))
    consumes.push({ student_id: studentId, amount, hour, date, location, item_category: category, meal_type: meal })
  }

  /* 3. 借阅：爱读书的学生借得更多 */
  const libraries: LibraryRec[] = []
  const borrowCount = Math.round(rand(0, 6) + diligence * 14)
  for (let i = 0; i < borrowCount; i++) {
    libraries.push({
      student_id: studentId,
      book_name: pick(BOOKS),
      borrow_date: dateStr(daysAgoDate(randInt(10, 1400))),
      days: randInt(5, 30),
    })
  }

  /* 4. 运动：近半年，下午到晚上 */
  const sports: SportRec[] = []
  const sportCount = Math.round(rand(0, 8) + fitness * 18)
  for (let i = 0; i < sportCount; i++) {
    const duration = randInt(20, 120)
    sports.push({
      student_id: studentId,
      sport_type: pick(SPORT_TYPES),
      duration_minutes: duration,
      calories: duration * randInt(5, 12),
      daysAgo: randInt(0, 180),
      hour: randInt(16, 21),
    })
  }

  return { basic, scores, consumes, libraries, sports }
}

/** 100 个学生，一次性生成 */
export const STUDENTS: StudentRecord[] = Array.from({ length: 100 }, (_, i) => buildStudent(i))

export const STUDENT_MAP = new Map(STUDENTS.map((s) => [s.basic.student_id, s]))

/* ------------------------------ 指标计算 ------------------------------ */

function balancedDiversity(categories: string[], categoryLimit: number): number {
  if (!categories.length) return 0
  const counts = new Map<string, number>()
  for (const category of categories) counts.set(category, (counts.get(category) ?? 0) + 1)
  const squaredCounts = [...counts.values()].reduce((sum, count) => sum + count * count, 0)
  return Math.min((1 - squaredCounts / categories.length ** 2) / (1 - 1 / categoryLimit), 1)
}

function metricsOf(rec: StudentRecord): { metrics: RawMetric[]; missing: MetricKey[] } {
  const { scores, consumes, libraries, sports } = rec

  // 学业：所有成绩平均分映射到 0-100
  const avgScore = scores.length ? scores.reduce((a, b) => a + b.score, 0) / scores.length : 0
  const academic = clamp((avgScore - 45) / 50 * 100)

  // 阅读：借阅册数
  const reading = clamp(libraries.length / 14 * 100)

  // 运动：总时长
  const totalMinutes = sports.reduce((a, b) => a + b.duration_minutes, 0)
  const sport = clamp(totalMinutes / 1200 * 100)

  // 作息：早餐覆盖率（好）+ 夜宵占比（差）
  const days = new Set(consumes.map((c) => c.date))
  const breakfastDays = new Set(consumes.filter((c) => c.meal_type === '早餐').map((c) => c.date))
  const nightCount = consumes.filter((c) => c.meal_type === '夜宵').length
  const breakfastRate = days.size ? breakfastDays.size / days.size : 0
  const nightRate = consumes.length ? nightCount / consumes.length : 0
  const routine = clamp(50 + breakfastRate * 70 - nightRate * 100)

  // 消费：日均金额越接近 30 元越「理性」（口径待 B 确认）
  const totalAmount = consumes.reduce((a, b) => a + b.amount, 0)
  const avgDaily = days.size ? totalAmount / days.size : 0
  const consumption = clamp(100 - Math.abs(avgDaily - 30) * 2.2)

  // 与 metrics/growth.py 使用同一套丰富度公式；此处数据为开发用的模拟记录。
  const windowStart = dateStr(daysAgoDate(89))
  const recentConsumes = consumes.filter((c) => c.date >= windowStart && c.date <= AS_OF)
  const recentSports = sports.filter((s) => s.daysAgo >= 0 && s.daysAgo <= 89)
  const diversity = (100 / 3) * (
    balancedDiversity(recentConsumes.map((c) => c.location), 6)
    + balancedDiversity(recentConsumes.map((c) => c.item_category), 5)
    + balancedDiversity(recentSports.map((s) => s.sport_type), 5)
  )

  const values: Record<MetricKey, number> = {
    academic,
    reading,
    sport,
    routine,
    consumption,
    diversity,
  }

  // 一条记录都没有的维度算「无证据」：分数留 0，但不进综合分
  const missing: MetricKey[] = []
  if (!scores.length) missing.push('academic')
  if (!libraries.length) missing.push('reading')
  if (!sports.length) missing.push('sport')
  if (!consumes.length) missing.push('routine', 'consumption')
  if (!recentConsumes.length && !recentSports.length) missing.push('diversity')

  const metrics = METRIC_META.map((meta) => ({ ...meta, value: Math.round(values[meta.key]) }))
  return { metrics, missing }
}

/** 综合分权重：学业 40% + 其余各 12% */
const WEIGHTS: Record<MetricKey, number> = {
  academic: 0.4,
  reading: 0.12,
  sport: 0.12,
  routine: 0.12,
  consumption: 0.12,
  diversity: 0.12,
}

/** 缺维度时按剩下的权重重新归一，不然少一项就被摊薄一次 */
function totalOf(metrics: RawMetric[], missing: MetricKey[]): number {
  const usable = metrics.filter((m) => !missing.includes(m.key))
  const weightSum = usable.reduce((sum, m) => sum + WEIGHTS[m.key], 0)
  if (weightSum === 0) return 0
  return Math.round(usable.reduce((sum, m) => sum + m.value * WEIGHTS[m.key], 0) / weightSum)
}

function tagsOf(metrics: RawMetric[], rec: StudentRecord): string[] {
  const get = (k: RawMetric['key']) => metrics.find((m) => m.key === k)?.value ?? 0
  const tags: string[] = []
  if (get('academic') >= 75) tags.push('学业稳定')
  if (get('reading') >= 70) tags.push('阅读爱好者')
  if (get('sport') >= 65) tags.push('运动达人')
  if (get('routine') >= 65) tags.push('晨型作息')
  if (get('routine') < 40) tags.push('夜猫子')
  if (get('consumption') >= 70) tags.push('消费克制')
  if (get('diversity') >= 70) tags.push('生活丰富')
  if (rec.sports.length === 0) tags.push('久坐预警')
  return tags.length ? tags.slice(0, 4) : ['数据较少']
}

/* ------------------------------ 预计算 ------------------------------ */

interface Computed {
  metrics: RawMetric[]
  missing: MetricKey[]
  total: number
  level: string
  tags: string[]
}

const COMPUTED = new Map<string, Computed>(
  STUDENTS.map((rec) => {
    const { metrics, missing } = metricsOf(rec)
    const total = totalOf(metrics, missing)
    const level = missing.length === metrics.length ? '暂无数据' : levelOf(total)
    return [rec.basic.student_id, { metrics, missing, total, level, tags: tagsOf(metrics, rec) }]
  }),
)

/* ------------------------------ 对外查询 ------------------------------ */

export interface SelectQuery {
  major?: string
  grade?: string
  gender?: string
  keyword?: string
}

function matches(rec: StudentRecord, q: SelectQuery): boolean {
  const b = rec.basic
  if (q.major && b.major !== q.major) return false
  if (q.gender && b.gender !== q.gender) return false
  if (q.grade && gradeOfDate(b.enroll_date) !== q.grade) return false
  if (q.keyword && !b.name.includes(q.keyword) && !b.student_id.includes(q.keyword)) return false
  return true
}

/** 列表页和三个 analytics 接口共用一套筛选条件，两边各写一遍迟早写岔 */
export function selectStudents(q: SelectQuery = {}): StudentRecord[] {
  return STUDENTS.filter((rec) => matches(rec, q))
}

export function listStudents(q: SelectQuery = {}): RawStudentRow[] {
  return selectStudents(q).map((rec) => {
    const c = COMPUTED.get(rec.basic.student_id)!
    return {
      student_id: rec.basic.student_id,
      name: rec.basic.name,
      gender: rec.basic.gender,
      major: rec.basic.major,
      enroll_year: rec.basic.enroll_year,
      total_score: c.total,
      level: c.level,
      academic: c.metrics.find((m) => m.key === 'academic')!.value,
    }
  })
}

export function getPortrait(id: string): RawPortrait | null {
  const rec = STUDENT_MAP.get(id)
  const c = COMPUTED.get(id)
  if (!rec || !c) return null
  return {
    basic: rec.basic,
    total_score: c.total,
    level: c.level,
    tags: c.tags,
    metrics: c.metrics,
    missing_metrics: c.missing,
    as_of: AS_OF,
    metric_version: METRIC_VERSION,
  }
}

export function getScoreDetail(id: string): RawScoreDetail | null {
  const rec = STUDENT_MAP.get(id)
  if (!rec || rec.scores.length === 0) return null

  const byTerm = new Map<string, number[]>()
  const byCourse = new Map<string, number[]>()
  rec.scores.forEach((s) => {
    const term = s.exam_date.slice(0, 7)
    byTerm.set(term, [...(byTerm.get(term) ?? []), s.score])
    byCourse.set(s.course_name, [...(byCourse.get(s.course_name) ?? []), s.score])
  })

  const avg = (arr: number[]) => Math.round(arr.reduce((a, b) => a + b, 0) / arr.length)

  const trend: RawPoint[] = [...byTerm.entries()]
    .sort((a, b) => a[0].localeCompare(b[0]))
    .map(([label, arr]) => ({ label, value: avg(arr) }))

  const courses: RawPoint[] = [...byCourse.entries()]
    .map(([label, arr]) => ({ label, value: avg(arr) }))
    .sort((a, b) => b.value - a.value)

  return {
    trend,
    courses,
    best_course: courses[0]?.label ?? '-',
    weak_course: courses[courses.length - 1]?.label ?? '-',
  }
}

export function getConsumeDetail(id: string): RawConsumeDetail | null {
  const rec = STUDENT_MAP.get(id)
  if (!rec || rec.consumes.length === 0) return null

  const structureMap = new Map<string, { count: number; amount: number }>()
  const hourly = Array.from({ length: 24 }, () => 0)
  rec.consumes.forEach((c) => {
    const cur = structureMap.get(c.item_category) ?? { count: 0, amount: 0 }
    structureMap.set(c.item_category, { count: cur.count + 1, amount: cur.amount + c.amount })
    hourly[c.hour]! += 1
  })

  const totalAmount = round1(rec.consumes.reduce((a, b) => a + b.amount, 0))
  const dates = [...new Set(rec.consumes.map((c) => c.date))].sort()
  const days = new Set(dates)
  const breakfastDays = new Set(rec.consumes.filter((c) => c.meal_type === '早餐').map((c) => c.date))
  const nightCount = rec.consumes.filter((c) => c.meal_type === '夜宵').length
  const spanDays = dates.length
    ? Math.round((Date.parse(dates[dates.length - 1]!) - Date.parse(dates[0]!)) / 86400000) + 1
    : 1

  return {
    structure: [...structureMap.entries()]
      .map(([label, v]) => ({ label, value: v.count, amount: round1(v.amount) }))
      .sort((a, b) => b.value - a.value),
    hourly: hourly.map((v, i) => ({ label: String(i), value: v })),
    summary: {
      avg_daily: round1(totalAmount / spanDays),
      avg_daily_active: round1(totalAmount / Math.max(days.size, 1)),
      days_with_consume: days.size,
      span_days: spanDays,
      coverage_rate: Math.round(days.size / spanDays * 10000) / 10000,
      total_amount: totalAmount,
      record_count: rec.consumes.length,
      breakfast_rate: round1(breakfastDays.size / Math.max(days.size, 1) * 100) / 100,
      night_rate: round1(nightCount / rec.consumes.length * 100) / 100,
    },
  }
}

export function getLibraryDetail(id: string): RawLibraryDetail | null {
  const rec = STUDENT_MAP.get(id)
  if (!rec) return null

  const counter = new Map<string, number>()
  rec.libraries.forEach((l) => counter.set(l.book_name, (counter.get(l.book_name) ?? 0) + 1))
  const totalDays = rec.libraries.reduce((a, b) => a + b.days, 0)

  const now = new Date()
  const recentCutoff = new Date(now)
  recentCutoff.setDate(now.getDate() - 89)
  const recentTotal = rec.libraries.filter(
    (l) => new Date(`${l.borrow_date}T00:00:00`) >= recentCutoff,
  ).length

  const academicYear = (d: Date) => d.getFullYear() - (d.getMonth() < 8 ? 1 : 0)
  const enrolled = new Date(`${rec.basic.enroll_date}T00:00:00`)
  const startYear = academicYear(enrolled)
  const labels = ['大一', '大二', '大三', '大四']
  const annual: { label: string; count: number; score: number }[] = []
  for (let year = 1; year <= 4; year++) {
    const start = new Date(startYear + year - 1, 8, 1)
    const end = new Date(startYear + year, 7, 31, 23, 59, 59)
    if (end > now) continue
    const count = rec.libraries.filter((l) => {
      const day = new Date(`${l.borrow_date}T00:00:00`)
      return day >= start && day <= end
    }).length
    annual.push({
      label: labels[year - 1]!,
      count,
      score: Math.round(Math.min(count / 8, 1) * 1000) / 10,
    })
  }
  const annualAvg = annual.length
    ? Math.round((annual.reduce((a, b) => a + b.count, 0) / annual.length) * 100) / 100
    : 0

  return {
    top: [...counter.entries()]
      .map(([label, value]) => ({ label, value }))
      .sort((a, b) => b.value - a.value)
      .slice(0, 10),
    total: rec.libraries.length,
    avg_days: rec.libraries.length ? Math.round(totalDays / rec.libraries.length) : 0,
    recent_total: recentTotal,
    window_days: 90,
    annual,
    completed_years: annual.length,
    annual_avg: annualAvg,
  }
}

export function getSportDetail(id: string): RawSportDetail | null {
  const rec = STUDENT_MAP.get(id)
  if (!rec) return null

  const windowSports = rec.sports.filter((s) => s.daysAgo <= 89)
  const counter = new Map<string, number>()
  windowSports.forEach((s) => counter.set(s.sport_type, (counter.get(s.sport_type) ?? 0) + 1))

  // 近 13 周（90 天），每周运动总时长
  const weekly: RawPoint[] = []
  for (let w = 12; w >= 0; w--) {
    const start = w * 7 + 7
    const end = w * 7
    const minutes = windowSports
      .filter((s) => s.daysAgo >= end && s.daysAgo < start)
      .reduce((a, b) => a + b.duration_minutes, 0)
    weekly.push({ label: `第${13 - w}周`, value: minutes })
  }

  return {
    types: [...counter.entries()].map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value),
    total_minutes: windowSports.reduce((a, b) => a + b.duration_minutes, 0),
    total_calories: windowSports.reduce((a, b) => a + b.calories, 0),
    weekly,
    window_days: 90,
  }
}

export function getOverview(q: SelectQuery = {}): RawOverview {
  const recs = selectStudents(q)
  if (!recs.length) {
    return { students: 0, avg_score: 0, alert_count: 0, top_major: '', avg_metrics: [] }
  }

  const computed = recs.map((r) => COMPUTED.get(r.basic.student_id)!)
  const majors = getMajorCompare(q)

  return {
    students: recs.length,
    avg_score: Math.round(computed.reduce((a, c) => a + c.total, 0) / computed.length),
    alert_count: getAlerts(q).length,
    top_major: majors[0]?.major ?? '',
    avg_metrics: averageDims(computed),
  }
}

/** 六维平均，缺证据的维度跳过，不然一个没运动的学生会把整列拉低 */
function averageDims(computed: Computed[]): RawPoint[] {
  return METRIC_META.map((meta) => {
    const values = computed
      .filter((c) => !c.missing.includes(meta.key))
      .map((c) => c.metrics.find((m) => m.key === meta.key)!.value)
    return {
      label: meta.label,
      value: values.length ? Math.round(values.reduce((a, b) => a + b, 0) / values.length) : 0,
    }
  })
}

export function getMajorCompare(q: SelectQuery = {}): RawMajorCompare[] {
  const groups = new Map<string, StudentRecord[]>()
  selectStudents(q).forEach((rec) => {
    const list = groups.get(rec.basic.major) ?? []
    list.push(rec)
    groups.set(rec.basic.major, list)
  })

  return [...groups.entries()]
    .map(([major, recs]) => {
      const computed = recs.map((r) => COMPUTED.get(r.basic.student_id)!)
      return {
        major,
        students: recs.length,
        avg_score: Math.round(computed.reduce((a, c) => a + c.total, 0) / computed.length),
        dims: averageDims(computed),
      }
    })
    .sort((a, b) => b.avg_score - a.avg_score)
}

export function getAlerts(q: SelectQuery = {}): RawAlert[] {
  return selectStudents(q)
    .map((rec) => {
      const c = COMPUTED.get(rec.basic.student_id)!
      const reasons: string[] = []
      // 六个维度都没证据的学生不判低分，避免把「没数据」当成「不努力」
      if (c.missing.length < c.metrics.length) {
        const academic = c.metrics.find((m) => m.key === 'academic')!.value
        const routine = c.metrics.find((m) => m.key === 'routine')!.value
        if (academic < 50) reasons.push('学业预警')
        if (routine < 40) reasons.push('作息不规律')
        if (rec.sports.length < 3) reasons.push('缺乏运动')
        if (c.total < 58) reasons.push('综合分偏低')
      }
      return {
        student_id: rec.basic.student_id,
        name: rec.basic.name,
        major: rec.basic.major,
        total_score: c.total,
        level: c.level,
        reason: reasons.slice(0, 2).join(' / '),
        _hit: reasons.length,
      }
    })
    .filter((r) => r._hit > 0)
    .sort((a, b) => a.total_score - b.total_score || a.student_id.localeCompare(b.student_id))
    .slice(0, 16) // 只列最需要干预的 16 人，名单太长辅导员也不看
    .map(({ _hit, ...rest }) => rest)
}

export function getFilters(): RawFilters {
  const present = new Set(STUDENTS.map((s) => gradeOfDate(s.basic.enroll_date)))
  return {
    majors: [...MAJORS],
    grades: GRADE_TEXT.filter((g) => present.has(g)),
    genders: ['男', '女'],
  }
}
