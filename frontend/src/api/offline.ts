/**
 * 离线演示用：把 axios 的请求直接交给 mock/handlers 处理，一个字节都不出浏览器。
 * 只有 VITE_MOCK_INLINE=true 时 request.ts 才会把它动态加载进来，
 * 正常开发和联调（走 vite 中间件或真接口）不会加载这个文件。
 */

import type { AxiosAdapter, AxiosInstance, AxiosResponse } from 'axios'
import { delayMs, resolveApi } from '../../mock/handlers'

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

  const result = resolveApi(url.pathname, params)
  // 留一点延迟，页面上的 loading 状态才看得出来
  await new Promise((resolve) => setTimeout(resolve, delayMs))

  // 注意：这里固定回 200，错误码放在 body.code 里，
  // 由 request.ts 统一抛，跟真实接口的 {code,message,data} 处理路径一致。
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
