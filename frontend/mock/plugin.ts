import type { IncomingMessage, ServerResponse } from 'node:http'
import type { Plugin } from 'vite'
import { delayMs, resolveApi } from './handlers'

/**
 * 把 mock 挂成 Vite 中间件，dev 和 preview 都走同一套。
 * 没上现成插件是因为这里就三步：解析 URL、匹配路由、吐 JSON，装个依赖不值当。
 */
export function mockPlugin(): Plugin {
  const middleware = (req: IncomingMessage, res: ServerResponse, next: () => void) => {
    const url = new URL(req.url ?? '/', 'http://localhost')
    if (!url.pathname.startsWith('/api/')) return next()

    if (req.method !== 'GET') {
      res.statusCode = 405
      res.setHeader('Content-Type', 'application/json; charset=utf-8')
      res.end(JSON.stringify({ code: 405, message: 'mock 只实现了 GET 接口', data: null }))
      return
    }

    const result = resolveApi(url.pathname, url.searchParams)

    // 故意加一点延迟，方便观察页面的 loading 状态
    setTimeout(() => {
      res.statusCode = result.status
      res.setHeader('Content-Type', 'application/json; charset=utf-8')
      res.setHeader('Cache-Control', 'no-store')
      res.end(JSON.stringify(result.body))
    }, delayMs)
  }

  return {
    name: 'growth-portrait-mock',
    configureServer(server) {
      server.middlewares.use(middleware)
    },
    configurePreviewServer(server) {
      server.middlewares.use(middleware)
    },
  }
}
