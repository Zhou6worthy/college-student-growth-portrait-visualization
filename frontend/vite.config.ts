import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

/**
 * 两个环境变量决定前端连谁：
 *   VITE_USE_MOCK=true  -> 启用本地 mock 接口（mock/ 目录），后端没写好也能开发
 *   VITE_USE_MOCK=false -> 走 vite proxy 转发到真实后端（VITE_PROXY_TARGET）
 */
export default defineConfig(async ({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const useMock = env.VITE_USE_MOCK !== 'false'
  const proxyTarget = env.VITE_PROXY_TARGET || 'http://127.0.0.1:8000'

  // 只有开启 mock 时才动态加载，避免生产构建把 mock 代码打进去
  const plugins = [vue()]
  if (useMock) {
    const { mockPlugin } = await import('./mock/plugin')
    plugins.push(mockPlugin())
  }

  return {
    // GitHub Pages 的项目页挂在 /<仓库名>/ 下，构建时用 VITE_BASE 覆盖
    base: env.VITE_BASE || '/',
    plugins,
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
      },
    },
    server: {
      port: 5173,
      host: '127.0.0.1',
      // 关掉 mock 时，把 /api 转发到 B 的 Flask/FastAPI 服务
      proxy: useMock
        ? undefined
        : {
            '/api': { target: proxyTarget, changeOrigin: true },
          },
    },
    build: {
      chunkSizeWarningLimit: 1500,
      rollupOptions: {
        output: {
          manualChunks: {
            echarts: ['echarts'],
            element: ['element-plus'],
          },
        },
      },
    },
  }
})
