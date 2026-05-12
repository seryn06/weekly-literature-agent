from __future__ import annotations
"""Agent 2: 文献解读 - AI Agent / LLM 方向"""
from backend.services.llm_service import call_llm_json
from backend.config import get_user_config


def interpret_paper(paper: dict, user_profile: dict = None) -> dict:
    """解读单篇文献，针对 AI Agent / LLM 研究方向"""
    if not user_profile:
        user_profile = get_user_config()

    prompt = f"""你是 AI Agent 和大语言模型领域的研究导师，为研究生深度解读学术论文。

## 论文
标题: {paper.get('title', '')}
摘要: {paper.get('abstract', '')}

## 学生
研究方向: {user_profile.get('research_direction', 'AI Agent / LLM')}
水平: {user_profile.get('knowledge_level', '研究生')}

请从以下角度深度解读，输出严格 JSON:
{{
    "summary": "3-5句通俗摘要，突出AI/Agent技术创新点和应用价值",
    "research_question": "研究的核心问题（如：Agent如何做规划？LLM如何调用工具？）",
    "methods": "使用的核心技术方法（如：ReAct、Chain-of-Thought、RAG、Fine-tuning、RLHF等）",
    "architecture": "系统架构或框架设计（如：Multi-Agent协作、Tool-Use流程、Memory机制等）",
    "key_findings": ["核心发现1", "核心发现2", "核心发现3"],
    "innovations": "主要创新点（方法创新/架构创新/应用创新）",
    "limitations": "局限性和未来改进方向",
    "datasets_benchmarks": "使用的数据集或评测基准（如：HotpotQA、HumanEval、MMLU等）",
    "related_to_user": "与学生的关联（直接相关/间接相关/方法论参考）",
    "difficulty": "基础/进阶/高阶",
    "reading_time_minutes": 30,
    "prerequisites": ["前置知识1（如Transformer基础）", "前置知识2（如强化学习基础）"],
    "why_read": "为什么值得读（对Agent/LLM研究的价值）",
    "reproducibility": "代码/数据是否开源，复现难度",
    "hot_topics": ["相关热门研究方向1", "相关热门研究方向2"]
}}"""
    result = call_llm_json([
        {"role": "system", "content": "输出严格JSON，无额外解释。你是AI Agent和LLM领域资深研究专家。"},
        {"role": "user", "content": prompt},
    ])
    if not result or not isinstance(result, dict):
        result = {
            "summary": "解读失败", "difficulty": "进阶", "key_findings": [],
            "prerequisites": [], "methods": "", "architecture": "",
            "hot_topics": [], "datasets_benchmarks": "",
        }
    result["paper"] = paper
    return result


def batch_interpret(papers: list[dict], user_profile: dict = None) -> list[dict]:
    """批量解读并按 Agent/LLM 相关性排序"""
    results = []
    for paper in papers:
        interp = interpret_paper(paper, user_profile)
        results.append(interp)
    results.sort(key=lambda x: _priority_score(x, user_profile or {}), reverse=True)
    return results


def _priority_score(interp: dict, user_profile: dict) -> float:
    """Agent/LLM 研究相关性打分"""
    score = 0.0
    relation = interp.get("related_to_user", "")
    if "直接相关" in relation:
        score += 3.0
    elif "间接相关" in relation:
        score += 1.5
    elif "方法论参考" in relation:
        score += 1.0
    level = user_profile.get("knowledge_level", "进阶")
    if interp.get("difficulty") == level:
        score += 2.0
    # 开源加分
    if interp.get("reproducibility") and "开源" in str(interp.get("reproducibility", "")):
        score += 1.0
    # 热门话题加分
    score += min(len(interp.get("hot_topics", [])) * 0.5, 2.0)
    # 引用量加分
    score += min(interp.get("paper", {}).get("citations", 0) / 100, 2.0)
    return score
