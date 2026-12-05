"""把 B 的只读接口结果导出成静态 JSON，给 GitHub Pages 这类没有后端的托管用。

数据源是仓库里的 college_growth.db，计算直接调 metrics/ 里的同一套函数，
所以导出结果和本地起 FastAPI 看到的数值一致（同一份库、同一个 as_of）。

用法（在仓库任意位置执行都行）：
    python frontend/scripts/export_static_data.py
    python frontend/scripts/export_static_data.py --as-of 2026-11-12

输出：
    frontend/public/data/core.json     筛选枚举 + 500 个学生的画像与预警原因
    frontend/public/data/details.json  每个学生的成绩/消费/借阅/运动明细
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from api.repository import Repository  # noqa: E402
from metrics import calculate  # noqa: E402
from metrics.growth import METRICS, METRIC_VERSION  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=str(ROOT / "college_growth.db"))
    parser.add_argument("--out", default=str(ROOT / "frontend" / "public" / "data"))
    parser.add_argument("--as-of", dest="as_of", help="参考日期，默认当天")
    args = parser.parse_args()

    as_of = date.fromisoformat(args.as_of) if args.as_of else date.today()
    repo = Repository(args.db, as_of)
    students, records = repo.load()
    results = [calculate(s, records[s["student_id"]], repo.as_of) for s in students]

    core = {
        "as_of": as_of.isoformat(),
        "metric_version": METRIC_VERSION,
        "filters": repo.filters(),
        "metrics": [{"key": key, "label": label, "desc": desc} for key, label, _weight, desc in METRICS],
        "students": [{"portrait": r["portrait"], "reason": r["reason"]} for r in results],
    }
    details = {
        r["portrait"]["basic"]["student_id"]: {k: r[k] for k in ("scores", "consume", "library", "sport")}
        for r in results
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, payload in (("core.json", core), ("details.json", details)):
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)
        (out / name).write_text(text, encoding="utf-8")
        print(f"{name:14s} {len(text.encode('utf-8')) / 1024:7.0f} KB")

    print(f"students={len(results)}  as_of={as_of}  db={Path(args.db).name}")


if __name__ == "__main__":
    main()
