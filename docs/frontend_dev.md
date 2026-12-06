# 前端开发与联调说明

面向接手这个仓库的前端同学：怎么跑起来、怎么切数据源、这次从 v0.1 到 v0.2 改了什么、卡住了去哪看。

## 1 环境与启动

依赖：Node 18+（Vite 6 要求），包管理器 pnpm 或 npm 都可以，仓库里带的是 `pnpm-lock.yaml`。

```bash
cd frontend
pnpm install          # 没有 pnpm 就用 npm install
pnpm dev              # http://127.0.0.1:5173
```

其它命令：

| 命令 | 作用 |
| --- | --- |
| `pnpm dev` | 开发服务器，默认带 mock |
| `pnpm build` | 先 `vue-tsc --noEmit` 类型检查，再打包到 `dist/` |
| `pnpm preview` | 预览打包结果，mock 仍然可用 |
| `pnpm typecheck` | 只做类型检查，改完接口字段后先跑这个 |

## 2 目录速查

| 我要改… | 去哪 |
| --- | --- |
| 接口地址、参数 | `src/api/index.ts` |
| 接口字段结构 | `src/api/types.ts`（和 `docs/api_contract.md` 对齐） |
| 后端字段变了的兼容 | `src/adapter/student.ts` |
| 错误提示文案 | `src/api/request.ts` |
| 图表怎么画 | 对应 `src/views/*.vue` 里的 `xxxOption` |
| 图表容器/空状态 | `src/components/ChartCard.vue` |
| 假数据 | `mock/dataset.ts` |
| 路由表 | `mock/handlers.ts` |

## 3 数据源切换

`.env.development` / `.env.production`：

```bash
VITE_USE_MOCK=true                        # true 走 mock，false 走真接口
VITE_API_BASE=/api
VITE_PROXY_TARGET=http://127.0.0.1:8000   # 关掉 mock 时代理到哪
```

接 B 的服务的步骤：

1. 在仓库根目录起后端：`python -m uvicorn api.main:app --port 8000`；
2. 把 `VITE_USE_MOCK` 改成 `false`，重启 dev server（改 `.env` 不会热更新）；
3. 打开页面，右上角标签应变成「真实接口」；
4. 如果字段对不上，把 Network 里的响应和 `src/api/types.ts` 比一下，差异改在 `src/adapter/student.ts`。

改完之后建议再跑一遍 `pnpm typecheck`，`data` 为 null 的分支最容易漏。

### 3.1 离线演示版（静态部署用）

GitHub Pages 只托管静态文件，跑不了 FastAPI，所以静态构建的数据不是随手编的 mock，而是**从仓库里的 `college_growth.db` 导出的真实结果**：

```bash
cd frontend
python scripts/export_static_data.py     # 生成 public/data/core.json、details.json
pnpm build:pages                          # 读 .env.pages，产物在 dist/
```

导出脚本复用 B 的 `metrics/` 和 `api/repository.py`，同一个 `as_of` 下算出来的数值与本地起 FastAPI 完全一致。两个文件分工：

| 文件 | 内容 | 大小 |
| --- | --- | --- |
| `public/data/core.json` | 筛选枚举、500 个学生的画像与预警原因 | 约 470 KB |
| `public/data/details.json` | 每个学生的成绩/消费/借阅/运动明细 | 约 1.2 MB |

`details.json` 只在进入画像页时才请求，列表页和群体分析页不用等它。这两个文件是构建产物，已加进 `frontend/.gitignore`。

浏览器这边由 `src/api/static-data.ts` 按 `api/main.py` 的语义做筛选、分页和聚合（包括「全维度无证据不参与均分」「预警按综合分升序」「专业按码点排序」这些细节），所以页面上看到的数字和真接口对得上。

对应三个开关（`.env.pages` 里已经写好）：

| 变量 | 值 | 作用 |
| --- | --- | --- |
| `VITE_MOCK_INLINE` | `true` | 用 axios 适配器接管请求，交给 `static-data.ts` |
| `VITE_USE_MOCK` | `false` | 静态部署不需要 Vite 中间件，关掉 |
| `VITE_BASE` | `/<仓库名>/` | GitHub Pages 项目页挂在子路径下，资源必须按这个前缀加载 |

`mock/` 目录只服务本地开发（`pnpm dev`），静态构建不再引用它：产物里只有一个独立的 `offline-*.js`，正常构建不会打进主包。

页面右上角的标签会显示「离线演示」，与「Mock 数据」「真实接口」区分开。

> 数据不是实时的：导出时刻的库快照。A 重新生成数据后，需要重新导出并提交，或者等 CI 重新构建。

### 3.2 GitHub Pages

仓库里已经有 `.github/workflows/pages.yml`：`main` 上**任何**推送都会重新导出数据并构建部署（A 只改数据库、不碰前端也能更新线上），也可以在 Actions 页手动跑一次。非 `main` 分支不触发，因为 `github-pages` 环境只允许默认分支部署。

**首次使用需要在仓库里开一次开关**（有仓库写权限的人操作）：

1. Settings → Pages → Build and deployment → Source 选 **GitHub Actions**；
2. 推送或手动触发一次工作流；
3. 部署完成后地址是 `https://<用户名>.github.io/college-student-growth-portrait-visualization/`。

注意两点：

- 部署的是**演示版**，数据是构建时从 `college_growth.db` 导出的静态快照，不是实时数据库；正式联调验收仍要在本机起 FastAPI；
- 工作流里的 `VITE_BASE` 用的是 `github.event.repository.name`，仓库改名不用改代码。

### 3.3 构建体积与按需引入

首版把 Element Plus 和 ECharts 整包引入，压缩后各 336 KB / 343 KB，加上数据文件，新设备第一次打开要下近 800 KB，校园网下经常要十几秒。现在两项都改成按需：

| 依赖 | 做法 | 结果（gzip） |
| --- | --- | --- |
| Element Plus | `unplugin-vue-components` + `unplugin-auto-import` 按需注册，模板里照常写 `<el-table>`，不用手动 import | 约 172 KB，CSS 约 15 KB |
| ECharts | `src/plugins/echarts.ts` 里只 `use()` 用到雷达/柱/折线/饼和 tooltip/grid/legend/markLine | 约 189 KB |

使用上的两个约定：

- **新增 Element Plus 组件不用 import**，模板里写标签就行，`components.d.ts` 会自动补类型；`v-loading` 这类指令由 resolver 的 `directives: true` 处理。全局中文文案靠 `App.vue` 里的 `<el-config-provider :locale="zhCn">`，不再有 `app.use(ElementPlus)`。
- **新增图表类型要去 `src/plugins/echarts.ts` 里补一段 `echarts.use([...])`**，否则运行时会报“未注册的图表类型”。

## 4 v0.2 对齐记录（2026-12-04）

契约从 v0.1 升到 v0.2，前端跟着改的地方：

| 契约变化 | 前端改动 | 文件 |
| --- | --- | --- |
| 画像新增 `as_of`、`metric_version` | 类型补字段；页面顶部显示「数据截至」，版本号留在视图模型里备用 | `types.ts`、`adapter/student.ts`、`StudentPortrait.vue` |
| 画像新增 `missing_metrics` | 指标条灰色显示、数值显示 `—`；雷达图剔除缺失维度；补充说明文案 | `adapter/student.ts`、`StudentPortrait.vue` |
| 三个 analytics 接口支持筛选 | 群体分析页加筛选栏，三个请求都带参数 | `api/index.ts`、`GroupOverview.vue` |
| 年级按入学日期与参考日期计算 | 废弃 `(今年 - 入学年份)`，改成按 9 月切换学年的算法 | `adapter/student.ts`、`mock/dataset.ts` |
| 无证据维度不参与综合分 | mock 按剩余权重重新归一，并给出 `missing_metrics` | `mock/dataset.ts` |
| 分页参数 `page_size` 1–100，非法返回 422 | mock 补参数校验；页面只提供 10/20/50 | `mock/handlers.ts` |
| 空明细返回空数组、课程名为空串 | 图表改为按空数组显示空状态；峰值/短板课程为空时显示 `—` | 三个页面 |
| 错误响应带中文 `message` | `request.ts` 优先取响应体里的 message，取不到才退回状态码 | `src/api/request.ts` |

顺带修掉的问题：

| 问题 | 原因 | 修法 |
| --- | --- | --- |
| 分数显示成「67.」换行「2」 | 分数字段宽度 26px 装不下一位小数 | 列宽改 34px 并禁止换行 |
| 平均综合分显示 `62.62` | 接口返回两位小数，页面直接插值 | 加 `scoreText()` 统一留一位 |
| 学生列表能点排序但只排当前页 | 接口没有 `sort` 参数，Element Plus 排的是本地 10 条 | 去掉列上的 `sortable`，等接口支持再加 |
| 群体分析副标题写死「100 名学生」 | 早期 mock 只有 100 人 | 改成读 `overview.students`（真实库 500 人） |
| 查无此人时只显示一行状态码 | `request.ts` 把 404 的 message 吃掉了 | 优先透传后端 message；画像页改成 `el-result` 带「重新加载」 |
| 预警名单上百条把页面撑得很长 | 接口不分页 | 表格 `max-height="420"` 内部滚动 |

## 5 联调清单

对着接口一条条过，勾完基本就能交付：

- [ ] `meta/filters` 的专业/年级/性别能正常出现在下拉框，包含「已毕业」这类实际存在的值
- [ ] `students` 分页、筛选、关键字组合查询结果正确，翻页后筛选条件不丢
- [ ] 列表点进画像，学号、姓名、专业与列表一致
- [ ] 画像六个维度与雷达图一致，缺失维度为灰色且不进雷达
- [ ] 成绩趋势、消费结构、作息分布、借阅、运动五块不是白屏
- [ ] 消费与阅读概览中的金额、天数、百分比格式正常
- [ ] 群体分析四个 KPI 与 `overview` 返回一致
- [ ] 群体分析改筛选后三块数据同时变化
- [ ] 查一个不存在的学号，页面显示「学生不存在」而不是 404 状态码
- [ ] 停掉后端刷新页面，页面给出可读的失败提示和重试入口

## 6 常见问题

**端口被占用**：`pnpm dev --port 5174`。注意改端口后 mock 里没有硬编码地址，不用动代码。

**图表白屏**：ECharts 在容器高度为 0 时不渲染。新加图表时给 `ChartCard` 传 `height`，或者让外层容器有确定高度。

**改了 mock 数据不生效**：mock 数据在模块加载时生成一次，改 `dataset.ts` 需要重启 dev server。

**改了字段类型报一堆错**：先改 `src/api/types.ts`，再改 `adapter/student.ts`，最后 `pnpm typecheck` 看还漏哪。

**后端返回的分数是 69.57 这类小数**：显示用 `scoreText()`，不要直接插值，也不要在适配层四舍五入——展示精度和计算精度分开。

**页面右上角标签是「Mock 数据」但想看真接口**：检查 `.env.development` 的 `VITE_USE_MOCK`，改完要重启。

## 7 待办

- [ ] 后端加登录后，`request.ts` 统一加凭证，路由加守卫，未登录跳登录页
- [ ] 契约支持 `sort` 后，把列表的综合成长分排序接上
- [ ] 预警名单接口支持分页，前端换 `el-pagination`
- [ ] 学生对比页：同一专业两名学生的六维雷达叠加
- [ ] 画像页导出 PNG / PDF，答辩演示用
