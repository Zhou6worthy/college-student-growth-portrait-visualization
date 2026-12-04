# 前端（成员 C 负责区域）

大学生成长画像与可视化系统的展示层。默认连本地 mock，B 的接口起来之后只改一个环境变量就能切过去。

## 技术栈

| 用途 | 选型 |
| --- | --- |
| 框架 | Vue 3 + `<script setup>` + TypeScript |
| 构建 | Vite 6 |
| 组件库 | Element Plus |
| 图表 | ECharts 5 |
| 请求 | Axios |
| 路由 | Vue Router 4（hash 模式） |

没有引 Pinia：本层没有跨页面共享的全局状态，筛选条件放在页面自己的 `reactive` 里就够了。

## 目录

```
frontend/
├── mock/                  # 本地接口，切真接口后可以整个删掉
│   ├── dataset.ts         # 100 个学生的 5 张表 + 六维指标
│   ├── handlers.ts        # 路径 → 数据
│   └── plugin.ts          # 挂进 Vite 的中间件
├── src/
│   ├── api/               # 接口契约、请求封装、10 个接口函数
│   ├── adapter/           # snake_case → camelCase，年级与等级派生
│   ├── components/        # BaseChart / ChartCard / StatCard
│   ├── composables/       # useAsync：loading / error / data
│   ├── constants/         # 中文枚举、等级配色、色板
│   ├── layouts/           # 顶栏 + 内容容器
│   ├── router/            # 3 条路由
│   ├── styles/            # 设计变量与通用卡片
│   └── views/             # 学生列表 / 个体画像 / 群体分析
└── vite.config.ts
```

## 运行

```bash
pnpm install
pnpm dev        # http://127.0.0.1:5173
pnpm build      # 先类型检查再打包到 dist/
pnpm preview    # 预览 dist，mock 仍然可用
```

## 数据源

`.env.development` / `.env.production`：

```bash
VITE_USE_MOCK=true                        # true 用 mock，false 走真接口
VITE_API_BASE=/api
VITE_PROXY_TARGET=http://127.0.0.1:8000   # 关掉 mock 时代理到哪
```

切真接口：把 `VITE_USE_MOCK` 改成 `false`，确认后端跑在 `VITE_PROXY_TARGET` 上，重启 dev server，页面右上角标签会从「Mock 数据」变成「真实接口」。

## 静态部署（离线演示版）

没有后端的环境（GitHub Pages、任意静态托管）用这个构建：数据在构建时从 `college_growth.db` 导出，浏览器内直接读 JSON，不经过 `/api`。

```bash
python scripts/export_static_data.py   # 生成 public/data/*.json（复用的 B 的 metrics 计算）
pnpm build:pages                       # 读 .env.pages，产物在 dist/
```

`VITE_MOCK_INLINE=true` 是开关，`VITE_BASE` 控制资源前缀（项目页要写 `/<仓库名>/`）。推送后由 `.github/workflows/pages.yml` 自动导出数据并部署——CI 里已经串好这两步，本地不改数据只改代码时可以只跑 `pnpm build:pages`（会沿用上次导出的 JSON）。首次需要在仓库 Settings → Pages 里把 Source 选成 **GitHub Actions**。细节见 `docs/frontend_dev.md` 的 3.1、3.2 节。

右上角标签这时显示「离线演示」，提醒看的人这是导出时刻的数据快照。

## 页面与接口

| 页面 | 路由 | 接口 |
| --- | --- | --- |
| 学生列表 | `#/students` | `meta/filters`、`students` |
| 个体画像 | `#/students/:id` | `portrait`、`scores`、`consume`、`library`、`sport` |
| 群体分析 | `#/overview` | `analytics/overview`、`analytics/majors`、`analytics/alerts` |

接口定义见仓库根目录 `docs/api_contract.md`（v0.2）。设计说明与联调步骤见 `docs/frontend_design.md`、`docs/frontend_dev.md`。

## 一次请求怎么走

以个体画像页为例：

```
StudentPortrait.vue
  └─ useAsync(loader)            统一 loading / error
       └─ api.getPortrait(id)    只在这里写 url
            └─ request()         拆 {code, message, data}，非 0 抛异常
                 └─ /api/students/20260006/portrait
       └─ toPortrait(raw)        适配层：snake_case → camelCase
  └─ computed(() => option)      生成 ECharts 配置
       └─ <BaseChart :option>    初始化 / resize / dispose
```

## 踩过的坑

- **端口被占用**：`pnpm dev --port 5174`，mock 里没有硬编码地址，改端口不用动代码。
- **图表白屏**：容器高度为 0 时 ECharts 不渲染，新加图记得给 `ChartCard` 传 `height`。
- **改 mock 不生效**：数据集在模块加载时生成一次，改 `dataset.ts` 要重启 dev server。
- **分数字段**：接口返回两位小数（69.57），显示统一用 `scoreText()` 留一位，别在适配层提前四舍五入。
- **中文乱码**：Windows 终端先 `chcp 65001`，或在 VSCode 里把默认编码设成 UTF-8。

## 还没做的

- [ ] 登录与路由守卫（接口层目前没有鉴权）
- [ ] 列表按综合分/学业分排序（契约里没有 `sort` 参数）
- [ ] 预警名单接口分页
- [ ] 学生对比页、图表导出
