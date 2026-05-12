from __future__ import annotations
"""Agent 3: 知识分析 - 融合文献分析 + 真实测评结果"""
import json
import os
from backend.services.llm_service import call_llm_json
from backend.config import get_user_config
from backend.services.auth_service import get_user_data_dir


def analyze_knowledge_gaps(
    interpretations: list[dict],
    user_profile: dict = None,
    checklist: dict = None,
    weekly_learning: dict = None,
) -> dict:
    """
    分析知识薄弱点，融合两个来源：
    1. 文献解读中暴露的前置知识要求（LLM 分析）
    2. 测评 Agent 的真实测评结果（已验证）
    """
    if not user_profile:
        user_profile = get_user_config()

    cs_methods, architectures, prereqs, datasets = [], [], [], []
    for interp in interpretations:
        cs_methods.append(interp.get("methods", ""))
        architectures.append(interp.get("architecture", ""))
        prereqs.extend(interp.get("prerequisites", []))
        datasets.append(interp.get("datasets_benchmarks", ""))

    # ===== 构建测评数据上下文 =====
    assessment_context = ""
    assessed_gaps = []
    if checklist and isinstance(checklist, dict):
        weak_points = checklist.get("weak_points", [])
        dim_summary = checklist.get("dimension_summary", {})
        assessment_context = f"""

## ⚠️ 用户的真实测评结果（已验证，优先级最高）：
维度总览: {json.dumps(dim_summary, ensure_ascii=False)}
已确认薄弱点: {json.dumps([{"topic": w.get("topic"), "level": w.get("level", w.get("severity")), "score": w.get("score", "N/A")} for w in weak_points], ensure_ascii=False)}

重要：以下薄弱点是用户通过真实问答/对话测评得出的，不是推测。请将这些已确认的薄弱点作为分析的基准，优先整合到输出结果中。"""

        # 提取已确认薄弱点，作为独立字段
        for wp in weak_points:
            assessed_gaps.append({
                "topic": wp.get("topic", ""),
                "description": wp.get("description", "") or wp.get("evidence", ""),
                "level": wp.get("level", wp.get("severity", "薄弱")),
                "score": wp.get("score", 0),
                "source": "真实测评 (" + wp.get("source", "测评") + ")",
                "missing_points": wp.get("missing_points", []),
                "suggestion": wp.get("suggestion", ""),
            })

    # ===== 构建学习数据上下文 =====
    learning_context = ""
    if weekly_learning:
        plans_info = weekly_learning.get("plans", {})
        summaries_info = weekly_learning.get("summaries", {})
        timeline = weekly_learning.get("daily_timeline", [])
        highlights = weekly_learning.get("highlights", {})

        # 构建每日学习时间线摘要
        timeline_summary = []
        for day in timeline:
            parts = []
            if day["has_plan"]:
                parts.append(f"计划{day['tasks_total']}个任务(完成{day['tasks_done']})")
            if day["has_summary"]:
                parts.append(f"总结{day['summary_words']}字")
            status_str = ", ".join(parts) if parts else "无记录"
            timeline_summary.append(f"  {day['weekday']}({day['date']}): {status_str}")

        # 构建总结内容摘要
        summary_previews = []
        for sp in summaries_info.get("previews", []):
            summary_previews.append(f"  [{sp['date']}]: {sp['preview']}")

        learning_context = f"""\n\n## 📊 本周学习行为数据（真实记录）：
- 学习计划: {plans_info.get('total', 0)} 个，完成 {plans_info.get('completed', 0)} 个 (完成率 {plans_info.get('completion_rate', 0)*100:.0f}%)
- 子任务: {plans_info.get('total_tasks', 0)} 个，完成 {plans_info.get('completed_tasks', 0)} 个 (完成率 {plans_info.get('task_completion_rate', 0)*100:.0f}%)
- 学习总结: {summaries_info.get('total', 0)} 篇，共 {summaries_info.get('total_words', 0)} 字
- 连续学习天数: {highlights.get('completion_streak', 0)} 天
\n每日时间线:
{chr(10).join(timeline_summary)}
\n总结内容摘要:
{chr(10).join(summary_previews[:5])}

重要：请结合学习行为数据，分析用户的实际学习情况。如果用户某天无记录，说明执行力不足；如果计划完成率低，需要针对性建议。"""

    prompt = (
        "你是AI Agent和大语言模型领域的资深导师，分析学生的知识薄弱点和学习情况。\n\n"
        "## 文献涉及的技术方法: " + json.dumps(cs_methods[:15], ensure_ascii=False) + "\n"
        "## 文献涉及的系统架构: " + json.dumps(architectures[:15], ensure_ascii=False) + "\n"
        "## 文献涉及的数据集/基准: " + json.dumps(datasets[:15], ensure_ascii=False) + "\n"
        "## 文献要求的前置知识: " + json.dumps(prereqs[:20], ensure_ascii=False) + "\n"
        "## 学生背景: " + json.dumps(user_profile, ensure_ascii=False) + "\n"
        + assessment_context + learning_context + "\n\n"
        "从 AI Agent 系统构建和 LLM 应用两个维度分析知识薄弱点，同时评估学习执行力。\n"
        "如果有测评数据，请将测评已确认的薄弱点与文献分析结果进行融合，避免重复。\n"
        "输出严格 JSON:\n"
        "{\n"
        '  "llm_fundamentals_gaps": [{"topic": "缺失的LLM基础知识", "description": "为什么需要这个知识", "urgency": "高/中/低", "source": "文献分析/真实测评"}],\n'
        '  "agent_technique_gaps": [{"topic": "缺失的Agent技术", "description": "对理解/复现论文的影响", "urgency": "高/中/低", "source": "文献分析/真实测评"}],\n'
        '  "engineering_gaps": [{"topic": "缺失的工程实践能力", "description": "如框架使用、部署、评测等", "urgency": "高/中/低", "source": "文献分析/真实测评"}],\n'
        '  "assessed_gaps": [{"topic": "测评确认的薄弱点", "description": "描述", "level": "薄弱/不会", "score": 30, "source": "真实测评", "suggestion": "建议"}],\n'
        '  "basic_knowledge_gaps": [{"topic": "基础薄弱点", "description": "描述", "urgency": "高/中/低"}],\n'
        '  "advanced_knowledge_gaps": [{"topic": "高阶薄弱点", "description": "描述", "urgency": "高/中/低", "learning_path": "建议学习路径"}],\n'
        '  "knowledge_map": {\n'
        '    "Transformer架构": "良好/一般/薄弱",\n'
        '    "注意力机制": "良好/一般/薄弱",\n'
        '    "Prompt Engineering": "良好/一般/薄弱",\n'
        '    "RAG检索增强生成": "良好/一般/薄弱",\n'
        '    "Agent框架设计": "良好/一般/薄弱",\n'
        '    "工具调用(Tool Use)": "良好/一般/薄弱",\n'
        '    "多Agent协作": "良好/一般/薄弱",\n'
        '    "思维链/推理": "良好/一般/薄弱",\n'
        '    "LLM微调与训练": "良好/一般/薄弱",\n'
        '    "RLHF/对齐技术": "良好/一般/薄弱",\n'
        '    "代码生成与执行": "良好/一般/薄弱",\n'
        '    "LLM评测与基准": "良好/一般/薄弱",\n'
        '    "LangChain/LlamaIndex": "良好/一般/薄弱",\n'
        '    "向量数据库": "良好/一般/薄弱",\n'
        '    "模型部署与优化": "良好/一般/薄弱"\n'
        '  },\n'
        '  "overall_assessment": "总体评估和提升建议",\n'
        '  "learning_assessment": {\n'
        '    "execution_score": 80,\n'
        '    "consistency": "学习是否规律（如：每天固定学习/偶尔突击）",\n'
        '    "strengths": ["本周做得好的方面"],\n'
        '    "weaknesses": ["本周需要改进的方面"],\n'
        '    "suggestions": ["改进建议"]\n'
        '  }\n'
        "}"
    )
    result = call_llm_json([
        {"role": "system", "content": "你是AI Agent和LLM领域资深导师，输出严格JSON。"},
        {"role": "user", "content": prompt},
    ])
    if not result or not isinstance(result, dict):
        result = {
            "llm_fundamentals_gaps": [],
            "agent_technique_gaps": [],
            "engineering_gaps": [],
            "assessed_gaps": [],
            "basic_knowledge_gaps": [],
            "advanced_knowledge_gaps": [],
            "knowledge_map": {},
            "overall_assessment": "分析失败",
            "learning_assessment": {
                "execution_score": 0,
                "consistency": "无数据",
                "strengths": [],
                "weaknesses": [],
                "suggestions": [],
            },
        }

    # 确保 assessed_gaps 包含测评数据（即使 LLM 没完整输出）
    if assessed_gaps and not result.get("assessed_gaps"):
        result["assessed_gaps"] = assessed_gaps

    return result


def update_knowledge_profile(gaps: dict, user_id: str = None) -> None:
    """持久化知识档案"""
    from datetime import datetime
    if user_id:
        user_dir = get_user_data_dir(user_id)
    else:
        user_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "data"
        )
    path = os.path.join(user_dir, "knowledge_profile.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    profile = {}
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            profile = json.load(f)
    week_key = datetime.now().strftime("%Y-W%W")
    profile[week_key] = gaps
    with open(path, "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2)
