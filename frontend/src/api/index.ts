/**
 * 接口清单，路径与 docs/api_contract.md 一致。
 * 页面只调这里的函数，路径改了只动这一处。
 */

import { request } from './request'
import type {
  AnalyticsQuery,
  PageResult,
  RawAlert,
  RawConsumeDetail,
  RawFilters,
  RawLibraryDetail,
  RawMajorCompare,
  RawOverview,
  RawPortrait,
  RawScoreDetail,
  RawSportDetail,
  RawStudentRow,
  StudentQuery,
} from './types'

export const api = {
  getFilters: () => request<RawFilters>({ url: '/meta/filters' }),

  getStudents: (params: StudentQuery) =>
    request<PageResult<RawStudentRow>>({ url: '/students', params }),

  getPortrait: (id: string) => request<RawPortrait>({ url: `/students/${id}/portrait` }),

  getScores: (id: string) => request<RawScoreDetail>({ url: `/students/${id}/scores` }),

  getConsume: (id: string) => request<RawConsumeDetail>({ url: `/students/${id}/consume` }),

  getLibrary: (id: string) => request<RawLibraryDetail>({ url: `/students/${id}/library` }),

  getSport: (id: string) => request<RawSportDetail>({ url: `/students/${id}/sport` }),

  // v0.2 起三个 analytics 接口都支持按专业/年级/性别/关键字过滤
  getOverview: (params: AnalyticsQuery = {}) =>
    request<RawOverview>({ url: '/analytics/overview', params }),

  getMajorCompare: (params: AnalyticsQuery = {}) =>
    request<RawMajorCompare[]>({ url: '/analytics/majors', params }),

  getAlerts: (params: AnalyticsQuery = {}) =>
    request<RawAlert[]>({ url: '/analytics/alerts', params }),
}
