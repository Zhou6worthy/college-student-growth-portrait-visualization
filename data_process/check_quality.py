"""数据质量检测：只读 SQLite，输出可直接贴进报告的问题清单。

用法（仓库根目录执行）：
    python data_process/check_quality.py
    python data_process/check_quality.py --as-of 2026-12-04
    python data_process/check_quality.py --json
    python data_process/check_quality.py --strict   # 有警告也返回 1，适合 CI

设计原则：
- 错误（error）= 违反数据字典/外键/时间边界，必须修；
- 警告（warning）= 数据真实性与覆盖度问题，不阻断入库，但会让指标失真；
- 检测只读，不修改 college_growth.db。
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "college_growth.db"

TABLES = {
    "score": "score_record",
    "consume": "consume_record",
    "library": "library_record",
    "sport": "sport_record",
}

COLUMNS = {
    "student_basic": {"student_id", "name", "gender", "major", "enrollment_date"},
    "score_record": {"record_id", "student_id", "name", "course_name", "score", "exam_date"},
    "consume_record": {
        "record_id", "student_id", "name", "amount", "consume_time",
        "location", "item_category", "meal_type",
    },
    "library_record": {"record_id", "student_id", "name", "book_name", "borrow_date", "return_date"},
    "sport_record": {
        "record_id", "student_id", "name", "sport_type", "duration_minutes",
        "calories", "sport_time",
    },
}

GENDERS = {"男", "女"}
CATEGORIES = {"正餐", "饮品", "零食", "日用品", "水果"}
MEALS = {"早餐", "午餐", "晚餐", "夜宵", "非餐饮"}
SPORT_TYPES = {"跑步", "篮球", "羽毛球", "游泳", "健身"}
MAJORS = {"计算机科学", "软件工程", "人工智能", "数据科学", "网络安全"}

# 餐次 × 品类 × 地点必须自洽，避免“晚餐吃日用品”“正餐只喝饮品”
MEAL_CATEGORIES = {
    "早餐": {"正餐", "饮品", "零食"},
    "午餐": {"正餐", "饮品", "零食", "水果"},
    "晚餐": {"正餐", "饮品", "零食", "水果"},
    "夜宵": {"正餐", "饮品", "零食", "水果"},
    "非餐饮": {"日用品"},
}
CATEGORY_LOCATIONS = {
    "正餐": {"一食堂", "二食堂", "三食堂"},
    "饮品": {"一食堂", "二食堂", "三食堂", "校园超市", "咖啡厅"},
    "零食": {"校园超市"},
    "水果": {"水果店"},
    "日用品": {"校园超市"},
}


@dataclass
class Finding:
    level: str
    check: str
    message: str
    count: int
    samples: list[str] = field(default_factory=list)


class Report:
    def __init__(self) -> None:
        self._groups: dict[tuple[str, str, str], Finding] = {}
        self.stats: dict = {}

    def add(self, level: str, check: str, message: str, rows: list[str]) -> None:
        if not rows:
            return
        key = (level, check, message)
        finding = self._groups.get(key)
        if finding is None:
            finding = Finding(level, check, message, 0, [])
            self._groups[key] = finding
        finding.count += len(rows)
        for row in rows:
            if len(finding.samples) < 5:
                finding.samples.append(str(row))

    @property
    def findings(self) -> list[Finding]:
        return list(self._groups.values())

    def error(self, check: str, message: str, rows: list[str]) -> None:
        self.add("error", check, message, rows)

    def warning(self, check: str, message: str, rows: list[str]) -> None:
        self.add("warning", check, message, rows)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "warning"]

    @property
    def passed(self) -> bool:
        return not self.errors


def as_date(value) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def as_number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def load(db_path: Path):
    conn = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        students = [dict(r) for r in conn.execute("SELECT * FROM student_basic ORDER BY student_id")]
        records = {
            key: [dict(r) for r in conn.execute(f"SELECT * FROM {table}")]
            for key, table in TABLES.items()
        }
    finally:
        conn.close()
    return students, records


def check_schema(db_path: Path, report: Report) -> bool:
    try:
        conn = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, timeout=5)
    except sqlite3.Error as exc:
        report.error("schema", f"无法打开数据库：{exc}", [str(db_path)])
        return False
    ok = True
    try:
        existing = {
            r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        for table, columns in COLUMNS.items():
            if table not in existing:
                report.error("schema", f"缺少数据表：{table}", [table])
                ok = False
                continue
            actual = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            missing = sorted(columns - actual)
            if missing:
                report.error("schema", f"{table} 缺少字段：{', '.join(missing)}", [table])
                ok = False
    finally:
        conn.close()
    return ok


def check_keys(students: list[dict], records: dict[str, list[dict]], report: Report) -> None:
    def duplicates(rows: list[dict], key: str) -> list[str]:
        counter = Counter(str(r.get(key)) for r in rows)
        return [f"{value}×{count}" for value, count in counter.items() if count > 1]

    report.error(
        "primary_key",
        "student_basic.student_id 重复",
        duplicates(students, "student_id"),
    )
    for key, rows in records.items():
        report.error(
            "primary_key",
            f"{TABLES[key]}.record_id 重复",
            duplicates(rows, "record_id"),
        )

    student_ids = {s["student_id"] for s in students}
    for key, rows in records.items():
        orphans = [r["student_id"] for r in rows if r["student_id"] not in student_ids]
        report.error(
            "foreign_key",
            f"{TABLES[key]} 存在找不到学生的孤儿记录",
            orphans,
        )

    # 同一学生同一门课同一考试日期只应有一条；同一时间同一地点的消费视为重复流水
    natural = {
        "score": ("student_id", "course_name", "exam_date"),
        "consume": ("student_id", "consume_time", "amount", "location"),
        "library": ("student_id", "book_name", "borrow_date"),
        "sport": ("student_id", "sport_time", "sport_type"),
    }
    for key, fields in natural.items():
        counter = Counter(tuple(str(r.get(f)) for f in fields) for r in records[key])
        dupes = [f"{' / '.join(k)}×{v}" for k, v in counter.items() if v > 1]
        report.warning(
            "natural_key",
            f"{TABLES[key]} 疑似重复业务记录（{', '.join(fields)}）",
            dupes,
        )


def check_students(students: list[dict], report: Report, as_of: date) -> None:
    for s in students:
        sid = s.get("student_id", "")
        name = str(s.get("name") or "")
        enrollment = as_date(s.get("enrollment_date"))
        if not sid:
            report.error("student_field", "学号为空", [name or "(无姓名)"])
        elif not (len(sid) == 8 and sid.isdigit()):
            report.warning("student_field", "学号不是 8 位数字（年份+4位流水）", [sid])
        elif enrollment and sid[:4] != str(enrollment.year):
            report.warning("student_field", "学号前四位与入学年份不一致", [f"{sid}/{s.get('enrollment_date')}"])
        if not name:
            report.error("student_field", "姓名为空", [sid])
        if s.get("gender") not in GENDERS:
            report.error("student_field", "性别不在 男/女 范围内", [f"{sid}:{s.get('gender')}"])
        if s.get("major") not in MAJORS:
            report.warning("student_field", "专业不在约定的五个专业内", [f"{sid}:{s.get('major')}"])
        if enrollment is None:
            report.error("student_field", "入学日期格式不是 YYYY-MM-DD", [f"{sid}:{s.get('enrollment_date')}"])
        elif (enrollment.month, enrollment.day) != (9, 2):
            report.error("student_field", "入学日期不是统一的 9 月 2 日", [f"{sid}:{enrollment}"])
        elif enrollment > as_of:
            report.warning("student_field", "入学日期晚于参考日期（未入学）", [f"{sid}:{enrollment}"])


def check_scores(students: list[dict], rows: list[dict], report: Report, as_of: date) -> None:
    enrollment = {s["student_id"]: as_date(s.get("enrollment_date")) for s in students}
    names = {s["student_id"]: s.get("name") for s in students}
    for r in rows:
        sid = r.get("student_id")
        exam = as_date(r.get("exam_date"))
        score = as_number(r.get("score"))
        if not r.get("course_name"):
            report.error("score_field", "课程名称为空", [sid])
        if score is None or not 0 <= score <= 100:
            report.error("score_range", "成绩不是 0-100 的数字", [f"{sid}:{r.get('score')}"])
        elif not 35 <= score <= 100:
            report.warning("score_range", "成绩低于数据字典约定的 35 分下限", [f"{sid}:{score}"])
        if exam is None:
            report.error("score_date", "考试日期格式错误", [f"{sid}:{r.get('exam_date')}"])
            continue
        if exam > as_of:
            report.error("score_date", "考试日期晚于参考日期（未来成绩）", [f"{sid}:{exam}"])
        if enrollment.get(sid) and exam < enrollment[sid]:
            report.error("score_date", "考试日期早于入学日期", [f"{sid}:{exam}<{enrollment[sid]}"])
        if r.get("name") != names.get(sid):
            report.error("name_consistency", "成绩表姓名与学生表不一致", [f"{sid}:{r.get('name')}/{names.get(sid)}"])


def check_consume(students: list[dict], rows: list[dict], report: Report, as_of: date) -> None:
    enrollment = {s["student_id"]: as_date(s.get("enrollment_date")) for s in students}
    names = {s["student_id"]: s.get("name") for s in students}
    for r in rows:
        sid = r.get("student_id")
        when = as_date(r.get("consume_time"))
        amount = as_number(r.get("amount"))
        if amount is None or amount <= 0:
            report.error("consume_range", "消费金额不是正数", [f"{sid}:{r.get('amount')}"])
        meal = r.get("meal_type")
        category = r.get("item_category")
        location = r.get("location")
        if category not in CATEGORIES:
            report.error("consume_domain", "消费品类不在约定枚举内", [f"{sid}:{category}"])
        if meal not in MEALS:
            report.error("consume_domain", "餐次不在约定枚举内", [f"{sid}:{meal}"])
        if meal in MEAL_CATEGORIES and category in CATEGORIES and category not in MEAL_CATEGORIES[meal]:
            report.error("consume_mapping", "餐次与消费品类不匹配", [f"{sid}:{meal}/{category}"])
        if category in CATEGORY_LOCATIONS and location not in CATEGORY_LOCATIONS[category]:
            report.error("consume_mapping", "消费品类与消费地点不匹配", [f"{sid}:{category}@{location}"])
        if not location:
            report.error("consume_field", "消费地点为空", [sid])
        if when is None:
            report.error("consume_date", "消费时间格式错误", [f"{sid}:{r.get('consume_time')}"])
            continue
        if when > as_of:
            report.error("consume_date", "消费时间晚于参考日期", [f"{sid}:{when}"])
        if enrollment.get(sid) and when < enrollment[sid]:
            report.error("consume_date", "消费时间早于入学日期", [f"{sid}:{when}<{enrollment[sid]}"])
        if r.get("name") != names.get(sid):
            report.error("name_consistency", "消费表姓名与学生表不一致", [f"{sid}:{r.get('name')}/{names.get(sid)}"])


def is_semester_date(day: date) -> bool:
    """学期内日期：3-6 月、9-12 月，1 月 1-15 日，2 月 20 日以后。"""
    if day.month in (3, 4, 5, 6, 9, 10, 11, 12):
        return True
    if day.month == 1:
        return day.day <= 15
    if day.month == 2:
        return day.day >= 20
    return False


def check_library(students: list[dict], rows: list[dict], report: Report, as_of: date) -> None:
    enrollment = {s["student_id"]: as_date(s.get("enrollment_date")) for s in students}
    names = {s["student_id"]: s.get("name") for s in students}
    end_by_student = {s["student_id"]: student_end_for(s, as_of) for s in students}

    for r in rows:
        sid = r.get("student_id")
        borrow = as_date(r.get("borrow_date"))
        returned = as_date(r.get("return_date"))
        if not r.get("book_name"):
            report.error("library_field", "书名为空", [sid])
        if borrow is None:
            report.error("library_date", "借阅日期格式错误", [f"{sid}:{r.get('borrow_date')}"])
            continue
        if returned is not None and returned < borrow:
            report.error("library_date", "归还日期早于借阅日期", [f"{sid}:{borrow}>{returned}"])
        if borrow > as_of:
            report.error("library_date", "借阅日期晚于参考日期", [f"{sid}:{borrow}"])
        if enrollment.get(sid) and borrow < enrollment[sid]:
            report.error("library_date", "借阅日期早于入学日期", [f"{sid}:{borrow}<{enrollment[sid]}"])
        if sid in end_by_student and borrow > end_by_student[sid]:
            report.error("library_date", "借阅日期晚于学生有效结束日（毕业后）", [f"{sid}:{borrow}>{end_by_student[sid]}"])
        if not is_semester_date(borrow):
            report.error("library_term", "借阅日期落在寒暑假", [f"{sid}:{borrow}"])
        if returned is None:
            report.error("library_date", "借阅未归还（应在 30 天内归还）", [f"{sid}:{borrow}"])
        else:
            if (returned - borrow).days > 30:
                report.error("library_date", "借阅超过 30 天", [f"{sid}:{borrow}>{returned}"])
            if sid in end_by_student and returned > end_by_student[sid]:
                report.error("library_date", "归还日期晚于学生有效结束日", [f"{sid}:{returned}>{end_by_student[sid]}"])
        if r.get("name") != names.get(sid):
            report.error("name_consistency", "借阅表姓名与学生表不一致", [f"{sid}:{r.get('name')}/{names.get(sid)}"])


def check_sport(students: list[dict], rows: list[dict], report: Report, as_of: date) -> None:
    enrollment = {s["student_id"]: as_date(s.get("enrollment_date")) for s in students}
    names = {s["student_id"]: s.get("name") for s in students}
    end_by_student = {s["student_id"]: student_end_for(s, as_of) for s in students}
    per_day: Counter = Counter()

    for r in rows:
        sid = r.get("student_id")
        when = as_date(r.get("sport_time"))
        duration = as_number(r.get("duration_minutes"))
        calories = as_number(r.get("calories"))
        if r.get("sport_type") not in SPORT_TYPES:
            report.warning("sport_domain", "运动类型不在约定枚举内", [f"{sid}:{r.get('sport_type')}"])
        if duration is None or duration <= 0:
            report.error("sport_range", "运动时长不是正数", [f"{sid}:{r.get('duration_minutes')}"])
        elif not 20 <= duration <= 120:
            report.warning("sport_range", "运动时长超出 20-120 分钟约定", [f"{sid}:{duration}"])
        if calories is None or calories < 0:
            report.error("sport_range", "卡路里不是非负数", [f"{sid}:{r.get('calories')}"])
        elif duration and duration > 0:
            ratio = calories / duration
            if not 5 <= ratio <= 15:
                report.warning("sport_range", "卡路里/分钟不在 5-15 的生成系数内", [f"{sid}:{ratio:.1f}"])
        if when is None:
            report.error("sport_date", "运动时间格式错误", [f"{sid}:{r.get('sport_time')}"])
            continue
        if when > as_of:
            report.error("sport_date", "运动时间晚于参考日期", [f"{sid}:{when}"])
        if enrollment.get(sid) and when < enrollment[sid]:
            report.error("sport_date", "运动时间早于入学日期", [f"{sid}:{when}<{enrollment[sid]}"])
        if sid in end_by_student and when > end_by_student[sid]:
            report.error("sport_date", "运动时间晚于学生有效结束日（毕业后）", [f"{sid}:{when}>{end_by_student[sid]}"])
        elif sid in end_by_student and when < end_by_student[sid] - timedelta(days=89):
            report.warning("sport_window", "运动记录不在近90天窗口内", [f"{sid}:{when}"])
        per_day[(sid, when)] += 1
        if r.get("name") != names.get(sid):
            report.error("name_consistency", "运动表姓名与学生表不一致", [f"{sid}:{r.get('name')}/{names.get(sid)}"])

    duplicates = [f"{sid}@{day}×{count}" for (sid, day), count in per_day.items() if count > 1]
    report.warning("sport_window", "同一学生同一天有多条运动记录", duplicates)


def academic_year_of(day: date) -> int:
    """学年编号：9 月切换，2026-09 至 2027-08 记为 2026。"""
    return day.year - (day.month < 9)


def student_end_for(student: dict, as_of: date) -> date:
    """学生有效结束日：在读生到 as_of，毕业生到第四学年 6 月 30 日。"""
    enrolled = as_date(student.get("enrollment_date"))
    if enrolled is None:
        return as_of
    start_year = academic_year_of(enrolled)
    return min(as_of, date(start_year + 4, 6, 30))


def expected_exam_months(enrollment: date, as_of: date) -> list[tuple[int, int]]:
    """按 9 月/2 月两学期估算应有多少个考试月（6 月、12 月），最多 4 学年。"""
    if enrollment.month >= 9:
        year, month = enrollment.year, 12
    else:
        year, month = enrollment.year, 6
    start_year = academic_year_of(enrollment)
    months: list[tuple[int, int]] = []
    while True:
        exam = date(year, month, 20)
        if exam > as_of or academic_year_of(exam) - start_year + 1 > 4:
            break
        months.append((year, month))
        if month == 6:
            month = 12
        else:
            month = 6
            year += 1
    return months


def check_coverage(students: list[dict], records: dict[str, list[dict]], report: Report, as_of: date) -> None:
    enrollment = {s["student_id"]: as_date(s.get("enrollment_date")) for s in students}
    consume_by_student: dict[str, list[dict]] = defaultdict(list)
    for r in records["consume"]:
        consume_by_student[r["student_id"]].append(r)

    # 1. 每个学生至少有四类记录
    for key, rows in records.items():
        seen = Counter(r["student_id"] for r in rows)
        missing = [sid for sid in enrollment if seen.get(sid, 0) == 0]
        if key == "score":
            # 2026-09 入学的新生，第一学期期末（12-20）还没到，没有成绩是正常的
            pending = [
                sid for sid in missing
                if enrollment[sid] and not expected_exam_months(enrollment[sid], as_of)
            ]
            pending_set = set(pending)
            missing = [sid for sid in missing if sid not in pending_set]
            report.warning("coverage", "新生第一学期期末考试尚未发生，暂无成绩", pending)
        if key != "library":
            # 借阅为 0 是低频人群的正常结果，不作为覆盖警告
            report.warning("coverage", f"有学生没有任何 {TABLES[key]} 记录", missing)

    # 2. 每个在读学年至少应有一次考试；只看学年，不要求每学期都排课
    exam_years: dict[str, set[int]] = defaultdict(set)
    for r in records["score"]:
        d = as_date(r.get("exam_date"))
        if d:
            exam_years[r["student_id"]].add(academic_year_of(d))
    thin = []
    for sid, enrolled in enrollment.items():
        if not enrolled or enrolled > as_of:
            continue
        # 只把“考试日期已经过去”的学年算进预期，避免把本学期还没考的学年算成缺失
        expected = len({academic_year_of(date(y, m, 20)) for y, m in expected_exam_months(enrolled, as_of)})
        actual = len(exam_years.get(sid, set()))
        if expected >= 2 and actual < expected:
            thin.append(f"{sid}: {actual}/{expected} 个学年有成绩")
    report.warning(
        "coverage",
        "学年覆盖不足，成绩趋势无法形成多点（按入学日期最多应覆盖 4 个学年）",
        thin,
    )

    # 3. 消费覆盖：用记录自身的最早/最晚日期衡量，兼容 90 天窗口和毕业生的历史窗口
    sparse = []
    for sid, rows in consume_by_student.items():
        dates = sorted({str(r["consume_time"])[:10] for r in rows})
        if len(dates) < 2:
            continue
        span = (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days + 1
        if span <= 0:
            continue
        days_with = len(dates)
        if len(rows) / span < 0.5 or days_with / span < 0.3:
            sparse.append(f"{sid}: {len(rows)} 笔/{days_with} 天，跨度 {span} 天")
    report.warning(
        "coverage",
        "消费记录过稀：按自然日算日均会被严重拉低，早餐覆盖率也失去意义",
        sparse,
    )

    # 4. 运动记录是否集中在同一天
    sport_days: dict[str, set[str]] = defaultdict(set)
    for r in records["sport"]:
        sport_days[r["student_id"]].add(str(r.get("sport_time"))[:10])
    same_day = [
        f"{sid}: {len(sport_days[sid])} 天"
        for sid, count in Counter(r["student_id"] for r in records["sport"]).items()
        if count >= 2 and len(sport_days[sid]) == 1
    ]
    report.warning("coverage", "同一学生的多次运动记录全部落在同一天", same_day)


def collect_stats(students: list[dict], records: dict[str, list[dict]], report: Report) -> None:
    def values(key: str, table: str) -> list[float]:
        result = []
        for r in records[table]:
            value = as_number(r.get(key))
            if value is not None:
                result.append(value)
        return result

    consume_by_student: dict[str, list[dict]] = defaultdict(list)
    for r in records["consume"]:
        consume_by_student[r["student_id"]].append(r)

    daily = []
    for rows in consume_by_student.values():
        if not rows:
            continue
        total = sum(as_number(r.get("amount")) or 0 for r in rows)
        days = sorted({str(r["consume_time"])[:10] for r in rows})
        span = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1
        if span > 0:
            daily.append(total / span)

    score_values = values("score", "score")
    amount_values = values("amount", "consume")
    duration_values = values("duration_minutes", "sport")
    calories_values = values("calories", "sport")

    def summary(items: list[float]) -> dict:
        if not items:
            return {"count": 0}
        return {
            "count": len(items),
            "min": round(min(items), 2),
            "median": round(median(items), 2),
            "max": round(max(items), 2),
            "mean": round(sum(items) / len(items), 2),
        }

    report.stats = {
        "students": len(students),
        "rows": {key: len(rows) for key, rows in records.items()},
        "score": summary(score_values),
        "amount": summary(amount_values),
        "duration_minutes": summary(duration_values),
        "calories": summary(calories_values),
        "avg_daily_span": summary(daily),
        "enrollment_years": dict(sorted(Counter(str(s.get("enrollment_date"))[:4] for s in students).items())),
        "majors": dict(sorted(Counter(s.get("major") for s in students).items())),
        "genders": dict(sorted(Counter(s.get("gender") for s in students).items())),
    }


def render(report: Report, db_path: Path, as_of: date, stats: dict) -> str:
    lines = [
        "数据质量报告",
        f"数据库：{db_path}",
        f"参考日期：{as_of.isoformat()}",
        "",
    ]
    lines.append(f"错误：{len(report.errors)} 项")
    for i, item in enumerate(report.errors, 1):
        lines.append(f"  {i}. [{item.check}] {item.message}：{item.count} 条")
        if item.samples:
            lines.append(f"     示例：{'；'.join(item.samples)}")
    lines.append("")
    lines.append(f"警告：{len(report.warnings)} 项")
    for i, item in enumerate(report.warnings, 1):
        lines.append(f"  {i}. [{item.check}] {item.message}：{item.count} 条")
        if item.samples:
            lines.append(f"     示例：{'；'.join(item.samples)}")
    lines.append("")
    lines.append("统计：")
    lines.append(f"  学生 {stats.get('students', 0)} 人")
    lines.append(f"  记录数 {stats.get('rows', {})}")
    for key, label in (
        ("score", "成绩"), ("amount", "消费金额"), ("duration_minutes", "运动时长"),
        ("calories", "卡路里"), ("avg_daily_span", "按首尾自然日算的日均消费"),
    ):
        lines.append(f"  {label} {stats.get(key)}")
    lines.append("")
    lines.append("结论：" + ("通过（无错误）" if report.passed else "未通过（存在错误）"))
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="检测 college_growth.db 的数据质量")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="SQLite 数据库路径")
    parser.add_argument("--as-of", dest="as_of", help="参考日期 YYYY-MM-DD，默认今天")
    parser.add_argument("--json", action="store_true", help="输出 JSON，便于 CI/前端消费")
    parser.add_argument("--strict", action="store_true", help="有警告也返回非 0")
    args = parser.parse_args()

    db_path = Path(args.db).resolve()
    if not db_path.exists():
        print(f"数据库不存在：{db_path}", file=sys.stderr)
        return 2
    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    report = Report()

    if not check_schema(db_path, report):
        print(render(report, db_path, as_of, {}))
        return 1

    students, records = load(db_path)
    check_keys(students, records, report)
    check_students(students, report, as_of)
    check_scores(students, records["score"], report, as_of)
    check_consume(students, records["consume"], report, as_of)
    check_library(students, records["library"], report, as_of)
    check_sport(students, records["sport"], report, as_of)
    check_coverage(students, records, report, as_of)
    collect_stats(students, records, report)

    if args.json:
        payload = {
            "db": str(db_path),
            "as_of": as_of.isoformat(),
            "passed": report.passed,
            "errors": [f.__dict__ for f in report.errors],
            "warnings": [f.__dict__ for f in report.warnings],
            "stats": report.stats,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(render(report, db_path, as_of, report.stats))

    return 0 if report.passed and not (args.strict and report.warnings) else 1


if __name__ == "__main__":
    raise SystemExit(main())
