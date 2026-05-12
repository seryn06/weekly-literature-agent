"""每周学习数据聚合服务 - 为周报和仪表盘提供综合学习数据（支持多用户）"""
from __future__ import annotations
import json
import os
from datetime import datetime, timedelta
from backend.services.auth_service import get_user_data_dir


def _get_user_data_dir(user_id: str) -> str:
    return get_user_data_dir(user_id)


def _get_week_date_range(reference_date: str = None) -> dict:
    """
    获取本周的日期范围（周一到周日）。
    """
    if reference_date:
        ref = datetime.strptime(reference_date, "%Y-%m-%d")
    else:
        ref = datetime.now()

    weekday = ref.weekday()  # 0=Monday
    monday = ref - timedelta(days=weekday)
    sunday = monday + timedelta(days=6)

    dates = []
    for i in range(7):
        d = monday + timedelta(days=i)
        dates.append(d.strftime("%Y-%m-%d"))

    return {
        "monday": monday.strftime("%Y-%m-%d"),
        "sunday": sunday.strftime("%Y-%m-%d"),
        "dates": dates,
        "week_label": ref.strftime("%Y年 第%W周"),
    }


def aggregate_weekly_learning_data(user_id: str, reference_date: str = None) -> dict:
    """
    聚合一周的学习数据，供周报 pipeline 和仪表盘使用。
    """
    week_info = _get_week_date_range(reference_date)
    dates = week_info["dates"]
    data_dir = _get_user_data_dir(user_id)

    result = {
        "week": week_info,
        "plans": {
            "total": 0, "completed": 0, "completion_rate": 0.0,
            "total_tasks": 0, "completed_tasks": 0, "task_completion_rate": 0.0,
            "daily": {},
        },
        "summaries": {
            "total": 0, "total_words": 0,
            "days_with_summary": [], "previews": [],
        },
        "daily_timeline": [],
        "highlights": {
            "busiest_day": None, "longest_summary_day": None,
            "completion_streak": 0,
        },
    }

    streak = 0
    max_streak = 0
    busiest_day = None
    busiest_count = 0
    longest_summary_day = None
    longest_summary_words = 0

    for date_str in dates:
        weekday_names = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        weekday = weekday_names[dt.weekday()]

        day_entry = {
            "date": date_str, "weekday": weekday,
            "has_plan": False, "has_summary": False,
            "plan_status": None, "summary_words": 0,
            "plans_count": 0, "completed_count": 0,
            "tasks_total": 0, "tasks_done": 0,
        }

        # -- 读取当天计划 --
        plan_path = os.path.join(data_dir, "plans", f"{date_str}.json")
        if os.path.isfile(plan_path):
            try:
                with open(plan_path, "r", encoding="utf-8") as f:
                    plans = json.load(f)
                total = len(plans)
                completed = sum(1 for p in plans if p.get("status") == "completed")
                tasks_total = sum(len(p.get("tasks", [])) for p in plans)
                tasks_done = sum(sum(1 for t in p.get("tasks", []) if t.get("done")) for p in plans)

                day_entry["has_plan"] = total > 0
                day_entry["plans_count"] = total
                day_entry["completed_count"] = completed
                day_entry["tasks_total"] = tasks_total
                day_entry["tasks_done"] = tasks_done
                day_entry["plan_status"] = "completed" if completed == total and total > 0 else ("partial" if completed > 0 else "pending")

                result["plans"]["total"] += total
                result["plans"]["completed"] += completed
                result["plans"]["total_tasks"] += tasks_total
                result["plans"]["completed_tasks"] += tasks_done

                result["plans"]["daily"][date_str] = {
                    "total": total, "completed": completed,
                    "tasks_total": tasks_total, "tasks_done": tasks_done,
                }
            except Exception:
                pass

        # -- 读取当天总结 --
        summary_path = os.path.join(data_dir, "summaries", f"{date_str}.md")
        if os.path.isfile(summary_path):
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    content = f.read()
                word_count = len(content)
                day_entry["has_summary"] = True
                day_entry["summary_words"] = word_count

                result["summaries"]["total"] += 1
                result["summaries"]["total_words"] += word_count
                result["summaries"]["days_with_summary"].append(date_str)
                result["summaries"]["previews"].append({
                    "date": date_str,
                    "preview": content[:200].replace("\n", " "),
                    "word_count": word_count,
                })

                if word_count > longest_summary_words:
                    longest_summary_words = word_count
                    longest_summary_day = date_str
            except Exception:
                pass

        activity_count = day_entry["tasks_done"] + (1 if day_entry["has_summary"] else 0)
        if activity_count > busiest_count:
            busiest_count = activity_count
            busiest_day = date_str

        if day_entry["has_plan"] or day_entry["has_summary"]:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0

        result["daily_timeline"].append(day_entry)

    if result["plans"]["total"] > 0:
        result["plans"]["completion_rate"] = round(
            result["plans"]["completed"] / result["plans"]["total"], 3
        )
    if result["plans"]["total_tasks"] > 0:
        result["plans"]["task_completion_rate"] = round(
            result["plans"]["completed_tasks"] / result["plans"]["total_tasks"], 3
        )

    result["highlights"]["busiest_day"] = busiest_day
    result["highlights"]["longest_summary_day"] = longest_summary_day
    result["highlights"]["completion_streak"] = max_streak

    return result


def get_recent_n_weeks_data(user_id: str, n: int = 4) -> list[dict]:
    """获取最近 n 周的汇总数据（用于趋势图）"""
    weeks = []
    for i in range(n - 1, -1, -1):
        ref = datetime.now() - timedelta(weeks=i)
        ref_str = ref.strftime("%Y-%m-%d")
        data = aggregate_weekly_learning_data(user_id, ref_str)
        weeks.append({
            "week_label": data["week"]["week_label"],
            "monday": data["week"]["monday"],
            "sunday": data["week"]["sunday"],
            "plans_total": data["plans"]["total"],
            "plans_completed": data["plans"]["completed"],
            "completion_rate": data["plans"]["completion_rate"],
            "tasks_total": data["plans"]["total_tasks"],
            "tasks_done": data["plans"]["completed_tasks"],
            "task_completion_rate": data["plans"]["task_completion_rate"],
            "summaries_count": data["summaries"]["total"],
            "summary_words": data["summaries"]["total_words"],
            "streak": data["highlights"]["completion_streak"],
        })
    return weeks
