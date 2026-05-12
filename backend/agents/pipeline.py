"""Agent 编排器 - 7 步全链路打通（支持多用户）"""
from backend.agents.fetch_agent import fetch_weekly_papers
from backend.agents.interpret_agent import batch_interpret
from backend.agents.knowledge_agent import analyze_knowledge_gaps, update_knowledge_profile
from backend.agents.advisor_agent import generate_advice
from backend.agents.report_agent import generate_report
from backend.agents.assessment_agent import load_checklist
from backend.services.weekly_data_service import aggregate_weekly_learning_data
from backend.services.trend_service import fetch_industry_trends
from backend.config import get_user_config


def _extract_weak_topics(checklist: dict) -> list[str]:
    """从测评清单中提取薄弱维度名称"""
    if not checklist:
        return []
    weak_topics = []
    for dim_name, info in checklist.get("dimension_summary", {}).items():
        level = info.get("level", "")
        if level in ("薄弱", "不会"):
            weak_topics.append(dim_name)
    for wp in checklist.get("weak_points", []):
        t = wp.get("topic", "").strip()
        if t and t not in weak_topics:
            weak_topics.append(t)
    return weak_topics


def run_weekly_pipeline(user_profile: dict = None, user_id: str = None) -> dict:
    """
    完整每周流程，综合学习数据 + 文献 + 总结 + 行业趋势。
    user_id: 当前登录用户的 ID，用于数据隔离。
    """
    if not user_profile:
        user_profile = get_user_config()

    # ===== Step 0: 聚合本周学习数据 =====
    print("Step 0: 聚合本周学习数据...")
    weekly_learning = aggregate_weekly_learning_data(user_id)
    plans_total = weekly_learning["plans"]["total"]
    plans_completed = weekly_learning["plans"]["completed"]
    summaries_total = weekly_learning["summaries"]["total"]
    print(f"  📊 本周计划: {plans_total} 个 (完成 {plans_completed} 个)")
    print(f"  📝 本周总结: {summaries_total} 篇")
    print(f"  📅 学习天数: {weekly_learning['highlights']['completion_streak']} 天连续")

    # ===== Step 1: 加载测评清单 =====
    checklist = load_checklist(user_id)
    weak_topics = _extract_weak_topics(checklist) if checklist else []
    if checklist:
        print(f"  📋 已加载测评清单: {checklist.get('weak_count', 0)} 个薄弱点")
        print(f"  📋 薄弱维度: {weak_topics}")
    else:
        print("  ℹ️ 暂无测评数据，使用默认兴趣关键词")

    # ===== Step 2: 获取文献 =====
    print("Step 2: 获取最新文献...")
    original_topics = user_profile.get("interests", [])
    all_papers = fetch_weekly_papers(
        topics=original_topics,
        weak_topics=weak_topics,
    )
    interest_papers = [p for p in all_papers if p.get("search_purpose") != "weak_topic"]
    weak_papers = [p for p in all_papers if p.get("search_purpose") == "weak_topic"]
    print(f"  -> 兴趣文献: {len(interest_papers)} 篇 | 薄弱点文献: {len(weak_papers)} 篇")

    # ===== Step 2.5: 抓取行业动态 =====
    print("Step 2.5: 抓取行业动态...")
    industry_trends = fetch_industry_trends(
        topics=original_topics[:3],
        max_results=5,
    )
    print(f"  -> 行业动态: {len(industry_trends)} 条")

    # ===== Step 3: 解读文献 =====
    print("Step 3: 解读文献...")
    to_interpret = interest_papers[:5] + weak_papers[:3]
    seen_titles = set()
    unique_to_interpret = []
    for p in to_interpret:
        key = p.get("title", "")
        if key not in seen_titles:
            seen_titles.add(key)
            unique_to_interpret.append(p)
    interpretations = batch_interpret(unique_to_interpret[:8], user_profile)
    print(f"  -> 解读 {len(interpretations)} 篇")

    # ===== Step 4: 知识分析 =====
    print("Step 4: 分析知识薄弱点...")
    knowledge_gaps = analyze_knowledge_gaps(
        interpretations, user_profile,
        checklist=checklist, weekly_learning=weekly_learning,
    )
    update_knowledge_profile(gaps=knowledge_gaps, user_id=user_id)
    print(f"  -> LLM基础薄弱点: {len(knowledge_gaps.get('llm_fundamentals_gaps', []))}")
    print(f"  -> Agent技术薄弱点: {len(knowledge_gaps.get('agent_technique_gaps', []))}")
    print(f"  -> 工程实践薄弱点: {len(knowledge_gaps.get('engineering_gaps', []))}")

    # ===== Step 5: 学习建议 =====
    print("Step 5: 生成学习建议...")
    advice = generate_advice(
        knowledge_gaps, user_profile,
        checklist=checklist, weekly_learning=weekly_learning,
    )
    print(f"  -> 建议每周 {advice.get('reading_pace', {}).get('papers_per_week', '?')} 篇")

    # ===== Step 6: 生成报告 =====
    print("Step 6: 生成综合周报...")
    report = generate_report(
        all_papers, interpretations, knowledge_gaps, advice,
        user_id=user_id,
        checklist=checklist,
        interest_papers=interest_papers,
        weak_papers=weak_papers,
        weekly_learning=weekly_learning,
        industry_trends=industry_trends,
    )
    print(f"  -> 报告已保存: {report.get('filepath', '')}")

    return report
