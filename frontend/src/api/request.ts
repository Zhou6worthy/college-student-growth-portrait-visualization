import axios from 'axios'
import type { AxiosRequestConfig } from 'axios'
import type { ApiResponse } from './types'

const http = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api',
  timeout: 10000,
})

/**
 * 静态部署（GitHub Pages 这类没有后端的地方）靠这个开关把请求转给本地 mock。
 * 先 await 一下，避免第一批请求在适配器装好之前就发到网络上。
 */
const offlineReady: Promise<unknown> =
  import.meta.env.VITE_MOCK_INLINE === 'true'
    ? import('./offline').then((m) => m.installOfflineMock(http))
    : Promise.resolve()

function messageOf(data: unknown): string | undefined {
  const payload = data as Partial<ApiResponse<unknown>> | undefined
  return typeof payload?.message === 'string' && payload.message ? payload.message : undefined
}

/**
 * 拆 { code, message, data }。code 非 0 直接抛，页面只接 data 和 error 文案。
 */
export async function request<T>(config: AxiosRequestConfig): Promise<T> {
  await offlineReady
  try {
    const res = await http.request<ApiResponse<T>>(config)
    const body = res.data
    // 真实后端没包一层时（比如 B 本地调试直接返回裸数据），照样能跑
    if (!body || typeof body.code !== 'number') {
      return body as unknown as T
    }
    if (body.code !== 0) {
      throw new Error(body.message || `接口返回异常（code=${body.code}）`)
    }
    return body.data
  } catch (err) {
    if (axios.isAxiosError(err)) {
      // 404/503 后端也带了中文 message，别在这里换成一句「请求失败：503」
      const backendMessage = messageOf(err.response?.data)
      if (backendMessage) throw new Error(backendMessage)
      if (err.response) throw new Error(`请求失败：HTTP ${err.response.status}`)
      if (err.code === 'ECONNABORTED') throw new Error('请求超时，请检查后端服务是否启动')
      throw new Error('无法连接后端接口，请确认服务已启动')
    }
    throw err instanceof Error ? err : new Error(String(err))
  }
}
