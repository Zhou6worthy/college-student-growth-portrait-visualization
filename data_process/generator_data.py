# generator_data.py
"""模拟数据生成器。

所有记录都以 ``as_of``（默认今天）为观察截止日：
- 成绩按学期生成，考试日期只落在入学之后、as_of 之前；
- 消费/借阅/运动都限制在 [入学日期, as_of] 内；
- 运动不再使用 Faker 的 '-6m' 相对日期，改为显式的 180 天窗口。
"""

import random
from datetime import date, datetime, time, timedelta

import pandas as pd
from faker import Faker

fake = Faker('zh_CN')

# 培养方案：大一、大二全专业共用；大三 2 门共同课 + 1 门专业必修；大四 3 门专业必修。
# 学年编号 1=大一，2=大二，3=大三，4=大四；均由入学日期推算。
COMMON_COURSES = {
    1: ['高等数学', '大学英语', '程序设计基础'],
    2: ['数据结构', '计算机组成原理', '操作系统'],
    3: ['计算机网络', '数据库原理'],
}

MAJOR_COURSES = {
    '计算机科学': {
        3: ['离散数学'],
        4: ['算法设计与分析', '计算机图形学', '编译原理'],
    },
    '软件工程': {
        3: ['软件测试'],
        4: ['需求工程', '软件项目管理', '软件体系结构'],
    },
    '人工智能': {
        3: ['模式识别'],
        4: ['自然语言处理', '计算机视觉', '强化学习'],
    },
    '数据科学': {
        3: ['数据挖掘'],
        4: ['大数据技术', '统计学', '数据可视化'],
    },
    '网络安全': {
        3: ['密码学'],
        4: ['网络攻防', '信息安全', '逆向工程'],
    },
}


def courses_for_year(major: str, year: int) -> list[str]:
    """返回某专业某学年应修的新课程；1-2 学年全专业一致。"""
    if year in (1, 2):
        return list(COMMON_COURSES[year])
    if year == 3:
        return [*COMMON_COURSES[3], *MAJOR_COURSES.get(major, {}).get(3, [])]
    if year == 4:
        return list(MAJOR_COURSES.get(major, {}).get(4, []))
    return []


def _academic_year_number(enrollment_date: date, ref: date) -> int:
    """以入学日期为起点，返回 ref 所在学年编号（1 即大一）。"""
    academic_year = lambda d: d.year - (d.month < 9)
    return academic_year(ref) - academic_year(enrollment_date) + 1


def _reference(as_of: date | None) -> date:
    return as_of or date.today()


def _random_date(start: date, end: date) -> date:
    """闭区间 [start, end] 内随机一天；start > end 时退回 start。"""
    if end <= start:
        return start
    return start + timedelta(days=random.randint(0, (end - start).days))


def _random_datetime(start: date, end: date, min_hour: int, max_hour: int) -> datetime:
    day = _random_date(start, end)
    return datetime.combine(
        day,
        time(random.randint(min_hour, max_hour), random.randint(0, 59), random.randint(0, 59)),
    )


def _semester_exam_dates(enrollment_date: date, as_of: date) -> list[date]:
    """从入学学期开始，列出所有不晚于 as_of 的期末考试日期（6/20、12/20）。"""
    if enrollment_date.month >= 9:
        year, month = enrollment_date.year, 12
    else:
        year, month = enrollment_date.year, 6

    exams: list[date] = []
    while True:
        exam = date(year, month, 20)
        if exam > as_of:
            break
        if exam >= enrollment_date:
            exams.append(exam)
        if month == 6:
            month = 12
        else:
            month = 6
            year += 1
    return exams


def load_book_list(filepath="data_process/books.txt"):
    book_titles = []
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # 跳过注释行（#开头）和空行
            if line and not line.startswith("#"):
                book_titles.append(line)
    return book_titles


def generate_student_basic(num_students=500, as_of: date | None = None):
    """生成学生基本信息；入学日期不会晚于 as_of。"""
    as_of = _reference(as_of)
    students = []

    # 按照固定人数生成专业池
    majors_pool = (
        ['计算机科学'] * 128 +
        ['软件工程'] * 128 +
        ['人工智能'] * 100 +
        ['数据科学'] * 100 +
        ['网络安全'] * 44
    )
    # 打乱顺序，这样学号和专业就不会呈现出“前128个都是计科”的规律
    random.shuffle(majors_pool)

    for i in range(num_students):
        while True:
            enroll_year = random.choice([as_of.year - 3, as_of.year - 2, as_of.year - 1, as_of.year])
            enroll_month, enroll_day = random.choice([(2, 27), (9, 4)])
            enrollment_date = date(enroll_year, enroll_month, enroll_day)
            if enrollment_date <= as_of:
                break

        student_id = f"{enroll_year}{i + 1:04d}"
        gender = random.choice(['男', '女'])
        name = fake.name_male() if gender == "男" else fake.name_female()
        major = majors_pool[i]

        students.append({
            "student_id": student_id,
            "name": name,
            "gender": gender,
            "major": major,
            "enrollment_date": enrollment_date,
        })

    return pd.DataFrame(students)


def generate_score_record(df_basic, as_of: date | None = None):
    """按学年分课程并支持挂科重修。

    规则：
    1. 大一到大四各 3 门课，同一年所有考试日期取同一套课；
    2. 每门课每学年只出一次成绩，考试日期从该学年已有日期中随机挑；
    3. 成绩 >= 60 视为通过，不再重修；< 60 推迟到下一学年并重新考试；
    4. 只生成第 1-4 学年的成绩；毕业后（第 5 学年及以后）不再安排考试，
       但在校期间的 4 年成绩保留。
    """
    as_of = _reference(as_of)
    scores = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    record_counter = 1

    for student_id, info in student_info.items():
        enrolled: date = info["enrollment_date"]
        ability = random.uniform(52, 86)
        course_bias: dict[str, float] = {}
        pending_retakes: set[str] = set()  # 上一学年挂科、本学年要重修的课程

        exams = _semester_exam_dates(enrolled, as_of)
        # 按学年编号分组考试日期
        year_exams: dict[int, list[date]] = {}
        for exam in exams:
            y = _academic_year_number(enrolled, exam)
            if y > 4:
                break
            year_exams.setdefault(y, []).append(exam)

        for y in sorted(year_exams):
            exam_dates = year_exams[y]
            # 本学年新开课程（按专业培养方案）
            new_courses = courses_for_year(info["major"], y)
            # 新开课 + 重修课（去重：重修课若恰好与新课同名则只考一次）
            all_courses = new_courses + [c for c in sorted(pending_retakes) if c not in new_courses]

            for course in all_courses:
                exam_date = random.choice(exam_dates)
                if course not in course_bias:
                    course_bias[course] = random.uniform(-8, 8)

                # 重修生给一点提升（补考效应），但仍有可能再次挂科
                retake_bonus = 5 if course in pending_retakes else 0
                raw = ability + course_bias[course] + random.gauss(0, 5) + retake_bonus
                score = round(raw)
                score = max(35, min(100, score))

                scores.append({
                    "record_id": f"S{record_counter:05d}",
                    "student_id": student_id,
                    "name": info["name"],
                    "course_name": course,
                    "score": score,
                    "exam_date": exam_date,
                })
                record_counter += 1

                # 通过即从重修名单移除；未通过则加入
                if score >= 60:
                    pending_retakes.discard(course)
                else:
                    pending_retakes.add(course)

    return pd.DataFrame(scores)


NON_MEAL = '非餐饮'
CANTEENS = ['一食堂', '二食堂', '三食堂']


def _consume_window_end(enrolled: date, as_of: date) -> date:
    """消费观察窗口的结束日：在读生到 as_of，毕业生到最后一门大四考试。"""
    if _academic_year_number(enrolled, as_of) <= 4:
        return as_of
    exams = [
        exam for exam in _semester_exam_dates(enrolled, as_of)
        if _academic_year_number(enrolled, exam) <= 4
    ]
    return max(exams) if exams else as_of


def _consume_location(meal_type: str) -> str:
    """按餐次选地点，保证“日用品只出现在超市”这类基本常识。"""
    if meal_type == NON_MEAL:
        return '校园超市'
    if meal_type == '早餐':
        return random.choice(CANTEENS) if random.random() < 0.85 else '校园超市'
    if meal_type == '午餐':
        roll = random.random()
        if roll < 0.80:
            return random.choice(CANTEENS)
        return '水果店' if roll < 0.90 else '校园超市'
    if meal_type == '晚餐':
        roll = random.random()
        if roll < 0.75:
            return random.choice(CANTEENS)
        return '水果店' if roll < 0.90 else '校园超市'
    # 夜宵
    roll = random.random()
    if roll < 0.30:
        return random.choice(CANTEENS)
    return '校园超市' if roll < 0.80 else '咖啡厅'


def _consume_category(meal_type: str, location: str) -> str:
    """餐次 × 地点 → 品类，杜绝“晚餐吃日用品”“正餐只喝饮品”的组合。"""
    if location == '水果店':
        return '水果'
    if location == '咖啡厅':
        return '饮品'
    if location == '校园超市':
        if meal_type == NON_MEAL:
            return '日用品'
        if meal_type == '早餐':
            return random.choice(['零食', '饮品'])
        if meal_type == '夜宵':
            return random.choice(['零食', '零食', '饮品'])
        return random.choice(['零食', '饮品'])
    # 食堂
    if meal_type == '早餐':
        return random.choice(['正餐', '正餐', '饮品'])
    if meal_type == '夜宵':
        return random.choice(['正餐', '饮品'])
    return random.choice(['正餐', '正餐', '正餐', '饮品'])


def _consume_amount(category: str, location: str) -> float:
    if category == '正餐':
        return round(random.uniform(10.0, 28.0), 2)
    if category == '日用品':
        return round(random.uniform(15.0, 80.0), 2)
    if category == '水果':
        return round(random.uniform(5.0, 20.0), 2)
    if category == '零食':
        return round(random.uniform(3.0, 12.0), 2)
    # 饮品：咖啡厅贵一些
    if location == '咖啡厅':
        return round(random.uniform(15.0, 30.0), 2)
    return round(random.uniform(3.0, 12.0), 2)


def generate_consume_record(df_basic, as_of: date | None = None):
    """每人一个连续 90 天的消费窗口，每天 1-3 顿饭 + 少量超市日用品。

    时间窗口：在读生为 as_of 前 90 天，毕业生为大四最后一次考试前 90 天。
    """
    as_of = _reference(as_of)
    consumes = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    record_counter = 1

    for student_id, info in student_info.items():
        enrolled = info["enrollment_date"]
        end = _consume_window_end(enrolled, as_of)
        if end < enrolled:
            continue
        start = max(enrolled, end - timedelta(days=89))
        days = (end - start).days + 1

        for offset in range(days):
            day = start + timedelta(days=offset)
            events: list[tuple[str, int, int]] = []
            if random.random() < 0.55:
                events.append(('早餐', 7, 9))
            if random.random() < 0.92:
                events.append(('午餐', 11, 13))
            if random.random() < 0.82:
                events.append(('晚餐', 17, 19))
            if random.random() < 0.12:
                events.append(('夜宵', 20, 23))
            if random.random() < 0.06:
                events.append((NON_MEAL, 10, 21))
            if not events:
                # 极少数“三顿都没抽中”的日子，至少保留一顿午饭
                events.append(('午餐', 11, 13))

            for meal_type, min_hour, max_hour in events:
                location = _consume_location(meal_type)
                category = _consume_category(meal_type, location)
                consume_time = datetime.combine(
                    day,
                    time(
                        random.randint(min_hour, max_hour),
                        random.randint(0, 59),
                        random.randint(0, 59),
                    ),
                )
                consumes.append({
                    "record_id": f"C{record_counter:05d}",
                    "student_id": student_id,
                    "name": info["name"],
                    "amount": _consume_amount(category, location),
                    "consume_time": consume_time,
                    "location": location,
                    "item_category": category,
                    "meal_type": meal_type,
                })
                record_counter += 1

    return pd.DataFrame(consumes)


def generate_library_record(df_basic, as_of: date | None = None):
    """借阅日期落在 [入学, as_of]；归还日期超过 as_of 的按“未归还”处理。"""
    as_of = _reference(as_of)
    libraries = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    books = load_book_list()
    record_counter = 1

    for student_id, info in student_info.items():
        start = info["enrollment_date"]
        end = as_of - timedelta(days=5)
        if end < start:
            continue
        num_personal_records = random.randint(1, 8)

        for _ in range(num_personal_records):
            borrow_date = _random_date(start, end)
            return_date = borrow_date + timedelta(days=random.randint(5, 30))
            if return_date > as_of:
                return_date = None

            libraries.append({
                "record_id": f"L{record_counter:05d}",
                "student_id": student_id,
                "name": info["name"],
                "book_name": random.choice(books),
                "borrow_date": borrow_date,
                "return_date": return_date,
            })
            record_counter += 1

    return pd.DataFrame(libraries)


def generate_sport_record(df_basic, as_of: date | None = None):
    """运动记录分布在 [max(入学, as_of-180天), as_of]，避免全部堆在同一天。"""
    as_of = _reference(as_of)
    sports = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    sport_types = ['跑步', '篮球', '羽毛球', '游泳', '健身']
    record_counter = 1

    for student_id, info in student_info.items():
        start = max(info["enrollment_date"], as_of - timedelta(days=180))
        if start > as_of:
            continue
        num_personal_records = random.randint(5, 15)

        for _ in range(num_personal_records):
            duration = random.randint(20, 120)
            calories = duration * random.randint(5, 15)
            sport_time = _random_datetime(start, as_of, 16, 21)

            sports.append({
                "record_id": f"T{record_counter:05d}",
                "student_id": student_id,
                "name": info["name"],
                "sport_type": random.choice(sport_types),
                "duration_minutes": duration,
                "calories": calories,
                "sport_time": sport_time,
            })
            record_counter += 1

    return pd.DataFrame(sports)