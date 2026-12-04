/** 中文枚举、等级配色、图表色板。后端返回的中文值在这里对，不要散落在组件里 */

/** 六维顺序，和 RawMetric.key 一致 */
export const METRIC_KEYS = ['academic', 'reading', 'sport', 'routine', 'consumption', 'diversity'] as const

/** 等级 -> Element Plus tag 类型 */
export const LEVEL_TYPE: Record<string, 'success' | 'primary' | 'warning' | 'danger'> = {
  优秀: 'success',
  良好: 'primary',
  合格: 'warning',
  待提升: 'danger',
}

export const CHART_COLORS = ['#4c6ef5', '#22b8cf', '#f59f00', '#f76707', '#12b886', '#845ef7', '#495057']

export const GRADES = ['大一', '大二', '大三', '大四']
