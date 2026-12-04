/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 'true' 走 vite 中间件的 mock，'false' 走真实后端 */
  readonly VITE_USE_MOCK: string
  /** 'true' 把 mock 打进包里、在浏览器内拦截请求，用于静态部署 */
  readonly VITE_MOCK_INLINE: string
  /** 接口前缀，默认 /api */
  readonly VITE_API_BASE: string
  /** 真实后端地址，只在关闭 mock 时生效 */
  readonly VITE_PROXY_TARGET: string
  /** 部署子路径，GitHub Pages 项目页要写成 /<仓库名>/ */
  readonly VITE_BASE: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
