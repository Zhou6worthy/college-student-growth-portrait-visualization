import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import type { PluginOption } from 'vite'
import vue from '@vitejs/plugin-vue'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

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
  const plugins: PluginOption[] = [vue()]

  // Element Plus 按需引入：整包 1MB（gzip 336KB），实际只用到十来个组件
  const resolver = ElementPlusResolver({ importStyle: 'css' })
  plugins.push(
    AutoImport({ resolvers: [resolver], dts: 'src/auto-imports.d.ts' }),
    Components({ resolvers: [resolver], dts: 'src/components.d.ts', directives: true }),
  )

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
      // 关掉 mock 时，把 /api 转发到 B 的 FastAPI 服务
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
          // 按依赖路径分块；按需引入后 element-plus / echarts 的入口模块不再被引用，
          // 用 id 匹配才能仍然把它们分别打成一个 chunk
          manualChunks(id: string) {
            if (id.includes('node_modules/echarts') || id.includes('node_modules/zrender')) return 'echarts'
            return undefined
          },
        },
      },
    },
  }
})
