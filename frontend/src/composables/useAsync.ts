import { ref } from 'vue'
import type { ShallowRef, Ref } from 'vue'

export interface AsyncState<T> {
  data: ShallowRef<T | null>
  loading: Ref<boolean>
  error: Ref<string | null>
  run: () => Promise<void>
}

/** loading / error / data 三态，页面里不用再各写一遍 try-catch */
export function useAsync<T>(loader: () => Promise<T>): AsyncState<T> {
  const data = ref<T | null>(null) as ShallowRef<T | null>
  const loading = ref(false)
  const error = ref<string | null>(null)
  let seq = 0

  async function run() {
    // 连续切筛选时后发的请求可能先回来，用序号把旧结果丢掉
    const current = ++seq
    loading.value = true
    error.value = null
    try {
      const result = await loader()
      if (current === seq) data.value = result
    } catch (e) {
      if (current === seq) error.value = e instanceof Error ? e.message : String(e)
    } finally {
      if (current === seq) loading.value = false
    }
  }

  return { data, loading, error, run }
}
