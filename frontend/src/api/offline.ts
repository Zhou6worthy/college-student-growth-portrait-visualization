/**
 * 静态部署用：把 axios 的请求交给「从真实库导出的静态数据」处理，不联网。
 * 只有 VITE_MOCK_INLINE=true 时 request.ts 才会把它动态加载进来，
 * 正常开发和联调不会加载这个文件。
 */

import type { AxiosAdapter, AxiosInstance, AxiosResponse } from 'axios'
import { resolveStatic } from './static-data'

const BASE = 'http://offline.local'

const adapter: AxiosAdapter = async (config) => {
  // 平时由 axios 拼 baseURL + url，适配器里得自己拼
  const path = `${config.baseURL ?? ''}${config.url ?? ''}`
  const url = new URL(path, BASE)

  const params = url.searchParams
  const extra = config.params as Record<string, unknown> | undefined
  if (extra) {
    for (const [key, value] of Object.entries(extra)) {
      if (value === undefined || value === null || value === '') continue
      params.set(key, String(value))
    }
  }

  const result = await resolveStatic(url.pathname, params)

  // 固定回 200，错误码放在 body.code 里，由 request.ts 统一抛，
  // 跟真实接口 {code,message,data} 的处理路径保持一致。
  return {
    data: result.body,
    status: 200,
    statusText: 'OK',
    headers: {},
    config,
  } as AxiosResponse
}

export function installOfflineMock(instance: AxiosInstance): void {
  instance.defaults.adapter = adapter
}
