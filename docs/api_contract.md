# 前端接口清单（v0.2，成员 B 已实现）

> 2026-11-12：保留下述 10 个接口及 JSON 字段。实现、启动、错误码与指标口径见
> [成员 B 交付说明](member_b_delivery.md) 和 [指标口径](metrics.md)。
> 后端采用 FastAPI，默认端口 8000，统一 `{code, message, data}`。
> 六维顺序与本契约一致，学业权重 40%，其他维度各 12%。
> `student_id` 为数据字典中的 TEXT 学号；专业、性别枚举按数据库实际值返回，不改写 A 的原始值。
> 本文示例仅说明结构，示例数字不构成计算公式。

### v0.2 补充约定

- 学生列表和三个 analytics 接口均支持 `major`、`grade`、`gender`、`keyword` 筛选，语义相同。
- `page_size` 为 1–100，`page` ≥ 1；无效参数返回 HTTP/code 422。未知筛选值返回空集合。
- 默认按学号升序，预警按综合分升序，同分按学号升序。
- 无明细记录时，数组为空，计数为 0，课程名/专业名为 `""`；消费小时仍有 24 项，运动周仍有 8 项。
- 无证据的维度显示 0，同时画像增加 `missing_metrics`（key 数组），综合分只按有证据维度重新归一权重；全部无证据时综合分为 0、等级为 `暂无数据`，不触发低分预警。
- 画像增加 `as_of`、`metric_version`；详情与画像采用相同参考日期。`as_of` 由服务端 `GROWTH_AS_OF` 配置，默认服务器当天。
- 年级按入学日期与参考日期计算学年（每年 9 月切换）；超出大四为 `已毕业`，尚未入学为 `未入学`，筛选枚举按实际存在值返回。
- 学业 `trend` 按考试月份聚合；无学期字段，不推断学期。运动 8 周是截至参考日期的最近 56 天，最旧为第 1 周，不足周补 0。
- API 只读已存在 SQLite；缺失数据库/表/字段或损坏数据返回 HTTP/code 503，不自动建空库，也不返回伪造 mock。
- 本接口用于本机课程联调，无登录和个体授权控制；默认仅绑定 `127.0.0.1`。

| HTTP / code | 含义 |
| --- | --- |
| 0（HTTP 200） | 成功 |
| 404 | 学生或路由不存在 |
| 422 | 参数校验失败 |
| 503 | 数据库未就绪或数据不符合字典 |
| 500 | 其他服务端异常 |

> 提出方：C（前端展示层）　接收方：B（指标与接口层）
> 用途：前端按这份契约先在 mock 上开发，B 按这份契约实现 `api/`；字段有异议请直接在群里改这一份，改完同步版本号。

## 一、通用约定

| 项目 | 约定 | 说明 |
| --- | --- | --- |
| 前缀 | `/api` | 前端通过 `VITE_API_BASE` 配置，联调时用 vite proxy 转发 |
| 方法 | 全部 `GET` | 目前只有查询，没有写操作 |
| 编码 | UTF-8，`application/json` | |
| 字段命名 | 英文小写 + 下划线（`total_score`） | 与 A 的数据字典保持一致 |
| 日期 | `YYYY-MM-DD`；日期时间 `YYYY-MM-DD HH:mm:ss` | 不用时间戳 |
| 分页 | `page` 从 **1** 开始，`page_size` 默认 10 | |
| 空值 | 返回空数组 `[]`，不要返回 `null` | 前端按空数组渲染「暂无数据」 |

### 统一返回结构

```json
{ "code": 0, "message": "ok", "data": {} }
```

- `code = 0` 表示成功，其他值为失败；
- 失败时 `data` 为 `null`，`message` 写一句能直接展示给用户的中文；
- 前端约定错误码：`404` 资源不存在，`500` 服务端异常。

---

## 二、接口总表

| # | 接口 | 用途 | 优先级 |
| --- | --- | --- | --- |
| 1 | `GET /api/meta/filters` | 筛选下拉框枚举 | P0 |
| 2 | `GET /api/students` | 学生分页列表 | P0 |
| 3 | `GET /api/students/{id}/portrait` | 基本画像 + 六维指标 | P0 |
| 4 | `GET /api/students/{id}/scores` | 学业明细 | P0 |
| 5 | `GET /api/students/{id}/consume` | 消费明细 | P1 |
| 6 | `GET /api/students/{id}/library` | 借阅明细 | P1 |
| 7 | `GET /api/students/{id}/sport` | 运动明细 | P1 |
| 8 | `GET /api/analytics/overview` | 群体总览 KPI | P1 |
| 9 | `GET /api/analytics/majors` | 专业维度对比 | P1 |
| 10 | `GET /api/analytics/alerts` | 预警名单 | P2 |

---

## 三、接口详情

### 1. 筛选枚举 `GET /api/meta/filters`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "majors": ["计算机科学与技术", "软件工程", "人工智能"],
    "grades": ["大一", "大二", "大三", "大四"],
    "genders": ["男", "女"]
  }
}
```

### 2. 学生列表 `GET /api/students`

查询参数（全部可选）：

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `major` | string | 专业全称 |
| `grade` | string | `大一` / `大二` / `大三` / `大四` |
| `gender` | string | `男` / `女` |
| `keyword` | string | 按姓名或学号模糊匹配 |
| `page` | int | 默认 1 |
| `page_size` | int | 默认 10 |

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "list": [
      {
        "student_id": "20230001",
        "name": "韩若曦",
        "gender": "女",
        "major": "网络空间安全",
        "enroll_year": 2023,
        "total_score": 71,
        "level": "良好",
        "academic": 83
      }
    ],
    "total": 100,
    "page": 1,
    "page_size": 10
  }
}
```

- `total_score`：综合成长分 0-100；
- `level`：`优秀`（≥80）/ `良好`（≥70）/ `合格`（≥60）/ `待提升`（<60）；
- `academic`：学业维度分，列表页用来排序。

### 3. 个体画像 `GET /api/students/{id}/portrait`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "basic": {
      "student_id": "20230001",
      "name": "韩若曦",
      "gender": "女",
      "major": "网络空间安全",
      "enroll_year": 2023,
      "enroll_date": "2023-09-04"
    },
    "total_score": 81,
    "level": "优秀",
    "tags": ["学业稳定", "阅读爱好者", "运动达人", "晨型作息"],
    "metrics": [
      { "key": "academic",    "label": "学业表现",   "value": 89, "desc": "各科成绩加权平均后的归一化得分" },
      { "key": "reading",     "label": "阅读素养",   "value": 79, "desc": "图书馆借阅册数与借阅频次的综合得分" },
      { "key": "sport",       "label": "运动健康",   "value": 83, "desc": "运动时长、频次与消耗热量的综合得分" },
      { "key": "routine",     "label": "作息规律",   "value": 78, "desc": "早餐覆盖率与夜宵占比折算的作息得分" },
      { "key": "consumption", "label": "消费理性",   "value": 66, "desc": "正餐、水果和日用品占消费金额的比例" },
      { "key": "diversity",   "label": "生活丰富度", "value": 71, "desc": "近90天消费地点、消费品类和运动类型的次数分布均衡度" }
    ]
  }
}
```

> **B 已确认**：沿用六个 `key` 及雷达图顺序，学业 40% + 其余各 12%。
> 正式公式见 `docs/metrics.md`，上方示例的 `desc` 为 C 的初稿，实际 API 返回已校准描述。
> A 的数据字典保留原始字段定义，计算口径单独维护，避免混淆。

### 4. 学业明细 `GET /api/students/{id}/scores`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "trend": [
      { "label": "2024-01", "value": 86 },
      { "label": "2024-06", "value": 86 },
      { "label": "2025-01", "value": 89 }
    ],
    "courses": [
      { "label": "计算机网络", "value": 92 },
      { "label": "高等数学", "value": 78 }
    ],
    "best_course": "计算机网络",
    "weak_course": "高等数学"
  }
}
```

- `trend`：按学期聚合的平均分，`label` 用 `YYYY-MM`（考试月份）；
- `courses`：各课程平均分，前端按分数降序展示。

### 5. 消费明细 `GET /api/students/{id}/consume`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "structure": [
      { "label": "正餐", "value": 66, "amount": 1113.8 },
      { "label": "饮品", "value": 12, "amount": 191.7 }
    ],
    "hourly": [{ "label": "0", "value": 0 }, { "label": "12", "value": 8 }],
    "summary": {
      "avg_daily": 14.37,
      "avg_daily_active": 23.45,
      "days_with_consume": 49,
      "span_days": 80,
      "coverage_rate": 0.6125,
      "total_amount": 1149.2,
      "record_count": 82,
      "breakfast_rate": 0.51,
      "night_rate": 0.08
    }
  }
}
```

- `structure[].value` 是次数，`amount` 是金额；
- `hourly` 固定 24 项，`label` 为 `"0"`…`"23"`；
- `breakfast_rate` / `night_rate` 为 0-1 的小数；分母只统计餐饮记录，`meal_type = 非餐饮` 的日用品不参与；
- `avg_daily` 按首尾自然日算，`avg_daily_active` 按有消费日算；`coverage_rate` 为有消费日占比，页面应用它提示记录稀疏。

### 6. 借阅明细 `GET /api/students/{id}/library`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "top": [{ "label": "百年孤独", "value": 2 }, { "label": "机器学习", "value": 1 }],
    "total": 11,
    "avg_days": 16,
    "recent_total": 3,
    "window_days": 90,
    "annual": [
      { "label": "大一", "count": 4, "score": 50 },
      { "label": "大二", "count": 5, "score": 62.5 }
    ],
    "completed_years": 2,
    "annual_avg": 4.5
  }
}
```

- `annual` 只包含已完成学年；`recent_total` 为近 90 天借阅；阅读分取 `annual[].score` 的平均。

### 7. 运动明细 `GET /api/students/{id}/sport`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "types": [{ "label": "健身", "value": 9 }, { "label": "跑步", "value": 4 }],
    "total_minutes": 998,
    "total_calories": 7887,
    "weekly": [{ "label": "第1周", "value": 0 }, { "label": "第2周", "value": 120 }],
    "window_days": 90
  }
}
```

- `weekly` 固定 13 项，`label` 用 `第1周`…`第13周`；`total_minutes` / `total_calories` / `types` 都是近 90 天口径。

### 8. 群体总览 `GET /api/analytics/overview`

```json
{
  "code": 0,
  "message": "ok",
  "data": {
    "students": 100,
    "avg_score": 68,
    "alert_count": 16,
    "top_major": "计算机科学与技术",
    "avg_metrics": [
      { "label": "学业表现", "value": 65 },
      { "label": "阅读素养", "value": 70 }
    ]
  }
}
```

### 9. 专业对比 `GET /api/analytics/majors`

```json
{
  "code": 0,
  "message": "ok",
  "data": [
    {
      "major": "计算机科学与技术",
      "students": 23,
      "avg_score": 71,
      "dims": [
        { "label": "学业表现", "value": 68 },
        { "label": "阅读素养", "value": 73 }
      ]
    }
  ]
}
```

- `dims` 顺序与画像页 `metrics` 一致，前端据此算「优势维度 / 短板维度」。

### 10. 预警名单 `GET /api/analytics/alerts`

```json
{
  "code": 0,
  "message": "ok",
  "data": [
    {
      "student_id": "20250087",
      "name": "田泽宇",
      "major": "人工智能",
      "total_score": 51,
      "level": "待提升",
      "reason": "学业预警 / 综合分偏低"
    }
  ]
}
```

- 按 `total_score` 升序（最需要干预的排前面）；
- `reason` 多个原因用 ` / ` 连接，最多三个：学业预警、综合分偏低、运动不足预警。

---

## 四、联调约定

1. **端口**：建议 B 的服务跑在 `127.0.0.1:8000`，前端把 `VITE_USE_MOCK` 改成 `false` 后走 vite proxy；
2. **CORS**：开发期用 proxy 可以不管跨域；如果 B 直接暴露端口，需要允许 `http://127.0.0.1:5173`；
3. **mock**：C 可按这份契约或 `api_examples.json` 开发 mock；当前集成分支不含 `frontend/`，B 的交付不代表前端页面已联调通过；
4. **变更流程**：字段有变动先改这份文档、在群里说一声，再动代码（避免前端白改）。

## 五、对齐结果（2026-11-12）

| # | 问题 | 结果 |
| --- | --- | --- |
| 1 | 六维指标的口径与权重 | 已实现，见 metrics.md，展示参数待三方课程验收 |
| 2 | 是否统一返回 `{code, message, data}` | 是 |
| 3 | 后端框架与端口 | FastAPI / 8000 |
| 4 | `student_id` 是学号还是流水号、类型 | 按 A 字典，TEXT 学号 |
| 5 | 中文枚举是否固定 | 按数据库原值，筛选从 meta 获取 |
| 6 | `data_dictionary.md` 的产出时间 | dev 已提供，B 已按五表字段接入 |

## 六、变更记录

| 版本 | 日期 | 变更内容 | 修改人 |
| --- | --- | --- | --- |
| v0.1 | 2026-11-06 | 首版，10 个接口 | C |
| v0.2 | 2026-11-12 | 实现全部10接口；明确公式、日期、筛选、空数据和错误码 | B |
