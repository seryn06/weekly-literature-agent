"""Agent 5: 报告生成 - 含测评结果章节（支持多用户）"""
from __future__ import annotations
import json
import os
from datetime import datetime
from backend.services.auth_service import get_user_data_dir


def generate_report(papers, interpretations, knowledge_gaps, advice, user_id=None,
                    checklist=None, interest_papers=None, weak_papers=None,
                    weekly_learning=None, industry_trends=None) -> dict:
    """生成完整每周报告"""
    week_label = datetime.now().strftime("%Y年 第%W周")
    md = f"# 🤖 每周AI/Agent文献报告 - {week_label}\n\n---\n\n"

    ip = interest_papers or [p for p in papers if p.get("search_purpose") != "weak_topic"]
    wp = weak_papers or [p for p in papers if p.get("search_purpose") == "weak_topic"]
    has_weak = len(wp) > 0

    md += f"## 📰 本周推荐文献（共 {len(papers)} 篇"
    if has_weak:
        md += f"：兴趣方向 {len(ip)} 篇 + 薄弱点定向 {len(wp)} 篇"
    md += ")\n\n"

    # ===== 本周学习总结 =====
    if weekly_learning:
        plans_info = weekly_learning.get("plans", {})
        summaries_info = weekly_learning.get("summaries", {})
        highlights = weekly_learning.get("highlights", {})
        timeline = weekly_learning.get("daily_timeline", [])
        week_info = weekly_learning.get("week", {})

        md += "---\n\n## 📊 本周学习总结\n\n"
        md += f"> 统计周期: {week_info.get('monday', '')} ~ {week_info.get('sunday', '')} ({week_info.get('week_label', '')})\n\n"
        md += "### 📋 学习概览\n\n"
        md += "| 指标 | 数值 |\n|------|------|\n"
        md += f"| 学习计划数 | {plans_info.get('total', 0)} 个 |\n"
        md += f"| 计划完成数 | {plans_info.get('completed', 0)} 个 |\n"
        md += f"| 计划完成率 | {plans_info.get('completion_rate', 0)*100:.1f}% |\n"
        md += f"| 子任务总数 | {plans_info.get('total_tasks', 0)} 个 |\n"
        md += f"| 子任务完成 | {plans_info.get('completed_tasks', 0)} 个 ({plans_info.get('task_completion_rate', 0)*100:.1f}%) |\n"
        md += f"| 学习总结篇数 | {summaries_info.get('total', 0)} 篇 |\n"
        md += f"| 总结总字数 | {summaries_info.get('total_words', 0)} 字 |\n"
        md += f"| 连续学习天数 | {highlights.get('completion_streak', 0)} 天 |\n\n"

        md += "### 📅 每日学习时间线\n\n"
        md += "| 日期 | 星期 | 计划 | 任务进度 | 总结 |\n|------|------|------|---------|------|\n"
        for day in timeline:
            plan_icon = "✅" if day.get("plan_status") == "completed" else ("🔄" if day.get("has_plan") else "⬜")
            task_progress = f"{day.get('tasks_done', 0)}/{day.get('tasks_total', 0)}" if day.get("has_plan") else "-"
            summary_icon = f"📝 {day.get('summary_words', 0)}字" if day.get("has_summary") else "⬜"
            md += f"| {day['date']} | {day['weekday']} | {plan_icon} | {task_progress} | {summary_icon} |\n"
        md += "\n"

        summary_previews = summaries_info.get("previews", [])
        if summary_previews:
            md += "### 📝 本周学习总结摘要\n\n"
            for sp in summary_previews:
                md += f"**{sp['date']}** ({sp.get('word_count', 0)}字):\n> {sp['preview']}\n\n"

        learning_assessment = knowledge_gaps.get("learning_assessment", {})
        if learning_assessment and learning_assessment.get("execution_score"):
            md += "### 🎯 学习执行力评估\n\n"
            md += f"**执行得分**: {learning_assessment.get('execution_score', '-')}/100\n\n"
            md += f"**学习规律性**: {learning_assessment.get('consistency', '-')}\n\n"
            for label, key in [("优点", "strengths"), ("待改进", "weaknesses"), ("改进建议", "suggestions")]:
                items = learning_assessment.get(key, [])
                if items:
                    icon = {"strengths": "✅", "weaknesses": "⚠️", "suggestions": "💡"}[key]
                    md += f"**{label}:**\n"
                    for s in items:
                        md += f"- {icon} {s}\n"
                    md += "\n"

    # ===== 行业动态 =====
    if industry_trends:
        md += "---\n\n## 🌐 本周行业动态\n\n"
        categories = {}
        for trend in industry_trends:
            cat = trend.get("category", "other")
            cat_name = {"industry_news": "📢 行业新闻", "tech_breakthrough": "🔬 技术突破",
                        "open_source": "🔧 开源项目", "product_update": "🚀 产品更新"}.get(cat, "📌 其他")
            if cat_name not in categories:
                categories[cat_name] = []
            categories[cat_name].append(trend)

        for cat_name, items in categories.items():
            md += f"### {cat_name}\n\n"
            for item in items:
                md += f"- **[{item.get('title', 'N/A')}]({item.get('url', '#')})**\n"
                md += f"  - 来源: {item.get('source', '')} | 日期: {item.get('date', '')}\n"
                if item.get('snippet'):
                    md += f"  - {item['snippet'][:150]}\n"
                md += "\n"

    # --- 兴趣方向文献 ---
    md += "### 📖 兴趣方向文献（" + str(len(ip)) + " 篇）\n\n"
    interest_interps = [interp for interp in interpretations if interp.get("paper", {}).get("search_purpose") != "weak_topic"]
    for i, interp in enumerate(interest_interps[:5], 1):
        paper = interp.get("paper", {})
        md += f"### {i}. {paper.get('title', 'N/A')}\n\n"
        md += f"- **来源**: {paper.get('source', 'N/A')} | **年份**: {paper.get('year', 'N/A')} | **引用数**: {paper.get('citations', 0)}\n"
        md += f"- **搜索词**: {paper.get('search_keyword', 'N/A')}\n"
        md += f"- **难度**: {interp.get('difficulty', 'N/A')} | **预计阅读**: {interp.get('reading_time_minutes', '?')}分钟\n"
        md += f"- **核心方法**: {interp.get('methods', 'N/A')}\n"
        md += f"- **摘要**: {interp.get('summary', 'N/A')}\n"
        md += f"- **链接**: {paper.get('url', 'N/A')}\n\n"

    # --- 薄弱点定向文献 ---
    if has_weak:
        md += "### 🎯 薄弱点定向文献（" + str(len(wp)) + " 篇）\n\n"
        md += "> 以下文献是根据你的知识测评薄弱点定向搜索的，建议优先阅读。\n\n"
        weak_interps = [interp for interp in interpretations if interp.get("paper", {}).get("search_purpose") == "weak_topic"]
        for i, interp in enumerate(weak_interps[:3], 1):
            paper = interp.get("paper", {})
            md += f"### 🎯 {i}. {paper.get('title', 'N/A')}\n\n"
            md += f"- **来源**: {paper.get('source', 'N/A')} | **年份**: {paper.get('year', 'N/A')} | **引用数**: {paper.get('citations', 0)}\n"
            md += f"- **对应薄弱点**: {paper.get('search_keyword', 'N/A')}\n"
            md += f"- **难度**: {interp.get('difficulty', 'N/A')} | **预计阅读**: {interp.get('reading_time_minutes', '?')}分钟\n"
            md += f"- **核心方法**: {interp.get('methods', 'N/A')}\n"
            md += f"- **摘要**: {interp.get('summary', 'N/A')}\n"
            md += f"- **为什么读**: {interp.get('why_read', 'N/A')}\n"
            md += f"- **链接**: {paper.get('url', 'N/A')}\n\n"

    # ===== 知识分析 =====
    md += "---\n\n## 🧠 知识分析\n\n"
    for gap_key, gap_title in [
        ("llm_fundamentals_gaps", "LLM基础知识补充"),
        ("agent_technique_gaps", "Agent技术补充"),
        ("engineering_gaps", "工程实践补充"),
        ("basic_knowledge_gaps", "基础知识补充"),
        ("advanced_knowledge_gaps", "高阶知识补充"),
    ]:
        gaps = knowledge_gaps.get(gap_key, [])
        if gaps:
            md += f"### {gap_title}\n"
            for g in gaps:
                source_tag = f" [{g.get('source', '文献分析')}]" if g.get('source') else ""
                md += f"- **{g.get('topic', '')}** ({g.get('urgency', '')}优先级){source_tag} - {g.get('description', '')}\n"
                if g.get('learning_path'):
                    md += f"  - 学习路径: {g['learning_path']}\n"
            md += "\n"

    # ===== 测评验证结果 =====
    assessed_gaps = knowledge_gaps.get("assessed_gaps", [])
    has_checklist_data = checklist and isinstance(checklist, dict) and checklist.get("weak_points")

    if has_checklist_data or assessed_gaps:
        md += "### 📝 知识测评验证结果（真实测评，非推测）\n\n"
        dim_summary = (checklist or {}).get("dimension_summary", {})
        if dim_summary:
            md += "**维度掌握总览：**\n\n"
            md += "| 知识维度 | 掌握程度 | 得分 |\n|---------|---------|------|\n"
            for name, info in dim_summary.items():
                md += f"| {name} | {info.get('status', info.get('level', '-'))} | {info.get('score', '-')} |\n"
            md += "\n"

        weak_points = (checklist or {}).get("weak_points", [])
        if weak_points:
            md += "**已确认薄弱点：**\n\n"
            for wp in weak_points:
                md += f"- **{wp.get('topic', '')}** "
                if wp.get("score") is not None:
                    md += f"({wp.get('score', '?')}分) "
                md += f"- {wp.get('description', '') or wp.get('evidence', '')}\n"
                if wp.get("suggestion"):
                    md += f"  - 💡 建议: {wp['suggestion']}\n"
            md += "\n"

        if assessed_gaps:
            md += "**测评融合分析：**\n\n"
            for ag in assessed_gaps:
                md += f"- **{ag.get('topic', '')}** ({ag.get('level', '')}) - {ag.get('description', '')}\n"
                if ag.get("suggestion"):
                    md += f"  - 💡 {ag['suggestion']}\n"
            md += "\n"

    # ===== 学习建议 =====
    pace = advice.get("reading_pace", {})
    md += "---\n\n## 📋 学习建议\n\n"
    md += f"- **建议每周阅读**: {pace.get('papers_per_week', 3)} 篇\n"
    md += f"- **分配**: {pace.get('distribution', '')}\n"
    md += f"- **里程碑**: {advice.get('milestone', '')}\n\n"

    assessed_focus = advice.get("assessed_weak_focus", [])
    if assessed_focus:
        md += "### 🎯 测评驱动的优先补强方案\n\n"
        for af in assessed_focus:
            md += f"- **{af.get('topic', '')}**\n  - 行动: {af.get('action', '')}\n  - 资源: {af.get('resource', '')}\n\n"

    focus_areas = advice.get("focus_areas", [])
    if focus_areas:
        md += "### 本周关注方向\n"
        for fa in focus_areas:
            md += f"- {fa}\n"
        md += "\n"

    local_courses = [c for c in advice.get("recommended_courses", []) if c.get("source") != "web"]
    if local_courses:
        md += "### 📚 精选学习资源（人工验证）\n\n"
        for c in local_courses:
            md += f"- [{c.get('course_name', '')}]({c.get('course_url', '')}) — 补充: {c.get('gap', '')}\n"
        md += "\n"

    web_results = advice.get("web_search_results", [])
    if web_results:
        md += "### 🌐 网络搜索资源（实时搜索）\n\n"
        for group in web_results:
            md += f"**关于「{group.get('topic', '')}」:**\n\n"
            for r in group.get("resources", []):
                md += f"- [{r.get('title', r.get('url', '链接'))}]({r.get('url', '')})\n"
                if r.get("snippet"):
                    md += f"  - {r['snippet'][:150]}\n"
            md += "\n"

    md += "\n### 本周阅读计划\n\n| 日期 | 任务 | 重点 | 预计时间 |\n|------|------|------|----------|\n"
    for s in advice.get("this_week_reading_schedule", []):
        md += f"| {s.get('day', '')} | {s.get('task', '')} | {s.get('focus', '')} | {s.get('expected_duration_minutes', '')}分钟 |\n"

    filepath = _save_report(user_id, md)
    return {
        "week_label": week_label, "markdown": md, "filepath": filepath,
        "papers_count": len(papers), "created_at": datetime.now().isoformat(),
        "interpretations": interpretations, "knowledge_gaps": knowledge_gaps, "advice": advice,
        "has_assessment": bool(has_checklist_data or assessed_gaps),
        "interest_papers": ip,
        "weak_papers": wp,
        "weekly_learning": weekly_learning,
        "industry_trends": industry_trends or [],
    }


def _save_report(user_id: str, md_content: str) -> str:
    """保存报告到用户专属目录"""
    user_dir = get_user_data_dir(user_id) if user_id else os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "data"
    )
    report_dir = os.path.join(user_dir, "reports")
    os.makedirs(report_dir, exist_ok=True)
    filename = os.path.join(report_dir, f"week_{datetime.now().strftime('%Y_W%W')}.md")
    with open(filename, "w", encoding="utf-8") as f:
        f.write(md_content)
    return filename


def load_report_history(user_id: str = None) -> list[dict]:
    """加载历史报告列表"""
    if user_id:
        report_dir = os.path.join(get_user_data_dir(user_id), "reports")
    else:
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        report_dir = os.path.join(base, "data", "reports")
    if not os.path.isdir(report_dir):
        return []
    reports = []
    for fn in sorted(os.listdir(report_dir), reverse=True):
        if fn.endswith(".md"):
            fp = os.path.join(report_dir, fn)
            with open(fp, "r", encoding="utf-8") as f:
                content = f.read()
            reports.append({"filename": fn, "filepath": fp, "content": content,
                            "preview": content[:300]})
    return reports
