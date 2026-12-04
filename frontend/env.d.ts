/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 'true' 走本地 mock，'false' 走真实后端 */
  readonly VITE_USE_MOCK: string
  /** 接口前缀，默认 /api */
  readonly VITE_API_BASE: string
  /** 真实后端地址，只在关闭 mock 时生效 */
  readonly VITE_PROXY_TARGET: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
