"""Calculations documented in docs/metrics.md. Inputs are dictionary rows."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from math import isfinite
from statistics import mean

METRIC_VERSION = "v2"

METRICS = (
    ("academic", "学业表现", 0.40, "各课程历史均分的等权平均"),
    ("reading", "阅读素养", 0.12, "按已完成学年的年均借阅评分，8本/学年为满分参考"),
    ("sport", "运动健康", 0.12, "近90天累计运动1800分钟为满分参考"),
    ("routine", "作息规律", 0.12, "早餐消费日覆盖率与非夜宵占比的加权分"),
    ("consumption", "消费理性", 0.12, "正餐、水果和日用品占消费金额的比例"),
    ("diversity", "生活丰富度", 0.12, "近90天消费地点、消费品类和运动类型的次数分布均衡度"),
)


def average(values):
    values = list(values)
    return round(mean(values), 2) if values else 0


def grade(enrollment_date, as_of):
    enrolled = date.fromisoformat(enrollment_date)
    if enrolled > as_of:
        return "未入学"
    academic_year = lambda d: d.year - (d.month < 9)
    year = academic_year(as_of) - academic_year(enrolled) + 1
    return ("大一", "大二", "大三", "大四")[year - 1] if year <= 4 else "已毕业"


YEAR_LABELS = ("大一", "大二", "大三", "大四")


def academic_year_number(enrollment_date, ref):
    """以入学学年为 1，返回 ref 所在的学年编号。"""
    enrolled = date.fromisoformat(enrollment_date)
    academic_year = lambda d: d.year - (d.month < 9)
    return academic_year(ref) - academic_year(enrolled) + 1


def academic_year_bounds(enrollment_date, year):
    """返回第 year 学年的 [9/1, 次年 8/31]。"""
    enrolled = date.fromisoformat(enrollment_date)
    start_year = enrolled.year - (enrolled.month < 9) + year - 1
    return date(start_year, 9, 1), date(start_year + 1, 8, 31)


def student_end_date(student, as_of):
    """学生有效结束日：在读生到 as_of，毕业生到第四学年 6 月 30 日。"""
    enrolled = date.fromisoformat(student["enrollment_date"])
    start_year = enrolled.year - (enrolled.month < 9)
    return min(as_of, date(start_year + 4, 6, 30))


def basic_info(student):
    return {
        "student_id": student["student_id"], "name": student["name"],
        "gender": student["gender"], "major": student["major"],
        "enroll_year": date.fromisoformat(student["enrollment_date"]).year,
        "enroll_date": student["enrollment_date"],
    }


def grouped_values(rows, key, value):
    groups = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row[value])
    return [{"label": label, "value": average(values)} for label, values in sorted(groups.items())]


def counts(rows, field):
    counter = Counter(row[field] for row in rows)
    return [{"label": key, "value": value} for key, value in sorted(counter.items(), key=lambda p: (-p[1], p[0]))]


def _balanced_diversity(rows, field, category_limit):
    """Normalized Simpson diversity: repeated records in one category do not add breadth."""
    counts = Counter(row[field] for row in rows)
    total = sum(counts.values())
    if not total:
        return 0
    # Do not exceed 100 if the source taxonomy grows beyond its current reference.
    return min((1 - sum(n * n for n in counts.values()) / (total * total)) / (1 - 1 / category_limit), 1)


def calculate(student, records, as_of):
    """Return portrait, four chart details and alert reason for one student.

    records: score/consume/library/sport lists using A's field names.
    as_of: datetime.date, inclusive end of the observation window.
    """
    date_fields = {"score": "exam_date", "consume": "consume_time", "library": "borrow_date", "sport": "sport_time"}
    numeric_fields = {"score": (("score", 100),), "consume": (("amount", None),),
                      "library": (), "sport": (("duration_minutes", None), ("calories", None))}
    for key, field in date_fields.items():
        for row in records.get(key, []):
            datetime.fromisoformat(row[field])
            for name, upper in numeric_fields[key]:
                number = float(row[name])
                if not isfinite(number) or number < 0 or (upper is not None and number > upper):
                    raise ValueError(f"Invalid {key}.{name}")
            if key == "library" and row["return_date"] and date.fromisoformat(row["return_date"]) < date.fromisoformat(row[field]):
                raise ValueError("Return date precedes borrowing date")
    filtered = {
        key: [r for r in records.get(key, []) if date.fromisoformat(r[field][:10]) <= as_of]
        for key, field in date_fields.items()
    }
    score, consume, library, sport = (filtered[k] for k in date_fields)
    courses = sorted(grouped_values(score, "course_name", "score"), key=lambda p: (-p["value"], p["label"]))
    score_months = [dict(r, month=r["exam_date"][:7]) for r in score]
    scores_detail = {
        "trend": grouped_values(score_months, "month", "score"), "courses": courses,
        "best_course": courses[0]["label"] if courses else "",
        "weak_course": courses[-1]["label"] if courses else "",
    }

    daily = {r["consume_time"][:10] for r in consume}
    # “非餐饮”是超市日用品，不参与早餐/夜宵这类餐次率
    meal_consume = [r for r in consume if r["meal_type"] != "非餐饮"]
    meal_days = {r["consume_time"][:10] for r in meal_consume}
    breakfast_days = {r["consume_time"][:10] for r in meal_consume if r["meal_type"] == "早餐"}
    breakfast_rate = len(breakfast_days) / len(meal_days) if meal_days else 0
    night_rate = sum(r["meal_type"] == "夜宵" for r in meal_consume) / len(meal_consume) if meal_consume else 0
    amounts = defaultdict(lambda: Decimal(0))
    category_counts = Counter()
    hours = Counter()
    for row in consume:
        amounts[row["item_category"]] += Decimal(str(row["amount"]))
        category_counts[row["item_category"]] += 1
        hours[int(row["consume_time"][11:13])] += 1
    total_amount = sum(amounts.values(), Decimal(0))
    span = (date.fromisoformat(max(daily)) - date.fromisoformat(min(daily))).days + 1 if daily else 1
    # 稀疏流水下，按“首尾自然日”会把没消费的日子也算进分母；
    # 同时给出有消费日日均和覆盖天数，页面据此区分两种口径。
    avg_daily_active = round(float(total_amount) / len(daily), 2) if daily else 0
    consume_detail = {
        "structure": [{"label": k, "value": category_counts[k], "amount": float(v)} for k, v in sorted(amounts.items())],
        "hourly": [{"label": str(i), "value": hours[i]} for i in range(24)],
        "summary": {
            "avg_daily": round(float(total_amount) / span, 2), "total_amount": float(total_amount),
            "record_count": len(consume), "breakfast_rate": round(breakfast_rate, 4), "night_rate": round(night_rate, 4),
            "avg_daily_active": avg_daily_active, "days_with_consume": len(daily),
            "span_days": span, "coverage_rate": round(len(daily) / span, 4) if daily else 0,
        },
    }
    end = student_end_date(student, as_of)
    returned_days = [
        (date.fromisoformat(r["return_date"]) - date.fromisoformat(r["borrow_date"])).days
        for r in library if r["return_date"] and date.fromisoformat(r["return_date"]) <= as_of
    ]
    annual_counts = defaultdict(int)
    for row in library:
        borrow = date.fromisoformat(row["borrow_date"])
        year = academic_year_number(student["enrollment_date"], borrow)
        if 1 <= year <= 4:
            annual_counts[year] += 1

    completed_years = [
        year for year in range(1, 5)
        if academic_year_bounds(student["enrollment_date"], year)[1] <= as_of
    ]
    annual = [
        {
            "label": YEAR_LABELS[year - 1],
            "count": annual_counts[year],
            "score": round(min(annual_counts[year] / 8, 1) * 100, 2),
        }
        for year in completed_years
    ]
    annual_avg = average(item["count"] for item in annual)
    reading_score = average(item["score"] for item in annual) if annual else 0
    recent_total = sum(
        1 for row in library
        if date.fromisoformat(row["borrow_date"]) >= end - timedelta(days=89)
    )
    library_detail = {
        "top": counts(library, "book_name"), "total": len(library), "avg_days": average(returned_days),
        "recent_total": recent_total, "window_days": 90,
        "annual": annual, "completed_years": len(annual), "annual_avg": annual_avg,
    }

    sport_start = end - timedelta(days=89)
    sport_window = [
        row for row in sport
        if sport_start <= date.fromisoformat(row["sport_time"][:10]) <= end
    ]
    consume_window = [
        row for row in consume
        if sport_start <= date.fromisoformat(row["consume_time"][:10]) <= end
    ]
    weeks = [0] * 13
    for row in sport_window:
        day = date.fromisoformat(row["sport_time"][:10])
        index = (day - sport_start).days // 7
        if 0 <= index < 13:
            weeks[index] += row["duration_minutes"]
    sport_detail = {
        "types": counts(sport_window, "sport_type"),
        "total_minutes": sum(r["duration_minutes"] for r in sport_window),
        "total_calories": sum(r["calories"] for r in sport_window),
        "weekly": [{"label": f"第{i + 1}周", "value": v} for i, v in enumerate(weeks)],
        "window_days": 90,
    }
    living_amount = sum((amounts[k] for k in ("正餐", "水果", "日用品")), Decimal(0))
    values = {
        "academic": average(c["value"] for c in courses),
        "reading": reading_score,
        "sport": sum(weeks) / 1800 * 100,
        "routine": 100 * (0.7 * breakfast_rate + 0.3 * (1 - night_rate)) if meal_consume else 0,
        "consumption": float(living_amount / total_amount) * 100 if total_amount else 0,
        "diversity": 100 / 3 * (
            _balanced_diversity(consume_window, "location", 6)
            + _balanced_diversity(consume_window, "item_category", 5)
            + _balanced_diversity(sport_window, "sport_type", 5)
        ),
    }
    available = {
        "academic": bool(score), "reading": bool(library) and bool(annual), "sport": bool(sport),
        "routine": bool(meal_consume), "consumption": bool(consume), "diversity": bool(consume_window or sport_window),
    }
    dimensions = [
        {"key": key, "label": label, "value": round(max(0, min(100, values[key])), 2), "desc": desc}
        for key, label, _, desc in METRICS
    ]
    weight = sum(w for key, _, w, _ in METRICS if available[key])
    total = round(sum(m["value"] * spec[2] for m, spec in zip(dimensions, METRICS) if available[m["key"]]) / weight, 2) if weight else 0
    level = next((label for threshold, label in [(80, "优秀"), (70, "良好"), (60, "合格"), (0, "待提升")] if total >= threshold)) if weight else "暂无数据"
    tags = []
    for match, label in [
        (values["academic"] >= 80, "学业稳定"), (values["reading"] >= 80, "阅读爱好者"),
        (values["sport"] >= 80, "运动达人"), (breakfast_rate >= 0.6 and night_rate <= 0.1, "晨型作息"),
    ]:
        if match:
            tags.append(label)
    reasons = []
    if any(c["value"] < 60 for c in courses):
        reasons.append("学业预警")
    if weight and total < 60:
        reasons.append("综合分偏低")
    # 严格阈值：有运动证据且近90天运动分 < 20 才单独报运动不足
    if available["sport"] and values["sport"] < 20:
        reasons.append("运动不足预警")
    return {
        "portrait": {"basic": basic_info(student), "total_score": total, "level": level, "tags": tags,
                     "metrics": dimensions, "missing_metrics": [key for key in values if not available[key]],
                     "as_of": as_of.isoformat(), "metric_version": METRIC_VERSION},
        "scores": scores_detail, "consume": consume_detail, "library": library_detail,
        "sport": sport_detail, "reason": " / ".join(reasons),
    }


def summarize_group(results):
    portraits = [r["portrait"] for r in results]
    return {
        "students": len(results),
        "avg_score": average(p["total_score"] for p in portraits if len(p["missing_metrics"]) < len(METRICS)),
        "avg_metrics": [
            {"label": label, "value": average(p["metrics"][i]["value"] for p in portraits if key not in p["missing_metrics"])}
            for i, (key, label, _, _) in enumerate(METRICS)
        ],
    }
