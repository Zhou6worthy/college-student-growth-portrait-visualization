# generator_data.py
"""模拟数据生成器。

所有记录都以 ``as_of``（默认今天）为观察截止日：
- 成绩按学期生成，考试日期只落在入学之后、as_of 之前；
- 消费/借阅/运动都限制在 [入学日期, as_of] 内；
- 运动不再使用 Faker 的 '-6m' 相对日期，改为显式的 180 天窗口。
"""

import math
import random
from datetime import date, datetime, time, timedelta

import pandas as pd
from faker import Faker

fake = Faker('zh_CN')

# 性别与名字分开生成：先定性别，再从对应性别的名字库取
MALE_GIVEN_NAMES = [
    '伟', '强', '磊', '军', '洋', '勇', '杰', '涛', '斌', '超',
    '明', '刚', '平', '辉', '鹏', '华', '飞', '鑫', '波', '宇',
    '浩', '凯', '健', '俊', '帆', '旭', '宁', '龙', '林', '峰',
    '阳', '亮', '帅', '毅', '坤', '霖', '晨', '昊', '子轩', '浩然',
    '俊杰', '宇航', '志强', '文博', '嘉豪', '天佑', '思远', '博文', '泽宇', '子豪',
]
FEMALE_GIVEN_NAMES = [
    '芳', '娜', '敏', '静', '丽', '艳', '娟', '霞', '秀', '玲',
    '燕', '红', '梅', '兰', '琴', '萍', '慧', '洁', '琳', '雪',
    '颖', '倩', '婷', '怡', '欣', '悦', '妍', '瑶', '萱', '莉',
    '媛', '薇', '晶', '璐', '蕊', '馨', '月', '晴', '岚', '佳',
    '子涵', '雨欣', '梦洁', '思琪', '静怡', '欣怡', '诗涵', '嘉怡', '雅静', '雨桐',
]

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


# 课程难度权重：0.9 易、1.0 中、1.1 难、1.2 极难。
# 分数区间随难度下移，但区间整体高于原来的 35-100 随机分布，用来减少“随便一门课挂科”。
COURSE_DIFFICULTY = {
    '高等数学': 1.1, '大学英语': 0.9, '程序设计基础': 0.9,
    '数据结构': 1.1, '计算机组成原理': 1.2, '操作系统': 1.0,
    '计算机网络': 1.0, '数据库原理': 1.0,
    '离散数学': 1.1, '算法设计与分析': 1.2, '计算机图形学': 1.1, '编译原理': 1.2,
    '软件测试': 1.0, '需求工程': 0.9, '软件项目管理': 0.9, '软件体系结构': 1.0,
    '模式识别': 1.2, '自然语言处理': 1.2, '计算机视觉': 1.1, '强化学习': 1.2,
    '数据挖掘': 1.1, '大数据技术': 1.0, '统计学': 1.1, '数据可视化': 0.9,
    '密码学': 1.1, '网络攻防': 1.1, '信息安全': 1.0, '逆向工程': 1.2,
}

DIFFICULTY_RANGES = {
    0.9: (70, 96),
    1.0: (63, 92),
    1.1: (57, 86),
    1.2: (51, 82),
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


# 运动人群：生成时先抽一个隐藏标签，再按标签决定 90 天内的频次和时长。
SPORT_PROFILES = {
    '热爱运动': {
        'weight': 0.15, 'weekly': (4, 6), 'duration': (45, 120),
        'types': {'跑步': 30, '健身': 25, '羽毛球': 15, '篮球': 15, '游泳': 15},
    },
    '偏好运动': {
        'weight': 0.45, 'weekly': (2, 3), 'duration': (30, 75),
        'types': {'跑步': 35, '健身': 15, '羽毛球': 20, '篮球': 15, '游泳': 15},
    },
    '不喜欢运动': {
        'weight': 0.40, 'weekly': (0, 1), 'duration': (20, 45),
        'types': {'跑步': 30, '健身': 10, '羽毛球': 25, '篮球': 25, '游泳': 10},
    },
}

# 借阅人群与分学年 ZIP 参数：(零膨胀概率, 非零均值, 上限)
LIBRARY_PROFILES = {'low': 0.55, 'mid': 0.35, 'high': 0.10}
LIBRARY_PARAMS = {
    'low': {1: (0.75, 3, 30), 2: (0.80, 3, 35), 3: (0.90, 2, 30), 4: (0.98, 1, 15)},
    'mid': {1: (0.30, 4, 30), 2: (0.20, 5, 35), 3: (0.50, 3, 30), 4: (0.75, 1, 15)},
    'high': {1: (0.05, 12, 30), 2: (0.03, 15, 35), 3: (0.10, 13, 30), 4: (0.40, 5, 15)},
}
LIBRARY_LABELS = {1: '大一', 2: '大二', 3: '大三', 4: '大四'}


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

    used_names: set[str] = set()

    for i in range(num_students):
        while True:
            enroll_year = random.choice([as_of.year - 3, as_of.year - 2, as_of.year - 1, as_of.year])
            enrollment_date = date(enroll_year, 9, 2)
            if enrollment_date <= as_of:
                break

        student_id = f"{enroll_year}{i + 1:04d}"
        gender = random.choice(['男', '女'])
        given_names = MALE_GIVEN_NAMES if gender == '男' else FEMALE_GIVEN_NAMES
        for _ in range(50):
            name = fake.last_name() + random.choice(given_names)
            if name not in used_names:
                break
        used_names.add(name)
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
    3. 每门课按难度权重取分数区间：0.9→70-96、1.0→63-92、1.1→57-86、1.2→51-82；
    4. 成绩 >= 60 视为通过，不再重修；< 60 推迟到下一学年并重新考试；
    5. 只生成第 1-4 学年的成绩；毕业后（第 5 学年及以后）不再安排考试，
       但在校期间的 4 年成绩保留。
    """
    as_of = _reference(as_of)
    scores = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    record_counter = 1

    for student_id, info in student_info.items():
        enrolled: date = info["enrollment_date"]
        ability_shift = random.uniform(-6, 6)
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
                difficulty = COURSE_DIFFICULTY.get(course, 1.0)
                low, high = DIFFICULTY_RANGES[difficulty]

                # 重修生给一点提升（补考效应），但仍受该课程难度区间约束
                retake_bonus = 5 if course in pending_retakes else 0
                mid = (low + high) / 2 + ability_shift
                score = round(mid + random.gauss(0, 5) + retake_bonus)
                score = max(low, min(high, score))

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


def _program_end(enrolled: date) -> date:
    """四年制培养方案的结束日：第四学年 6 月 30 日。"""
    start_year = enrolled.year - (enrolled.month < 9)
    return date(start_year + 4, 6, 30)


def _student_end(enrolled: date, as_of: date) -> date:
    """学生有效结束日：在读生到 as_of，毕业生到培养方案结束日。"""
    return min(as_of, _program_end(enrolled))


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
        end = _student_end(enrolled, as_of)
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


def _poisson(lam: float) -> int:
    """Knuth 泊松抽样，避免为了生成数据额外依赖 numpy。"""
    if lam <= 0:
        return 0
    limit = math.exp(-lam)
    k = 0
    product = 1.0
    while True:
        k += 1
        product *= random.random()
        if product <= limit:
            return k - 1


def _zip_sample(zero_prob: float, lam: float, cap: int) -> int:
    """零膨胀泊松：zero_prob 概率直接为 0，否则抽泊松并截断。"""
    if random.random() < zero_prob:
        return 0
    return min(cap, _poisson(lam))


def _semester_windows(start: date, end: date) -> list[tuple[date, date]]:
    """返回落在 [start, end] 内的学期区间：秋季 9/1-1/15，春季 2/20-6/30。"""
    windows: list[tuple[date, date]] = []
    for year in range(start.year - 1, end.year + 2):
        for window_start, window_end in (
            (date(year, 9, 1), date(year + 1, 1, 15)),
            (date(year + 1, 2, 20), date(year + 1, 6, 30)),
        ):
            left = max(window_start, start)
            right = min(window_end, end)
            if left <= right:
                windows.append((left, right))
    windows.sort()
    return windows


def _random_semester_date(windows: list[tuple[date, date]]) -> date | None:
    if not windows:
        return None
    total = sum((right - left).days + 1 for left, right in windows)
    offset = random.randint(0, total - 1)
    for left, right in windows:
        length = (right - left).days + 1
        if offset < length:
            return left + timedelta(days=offset)
        offset -= length
    return windows[-1][1]


def _weighted_choice(weights: dict[str, int]) -> str:
    return random.choices(list(weights), weights=list(weights.values()), k=1)[0]


def _pick_unique_days(start: date, end: date, count: int) -> list[date]:
    """在 [start, end] 内不放回抽 count 天；周末权重更高。"""
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    weights = [2.5 if day.weekday() >= 5 else 1.0 for day in days]
    picked: list[date] = []
    for _ in range(min(count, len(days))):
        target = random.random() * sum(weights)
        accumulated = 0.0
        for index, weight in enumerate(weights):
            accumulated += weight
            if target <= accumulated:
                picked.append(days.pop(index))
                weights.pop(index)
                break
    return picked


def generate_library_record(df_basic, as_of: date | None = None):
    """四年借阅：固定人群 + 分学年 ZIP + 学期内借阅，毕业后不再生成。

    人群比例：低频 55%、普通 35%、高频 10%；每人四年的类别固定。
    每学年先抽整年次数，再按该学年实际在校天数做保留，避免把整年量压进半年。
    """
    as_of = _reference(as_of)
    libraries = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    books = load_book_list()
    record_counter = 1

    for student_id, info in student_info.items():
        enrolled = info["enrollment_date"]
        end = _student_end(enrolled, as_of)
        if end < enrolled:
            continue

        profile = random.choices(
            list(LIBRARY_PROFILES), weights=list(LIBRARY_PROFILES.values()), k=1
        )[0]
        start_year = enrolled.year - (enrolled.month < 9)
        # 每人固定几本“常借书”，让同一本书可以重复借阅，而不是完全随机
        favorite_books = random.sample(books, k=min(6, len(books)))
        used_loans: set[tuple[str, date]] = set()

        for year in range(1, 5):
            ay_start = date(start_year + year - 1, 9, 1)
            ay_end = date(start_year + year, 8, 31)
            active_start = max(enrolled, ay_start)
            active_end = min(end, ay_end)
            if active_end < active_start:
                continue
            active_days = (active_end - active_start).days + 1
            # 在校不足 30 天的学年不参与，避免把个别借阅放大成整年
            if active_days < 30:
                continue

            zero_prob, lam, cap = LIBRARY_PARAMS[profile][year]
            planned = _zip_sample(zero_prob, lam, cap)
            keep_rate = min(active_days / 365, 1.0)
            kept = sum(random.random() < keep_rate for _ in range(planned))
            # 留出至少 5 天归还时间；借阅窗口最晚到学生结束日前 5 天
            latest = min(active_end, end - timedelta(days=5))
            windows = _semester_windows(active_start, latest)
            if not windows:
                continue

            for _ in range(kept):
                borrow_date = _random_semester_date(windows)
                if borrow_date is None:
                    break
                max_days = min(30, (end - borrow_date).days)
                if max_days < 5:
                    continue
                return_date = borrow_date + timedelta(days=random.randint(5, max_days))

                for _ in range(20):
                    book_name = (
                        random.choice(favorite_books)
                        if random.random() < 0.65
                        else random.choice(books)
                    )
                    if (book_name, borrow_date) not in used_loans:
                        break
                used_loans.add((book_name, borrow_date))

                libraries.append({
                    "record_id": f"L{record_counter:05d}",
                    "student_id": student_id,
                    "name": info["name"],
                    "book_name": book_name,
                    "borrow_date": borrow_date,
                    "return_date": return_date,
                })
                record_counter += 1

    return pd.DataFrame(libraries)


def generate_sport_record(df_basic, as_of: date | None = None):
    """按隐藏运动人群生成 90 天运动记录，每周按频次抽不重复的日期。"""
    as_of = _reference(as_of)
    sports = []
    student_info = df_basic.set_index("student_id").to_dict("index")
    record_counter = 1

    for student_id, info in student_info.items():
        enrolled = info["enrollment_date"]
        end = _student_end(enrolled, as_of)
        start = max(enrolled, end - timedelta(days=89))
        if start > end:
            continue

        profile_name = random.choices(
            list(SPORT_PROFILES), weights=[p["weight"] for p in SPORT_PROFILES.values()], k=1
        )[0]
        profile = SPORT_PROFILES[profile_name]
        days = (end - start).days + 1
        weeks = math.ceil(days / 7)
        student_records = 0

        for week in range(weeks):
            week_start = start + timedelta(days=week * 7)
            week_end = min(week_start + timedelta(days=6), end)
            available = (week_end - week_start).days + 1
            if available <= 0:
                continue

            if profile_name == '热爱运动':
                count = min(random.randint(*profile['weekly']), available)
            elif profile_name == '偏好运动':
                if random.random() < 0.20:
                    count = min(random.choice([0, 1]), available)
                else:
                    count = min(random.randint(*profile['weekly']), available)
            else:
                count = 1 if random.random() < 0.40 and available else 0

            for day in _pick_unique_days(week_start, week_end, count):
                duration = random.randint(*profile['duration'])
                calories = duration * random.randint(5, 15)
                sport_time = datetime.combine(
                    day,
                    time(random.randint(16, 21), random.randint(0, 59), random.randint(0, 59)),
                )
                sports.append({
                    "record_id": f"T{record_counter:05d}",
                    "student_id": student_id,
                    "name": info["name"],
                    "sport_type": _weighted_choice(profile['types']),
                    "duration_minutes": duration,
                    "calories": calories,
                    "sport_time": sport_time,
                })
                record_counter += 1
                student_records += 1

        # “不喜欢运动”也可能整学期 0 次；保留 1 条最低记录，
        # 让 metrics 能区分“观测到不运动”和“完全没有数据”。
        if student_records == 0:
            duration = random.randint(20, 40)
            sports.append({
                "record_id": f"T{record_counter:05d}",
                "student_id": student_id,
                "name": info["name"],
                "sport_type": _weighted_choice(profile['types']),
                "duration_minutes": duration,
                "calories": duration * random.randint(5, 15),
                "sport_time": datetime.combine(
                    end,
                    time(random.randint(16, 21), random.randint(0, 59), random.randint(0, 59)),
                ),
            })
            record_counter += 1

    return pd.DataFrame(sports)