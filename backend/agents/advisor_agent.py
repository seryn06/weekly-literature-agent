from __future__ import annotations
"""Agent 4: 学习建议 - 本地精选 + 实时网络搜索"""
import json
from backend.services.llm_service import call_llm_json
from backend.services.web_search_service import search_learning_resources, search_github_resources, batch_search_for_weak_topics
from backend.config import get_user_config

# ===== 本地精选课程库（高质量、经过人工验证） =====
COURSE_DB = {
    "transformer": [
        {"name": "The Illustrated Transformer (Jay Alammar)", "url": "https://jalammar.github.io/illustrated-transformer/"},
        {"name": "Stanford CS224N: NLP with Deep Learning", "url": "http://web.stanford.edu/class/cs224n/"},
        {"name": "HuggingFace NLP Course", "url": "https://huggingface.co/learn/nlp-course"},
    ],
    "llm_fundamentals": [
        {"name": "Andrej Karpathy: Let's build GPT from scratch", "url": "https://www.youtube.com/watch?v=kCc8FmEb1nY"},
        {"name": "Stanford CS25: Transformers United", "url": "https://web.stanford.edu/class/cs25/"},
        {"name": "Full Stack LLM Bootcamp", "url": "https://fullstackdeeplearning.com/llm-bootcamp/"},
    ],
    "agent_framework": [
        {"name": "LangChain 官方文档与教程", "url": "https://python.langchain.com/docs/"},
        {"name": "LlamaIndex 官方文档", "url": "https://docs.llamaindex.ai/"},
        {"name": "AutoGen Multi-Agent Framework", "url": "https://microsoft.github.io/autogen/"},
        {"name": "CrewAI 文档", "url": "https://docs.crewai.com/"},
    ],
    "prompt_engineering": [
        {"name": "Prompt Engineering Guide (DAIR.AI)", "url": "https://www.promptingguide.ai/"},
        {"name": "OpenAI Prompt Engineering Best Practices", "url": "https://platform.openai.com/docs/guides/prompt-engineering"},
        {"name": "Learn Prompting", "url": "https://learnprompting.org/"},
    ],
    "rag": [
        {"name": "LlamaIndex RAG 教程", "url": "https://docs.llamaindex.ai/en/stable/use_cases/query_engine/"},
        {"name": "LangChain RAG 从入门到精通", "url": "https://python.langchain.com/docs/use_cases/question_answering/"},
    ],
    "fine_tuning": [
        {"name": "HuggingFace PEFT/LoRA 教程", "url": "https://huggingface.co/docs/peft"},
        {"name": "Unsloth LLM Fine-tuning", "url": "https://github.com/unslothai/unsloth"},
    ],
    "rlhf": [
        {"name": "Stanford CS224R: Deep Reinforcement Learning", "url": "https://web.stanford.edu/class/cs224r/"},
        {"name": "TRL (Transformer Reinforcement Learning)", "url": "https://huggingface.co/docs/trl"},
    ],
    "evaluation": [
        {"name": "HELM: Holistic Evaluation of Language Models", "url": "https://crfm.stanford.edu/helm/"},
        {"name": "LMSYS Chatbot Arena", "url": "https://chat.lmsys.org/"},
    ],
    "deployment": [
        {"name": "vLLM: 高性能LLM推理引擎", "url": "https://github.com/vllm-project/vllm"},
        {"name": "HuggingFace TGI 部署指南", "url": "https://huggingface.co/docs/text-generation-inference"},
        {"name": "Ollama 本地模型部署", "url": "https://ollama.com/"},
    ],
    "reasoning": [
        {"name": "Chain-of-Thought Prompting 论文解读", "url": "https://arxiv.org/abs/2201.11903"},
        {"name": "Tree of Thoughts 论文解读", "url": "https://arxiv.org/abs/2305.10601"},
    ],
    "tool_use": [
        {"name": "Gorilla: LLM Tool Use", "url": "https://gorilla.cs.berkeley.edu/"},
        {"name": "ToolBench: Tool Learning Benchmark", "url": "https://github.com/OpenBMB/ToolBench"},
    ],
    "multi_agent": [
        {"name": "Microsoft AutoGen 教程", "url": "https://microsoft.github.io/autogen/docs/Getting-Started"},
        {"name": "CrewAI 入门指南", "url": "https://docs.crewai.com/quickstart"},
        {"name": "MetaGPT 文档", "url": "https://docs.deepwisdom.ai/main/en/"},
    ],
    "code_generation": [
        {"name": "SWE-bench: Code Generation Benchmark", "url": "https://www.swebench.com/"},
        {"name": "HumanEval 评测介绍", "url": "https://arxiv.org/abs/2107.03374"},
    ],
    "vector_database": [
        {"name": "ChromaDB 官方教程", "url": "https://www.trychroma.com/"},
        {"name": "Pinecone 向量数据库教程", "url": "https://www.pinecone.io/learn/"},
        {"name": "Milvus 教程", "url": "https://milvus.io/docs"},
    ],
}


def generate_advice(knowledge_gaps: dict, user_profile: dict = None, week_history: list = None, checklist: dict = None, weekly_learning: dict = None) -> dict:
    """生成 AI Agent / LLM 方向个性化学习建议，融合测评结果"""
    if not user_profile:
        user_profile = get_user_config()
    if not week_history:
        week_history = []

    gaps_str = json.dumps(knowledge_gaps, ensure_ascii=False)[:2500]
    user_str = json.dumps(user_profile, ensure_ascii=False)

    # 构建测评数据上下文
    assessment_hint = ""
    if checklist and isinstance(checklist, dict):
        weak_points = checklist.get("weak_points", [])
        dim_summary = checklist.get("dimension_summary", {})
        weak_names = [name for name, info in dim_summary.items() if info.get("level") in ("薄弱", "不会")]
        assessment_hint = ("\n\n## ⚠️ 真实测评结果（优先响应）:\n"
                          "已确认薄弱维度: " + json.dumps(weak_names, ensure_ascii=False) + "\n"
                          "详细薄弱点: " + json.dumps([{"topic": w.get("topic"), "score": w.get("score", "N/A"), "suggestion": w.get("suggestion", "")} for w in weak_points[:10]], ensure_ascii=False) + "\n"
                          "重要：学习建议必须优先针对上述已确认的薄弱点，给出具体可执行的补强方案。\n")

    # 构建学习行为数据上下文
    learning_hint = ""
    if weekly_learning:
        plans_info = weekly_learning.get("plans", {})
        summaries_info = weekly_learning.get("summaries", {})
        highlights = weekly_learning.get("highlights", {})
        timeline = weekly_learning.get("daily_timeline", [])

        timeline_summary = []
        for day in timeline:
            parts = []
            if day["has_plan"]:
                parts.append(f"计划{day['tasks_total']}个(完成{day['tasks_done']})")
            if day["has_summary"]:
                parts.append(f"总结{day['summary_words']}字")
            status_str = ", ".join(parts) if parts else "无记录"
            timeline_summary.append(f"  {day['weekday']}: {status_str}")

        learning_hint = (f"\n\n## 📊 本周学习行为数据:\n"
                        f"- 计划完成率: {plans_info.get('completion_rate', 0)*100:.0f}% ({plans_info.get('completed', 0)}/{plans_info.get('total', 0)})\n"
                        f"- 任务完成率: {plans_info.get('task_completion_rate', 0)*100:.0f}% ({plans_info.get('completed_tasks', 0)}/{plans_info.get('total_tasks', 0)})\n"
                        f"- 学习总结: {summaries_info.get('total', 0)} 篇，共 {summaries_info.get('total_words', 0)} 字\n"
                        f"- 连续学习: {highlights.get('completion_streak', 0)} 天\n"
                        f"\n每日时间线:\n{chr(10).join(timeline_summary)}\n"
                        f"\n重要：请根据学习节奏数据调整建议的阅读量和任务量。如果用户执行力弱，建议减少每周任务量，提高完成率。\n")

    prompt = (
        "你是AI Agent和大语言模型领域的研究导师，为学生规划学习路径。\n\n"
        "## 知识薄弱点: " + gaps_str + "\n"
        "## 学生背景: " + user_str + "\n"
        "## 已阅读 " + str(len(week_history)) + " 周"
        + assessment_hint + learning_hint + "\n"
        "需要平衡 LLM 基础理论和 Agent 工程实践。\n"
        "输出严格 JSON:\n"
        "{\n"
        '  "reading_pace": {"papers_per_week": 3, "reason": "...", "distribution": "2篇Agent/LLM前沿 + 1篇基础方法"},\n'
        '  "focus_areas": ["近期关注方向1（如：Agent Memory机制）", "近期关注方向2（如：RAG优化策略）"],\n'
        '  "assessed_weak_focus": [{"topic": "测评确认的薄弱点", "action": "具体补强方案", "resource": "推荐资源"}],\n'
        '  "llm_learning": [{"topic": "需要补强的LLM知识", "resource": "推荐资源名称", "url": "链接", "priority": "高/中/低"}],\n'
        '  "agent_learning": [{"topic": "需要补强的Agent技术", "resource": "推荐资源名称", "url": "链接", "priority": "高/中/低"}],\n'
        '  "project_suggestions": [{"name": "练手项目名称", "description": "项目描述（如：用LangChain搭建一个多工具Agent）", "skills": ["技能1", "技能2"]}],\n'
        '  "this_week_reading_schedule": [{"day": "周一", "task": "阅读/实践任务", "focus": "LLM/Agent/Tool", "expected_duration_minutes": 60}],\n'
        '  "execution_advice": {\n'
        '    "ideal_daily_hours": 2,\n'
        '    "suggested_schedule": "建议每天固定时间段学习",\n'
        '    "focus_tip": "提高执行力的建议",\n'
        '    "rest_day": "建议休息日（如周日）"\n'
        '  },\n'
        '  "milestone": "本周里程碑（如：完成一个简单的RAG Agent）"\n'
        "}"
    )
    result = call_llm_json([
        {"role": "system", "content": "你是AI Agent和LLM领域学术规划导师，输出严格JSON。"},
        {"role": "user", "content": prompt},
    ], temperature=0.3)
    if not result or not isinstance(result, dict):
        result = {
            "reading_pace": {"papers_per_week": 3},
            "focus_areas": [],
            "llm_learning": [],
            "agent_learning": [],
            "project_suggestions": [],
            "this_week_reading_schedule": [],
            "milestone": "",
        }

    # ===== 收集所有薄弱主题 =====
    all_weak_topics = _collect_all_weak_topics(knowledge_gaps)

    # ===== ① 本地精选课程匹配 =====
    local_courses = _match_courses(knowledge_gaps)

    # ===== ② 实时网络搜索 =====
    print("  🌐 实时搜索网络学习资源...")
    web_results = batch_search_for_weak_topics(all_weak_topics, max_per_topic=3)

    # ===== 合并：本地精选 + 网络搜索 =====
    result["recommended_courses"] = local_courses
    result["web_search_results"] = web_results

    total_local = len(local_courses)
    total_web = sum(len(w.get("resources", [])) for w in web_results)
    print(f"  📚 本地精选: {total_local} 条 | 🌐 网络搜索: {total_web} 条")

    return result


def _collect_all_weak_topics(knowledge_gaps: dict) -> list[str]:
    """从知识分析结果中收集所有薄弱主题"""
    topics = []
    for key in ["llm_fundamentals_gaps", "agent_technique_gaps", "engineering_gaps",
                "basic_knowledge_gaps", "advanced_knowledge_gaps", "assessed_gaps"]:
        for g in knowledge_gaps.get(key, []):
            t = g.get("topic", "").strip()
            if t and t not in topics:
                topics.append(t)
    return topics


def _match_courses(gaps: dict) -> list[dict]:
    """本地精选课程匹配（COURSE_DB）"""
    recs = []
    seen_urls = set()
    all_topics = _collect_all_weak_topics(gaps)

    for topic in all_topics:
        topic_lower = topic.lower()
        for category, courses in COURSE_DB.items():
            keywords = category.replace("_", " ").split()
            if any(kw in topic_lower for kw in keywords):
                for c in courses:
                    if c["url"] not in seen_urls:
                        seen_urls.add(c["url"])
                        recs.append({
                            "gap": topic,
                            "course_name": c["name"],
                            "course_url": c["url"],
                            "category": category,
                            "source": "curated",  # 标记为精选
                        })
    return recs
