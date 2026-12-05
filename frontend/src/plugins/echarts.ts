/**
 * ECharts 按需注册。
 *
 * 整包引入时 echarts 那一块压缩后 343KB，但项目里其实只用到四种图：
 * 雷达（六维）、柱状（各科/借阅/运动/作息）、折线（成绩趋势）、环形饼（消费结构）。
 * 这里只注册需要的图表和组件，其余由 tree-shaking 去掉。
 * 新增图表类型时，记得把对应的 Chart/Component 也加进 use()。
 */

import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart, RadarChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  RadarChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  MarkLineComponent,
  CanvasRenderer,
])

export default echarts
export type { EChartsOption } from 'echarts'
