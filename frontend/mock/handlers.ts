/**
 * mock 路由表：路径和 docs/api_contract.md 一一对应。
 * 切到真接口后这个目录整个删掉也不影响 src/。
 */

import type { ApiResponse } from '../src/api/types'
import {
  getAlerts,
  getConsumeDetail,
  getFilters,
  getLibraryDetail,
  getMajorCompare,
  getOverview,
  getPortrait,
  getScoreDetail,
  getSportDetail,
  listStudents,
} from './dataset'

export interface MockResult {
  status: number
  body: ApiResponse<unknown>
}

const ok = (data: unknown): MockResult => ({ status: 200, body: { code: 0, message: 'ok', data } })
const fail = (message: string, code = 404): MockResult => ({
  status: code,
  body: { code, message, data: null },
})

const delayMs = 60

function readFilters(query: URLSearchParams) {
  const text = (key: string) => query.get(key)?.trim() || undefined
  return {
    major: text('major'),
    grade: text('grade'),
    gender: text('gender'),
    keyword: text('keyword'),
  }
}

/** 分页参数超出范围时按契约返回 422，别默默当成第一页 */
function readPaging(query: URLSearchParams) {
  const page = Number(query.get('page') ?? 1)
  const pageSize = Number(query.get('page_size') ?? 10)
  const valid =
    Number.isInteger(page) && page >= 1 && Number.isInteger(pageSize) && pageSize >= 1 && pageSize <= 100
  return { page, pageSize, valid }
}

export function resolveApi(pathname: string, query: URLSearchParams): MockResult {
  const path = pathname.replace(/^\/api/, '') || '/'
  const filters = readFilters(query)

  if (path === '/meta/filters') return ok(getFilters())

  if (path === '/students') {
    const { page, pageSize, valid } = readPaging(query)
    if (!valid) return fail('请求参数不合法，请检查分页和筛选条件', 422)
    const rows = listStudents(filters)
    const start = (page - 1) * pageSize
    return ok({
      list: rows.slice(start, start + pageSize),
      total: rows.length,
      page,
      page_size: pageSize,
    })
  }

  // 三个 analytics 接口从 v0.2 起也吃筛选条件
  if (path === '/analytics/overview') return ok(getOverview(filters))
  if (path === '/analytics/majors') return ok(getMajorCompare(filters))
  if (path === '/analytics/alerts') return ok(getAlerts(filters))

  const detail = /^\/students\/([^/]+)\/(portrait|scores|consume|library|sport)$/.exec(path)
  if (detail) {
    const [, id, kind] = detail
    const resolvers: Record<string, (studentId: string) => unknown> = {
      portrait: getPortrait,
      scores: getScoreDetail,
      consume: getConsumeDetail,
      library: getLibraryDetail,
      sport: getSportDetail,
    }
    const data = resolvers[kind!]?.(id!)
    return data ? ok(data) : fail(`未找到学生 ${id} 的数据`)
  }

  return fail(`mock 未实现该接口：${pathname}`)
}

export { delayMs }
