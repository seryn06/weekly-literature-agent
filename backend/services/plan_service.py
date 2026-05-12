"""每日学习计划服务 - CRUD + AI 推荐（支持多用户）"""
from __future__ import annotations
import json
import os
import uuid
from datetime import datetime, date

from backend.services.llm_service import call_llm_json
from backend.services.web_search_service import search_all_resources, batch_search_for_plan_topics
from backend.config import get_user_config
from backend.services.auth_service import get_user_data_dir


def _plans_dir(user_id: str) -> str:
    d = os.path.join(get_user_data_dir(user_id), "plans")
    os.makedirs(d, exist_ok=True)
    return d


def _ensure_dir(user_id: str):
    os.makedirs(_plans_dir(user_id), exist_ok=True)


def _plan_file(user_id: str, date_str: str) -> str:
    """获取指定日期的计划文件路径"""
    return os.path.join(_plans_dir(user_id), f"{date_str}.json")


def load_plans(user_id: str, date_str: str = None) -> list:
    """加载计划列表。指定日期则只返回当天，否则返回所有"""
    _ensure_dir(user_id)
    if date_str:
        path = _plan_file(user_id, date_str)
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return []
    # 返回所有计划
    all_plans = []
    plans_dir = _plans_dir(user_id)
    for fname in sorted(os.listdir(plans_dir)):
        if fname.endswith(".json"):
            path = os.path.join(plans_dir, fname)
            with open(path, "r", encoding="utf-8") as f:
                plans = json.load(f)
                d = fname.replace(".json", "")
                all_plans.append({"date": d, "plans": plans})
    return all_plans


def save_plans(user_id: str, date_str: str, plans: list) -> str:
    """保存指定日期的计划列表"""
    _ensure_dir(user_id)
    path = _plan_file(user_id, date_str)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plans, f, ensure_ascii=False, indent=2)
    return path


def add_plan(user_id: str, date_str: str, plan: dict) -> dict:
    """添加一条计划"""
    plans = load_plans(user_id, date_str)
    plan["id"] = f"plan_{date_str}_{uuid.uuid4().hex[:6]}"
    plan["created_at"] = datetime.now().isoformat()
    plan["updated_at"] = datetime.now().isoformat()
    if "status" not in plan:
        plan["status"] = "pending"
    if "tasks" not in plan:
        plan["tasks"] = []
    plans.append(plan)
    save_plans(user_id, date_str, plans)
    return plan


def update_plan(user_id: str, date_str: str, plan_id: str, updates: dict) -> dict | None:
    """更新一条计划，自动根据子任务完成情况更新 status"""
    plans = load_plans(user_id, date_str)
    for p in plans:
        if p.get("id") == plan_id:
            p.update(updates)
            p["updated_at"] = datetime.now().isoformat()
            # 自动检测：如果所有子任务都完成了，标记计划为 completed
            tasks = p.get("tasks", [])
            if tasks and all(t.get("done") for t in tasks):
                p["status"] = "completed"
            elif tasks and p.get("status") == "completed" and not all(t.get("done") for t in tasks):
                p["status"] = "pending"
            save_plans(user_id, date_str, plans)
            return p
    return None


def delete_plan(user_id: str, date_str: str, plan_id: str) -> bool:
    """删除一条计划"""
    plans = load_plans(user_id, date_str)
    new_plans = [p for p in plans if p.get("id") != plan_id]
    if len(new_plans) == len(plans):
        return False
    save_plans(user_id, date_str, new_plans)
    return True


def generate_ai_plans(user_id: str, date_str: str) -> list:
    """兼容旧调用：直接返回最终计划列表"""
    plans = None
    for event in generate_ai_plans_stream(user_id, date_str):
        if event.get("type") == "done":
            plans = event.get("plans", [])
    return plans or []


def generate_ai_plans_stream(user_id: str, date_str: str):
    """
    AI 推荐每日学习计划（SSE 生成器）。
    """
    user = get_user_config(user_id)

    # ===== Step 1: 分析用户上下文 =====
    yield {"type": "progress", "step": 1, "message": "🔍 正在分析知识薄弱点...",
           "detail": "读取测评结果、近期总结和相关文献"}

    # ---- 读取知识薄弱点 ----
    checklist_path = os.path.join(get_user_data_dir(user_id), "checklist_latest.json")
    weak_points = []
    if os.path.isfile(checklist_path):
        with open(checklist_path, "r", encoding="utf-8") as f:
            cl = json.load(f)
            weak_points = cl.get("weak_points", [])

    # ---- 读取近期学习总结（最近 3 天）----
    summaries_dir = os.path.join(get_user_data_dir(user_id), "summaries")
    recent_summaries = []
    if os.path.isdir(summaries_dir):
        files = sorted(os.listdir(summaries_dir), reverse=True)
        for fname in files[:3]:
            if fname.endswith(".md"):
                spath = os.path.join(summaries_dir, fname)
                with open(spath, "r", encoding="utf-8") as f:
                    content = f.read()
                recent_summaries.append({
                    "date": fname.replace(".md", ""),
                    "content": content[:500]
                })

    # ---- 读取近期文献（最近一次报告）----
    recent_papers = _load_recent_papers(user_id)

    yield {"type": "progress", "step": 1, "message": "✅ 分析完成",
           "detail": f"发现 {len(weak_points)} 个薄弱点，{len(recent_papers)} 篇近期文献"}

    # ---- 构建上下文 ----
    weak_suggestions = []
    for wp in weak_points[:6]:
        topic = wp.get("topic", "")
        desc = wp.get("description", "")
        suggestion = wp.get("suggestion", "")
        severity = wp.get("severity", wp.get("level", ""))
        weak_suggestions.append(f"- 【{topic}】({severity}): {desc}" +
                                (f"\n  建议: {suggestion}" if suggestion else ""))

    recent_summary_text = ""
    for s in recent_summaries:
        recent_summary_text += f"\n[{s['date']}]: {s['content']}"

    papers_text = ""
    for p in recent_papers[:5]:
        title = p.get("title", "")
        kw = p.get("search_keyword", "")
        papers_text += f"\n- \"{title}\" (关键词: {kw})"

    prompt = f"""你是一个精准的学习规划助手。请根据以下信息，为用户生成**具体、可执行、可衡量**的今日学习计划。

## 用户画像
- 姓名：{user.get('name', '研究生')}
- 研究方向：{user.get('research_direction', '')}
- 知识水平：{user.get('knowledge_level', '进阶')}
- 研究兴趣：{', '.join(user.get('interests', []))}

## 知识薄弱点
{chr(10).join(weak_suggestions) if weak_suggestions else '暂无明确薄弱点，根据研究兴趣推荐'}

## 近期学习总结
{recent_summary_text if recent_summary_text else '暂无近期总结'}

## 近期相关文献
{papers_text if papers_text else '暂无近期文献'}

## ⚠️ 关键要求（必须严格遵守）
1. **具体化**：不要生成"学习XXX理论"、"了解XXX概念"这种泛泛的任务。
2. **可执行**：每个任务应该能在 30-120 分钟内完成，有明确的产出物。
3. **有针对性**：优先针对用户的知识薄弱点生成补强任务。
4. **任务分解**：每个任务包含 2-4 个具体子步骤(tasks)。

## 输出格式
返回 JSON 数组，每个元素包含：
- title: 任务标题（具体，15字以内）
- description: 详细描述
- tasks: 子步骤数组，每个元素是 {{"content": "具体步骤描述", "done": false}}
- estimated_minutes: 预计时间（分钟）
- priority: 优先级 high/medium/low
- search_query: 用于搜索学习资源的英文关键词

只返回 JSON 数组，不要其他文字。"""

    messages = [
        {"role": "system", "content": "你是学习规划助手，只返回 JSON 数组，不要多余文字。"},
        {"role": "user", "content": prompt}
    ]

    # ===== Step 2: 调用 LLM 生成具体任务 =====
    yield {"type": "progress", "step": 2, "message": "📋 正在生成具体学习任务...",
           "detail": "基于你的薄弱点，AI 正在生成具体可执行的学习计划"}

    result = call_llm_json(messages, temperature=0.6)
    if not isinstance(result, list):
        result = []

    if not result:
        yield {"type": "error", "message": "AI 未能生成学习计划，请稍后重试"}
        return

    task_names = ', '.join([t.get('title', '') for t in result[:4]])
    yield {"type": "progress", "step": 2, "message": "📋 已生成 " + str(len(result)) + " 个学习任务",
           "detail": task_names}

    # ===== Step 3: 并行搜索学习资源 =====
    search_queries = []
    for task in result:
        sq = task.get("search_query", "") or task.get("title", "")
        search_queries.append(sq)

    yield {"type": "progress", "step": 3, "message": "🔍 正在搜索学习资源（视频 + 博客 + GitHub）...",
           "detail": "为 " + str(len(result)) + " 个任务搜索 YouTube、Bilibili、Medium、GitHub"}

    resources_map = batch_search_for_plan_topics(search_queries, max_per_topic=3)

    for i, task in enumerate(result):
        sq = search_queries[i] if i < len(search_queries) else ""
        task["resources"] = resources_map.get(sq, [])

    total_resources = sum(len(v) for v in resources_map.values())
    yield {"type": "progress", "step": 3, "message": "✅ 已找到 " + str(total_resources) + " 条学习资源",
           "detail": "视频/博客/GitHub 资源已就绪"}

    # ===== Step 4: 包装保存 =====
    yield {"type": "progress", "step": 4, "message": "💾 正在保存计划..."}

    plans = []
    for i, task in enumerate(result[:4]):
        plan = {
            "id": f"plan_{date_str}_{uuid.uuid4().hex[:6]}",
            "date": date_str,
            "title": task.get("title", f"学习任务 {i+1}"),
            "description": task.get("description", ""),
            "tasks": task.get("tasks", [{"content": task.get("title", ""), "done": False}]),
            "resources": task.get("resources", []),
            "estimated_minutes": task.get("estimated_minutes", 30),
            "priority": task.get("priority", "medium"),
            "source": "ai_recommend",
            "status": "pending",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        plans.append(plan)

    existing = load_plans(user_id, date_str)
    all_plans = existing + plans
    save_plans(user_id, date_str, all_plans)

    yield {"type": "done", "plans": plans}


def _load_recent_papers(user_id: str) -> list:
    """加载最近一次报告中获取到的文献"""
    data_dir = get_user_data_dir(user_id)
    reports_dir = os.path.join(data_dir, "reports")
    if not os.path.isdir(reports_dir):
        return []

    files = sorted(os.listdir(reports_dir), reverse=True)
    for fname in files[:1]:
        if fname.endswith(".json"):
            rpath = os.path.join(reports_dir, fname)
            try:
                with open(rpath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                papers = []
                for interp in (data.get("interpretations") or []):
                    paper = interp.get("paper", {})
                    if paper.get("title"):
                        papers.append(paper)
                return papers
            except Exception:
                pass
    return []
