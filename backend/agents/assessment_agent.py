from __future__ import annotations
"""Agent 6: 知识测评 Agent - 通过问答真实评估用户知识水平，生成薄弱点清单"""
import json
import os
from backend.services.llm_service import call_llm, call_llm_json
from backend.config import get_user_config
from backend.services.auth_service import get_user_data_dir

# AI/Agent/LLM 领域知识维度和考察要点
KNOWLEDGE_DIMENSIONS = [
    {"id": "transformer", "name": "Transformer 架构", "description": "自注意力机制、多头注意力、位置编码等"},
    {"id": "prompt_engineering", "name": "Prompt Engineering", "description": "提示词设计、Few-shot、CoT 等技术"},
    {"id": "rag", "name": "RAG 检索增强生成", "description": "向量检索、文档切块、混合搜索等"},
    {"id": "agent_framework", "name": "Agent 框架设计", "description": "规划、工具调用、记忆、反思等机制"},
    {"id": "tool_use", "name": "工具调用 (Tool Use)", "description": "Function Calling、API 集成、工具链编排"},
    {"id": "multi_agent", "name": "多 Agent 协作", "description": "多智能体通信、角色分配、任务分解"},
    {"id": "reasoning", "name": "推理能力", "description": "Chain-of-Thought、Tree of Thoughts、规划算法"},
    {"id": "llm_training", "name": "LLM 训练与微调", "description": "预训练、SFT、RLHF、LoRA/QLoRA"},
    {"id": "evaluation", "name": "LLM 评测", "description": "基准测试、自动评估、HumanEval/MMLU 等"},
    {"id": "deployment", "name": "模型部署与优化", "description": "推理加速、量化、vLLM/TGI 等"},
    {"id": "code_gen", "name": "代码生成", "description": "代码助手、SWE-bench、程序合成"},
    {"id": "alignment", "name": "对齐与安全", "description": "RLHF、DPO、宪法AI、安全性评估"},
]


def generate_assessment_questions(user_profile: dict = None) -> list[dict]:
    """
    根据用户研究方向，生成针对性测评问题。
    每个知识维度 1-2 道题，覆盖面广。
    """
    if not user_profile:
        user_profile = get_user_config()

    prompt = f"""你是 AI Agent 和大语言模型领域的资深面试官。
根据用户的研究方向和兴趣，生成一套知识测评题。

## 用户信息
研究方向: {user_profile.get('research_direction', 'AI Agent')}
知识水平: {user_profile.get('knowledge_level', '进阶')}
兴趣: {json.dumps(user_profile.get('interests', []), ensure_ascii=False)}

## 测评维度
{json.dumps([{"id": d["id"], "name": d["name"], "desc": d["description"]} for d in KNOWLEDGE_DIMENSIONS], ensure_ascii=False, indent=2)}

## 要求
- 每个维度生成 1 道题，共 {len(KNOWLEDGE_DIMENSIONS)} 道题
- 题目类型混合：概念解释、技术辨析、场景应用
- 难度根据用户自报水平调整（基础=概念题为主，进阶=原理+应用，高阶=设计+优化）
- 每道题有标准答案要点，用于后续评分

输出严格 JSON:
{{
  "questions": [
    {{
      "id": 1,
      "dimension": "transformer",
      "dimension_name": "Transformer 架构",
      "question": "具体问题文本",
      "hint": "提示（可选，帮助回忆）",
      "answer_points": ["得分要点1", "得分要点2", "得分要点3"],
      "difficulty": "基础/进阶/高阶"
    }}
  ]
}}"""

    result = call_llm_json([
        {"role": "system", "content": "你是AI领域的知识测评专家，输出严格JSON。"},
        {"role": "user", "content": prompt},
    ])

    if not result or "questions" not in result:
        # fallback: 返回默认问题
        return _fallback_questions()

    return result["questions"]


def evaluate_answer(question: dict, user_answer: str, chat_history: list = None) -> dict:
    """
    评估用户对单个问题的回答，返回评分和反馈。
    """
    prompt = f"""你是 AI 领域的知识测评专家，评估学生的回答。

## 题目
维度: {question.get('dimension_name', '')}
问题: {question.get('question', '')}
难度: {question.get('difficulty', '进阶')}
标准答案要点: {json.dumps(question.get('answer_points', []), ensure_ascii=False)}

## 学生回答
{user_answer}

## 评分标准
- 回答覆盖了关键要点 → 得分高
- 回答有错误或遗漏 → 指出具体问题
- 完全不会 → 标记为薄弱点

输出严格 JSON:
{{
  "score": 0-100,
  "level": "熟练/一般/薄弱/不会",
  "feedback": "简短反馈，指出对错和遗漏点",
  "missing_points": ["学生遗漏的知识点"],
  "suggestion": "针对这个薄弱点的学习建议"
}}"""

    result = call_llm_json([
        {"role": "system", "content": "你是知识测评专家，输出严格JSON。"},
        {"role": "user", "content": prompt},
    ])

    if not result or not isinstance(result, dict):
        result = {
            "score": 50, "level": "一般",
            "feedback": "评分失败，请重试",
            "missing_points": [], "suggestion": ""
        }
    result["question"] = question
    return result


def chat_assess(user_message: str, chat_history: list = None, user_profile: dict = None) -> dict:
    """
    对话式测评：用户自由提问或回答，Agent 判断其知识水平。
    返回回复 + 从对话中识别的薄弱点。
    """
    if not user_profile:
        user_profile = get_user_config()

    system_prompt = f"""你是 AI Agent 和大语言模型领域的资深导师，正在进行一对一的知识测评对话。

## 用户背景
研究方向: {user_profile.get('research_direction', 'AI Agent')}
自报水平: {user_profile.get('knowledge_level', '进阶')}

## 你的任务
1. 回答用户的问题，观察其对概念的理解深度
2. 适当追问，测试用户是否真正理解
3. 如果用户暴露了知识盲区，温和指出并记录
4. 用通俗易懂的语言解释复杂概念

## 输出要求
在回复用户的同时，输出严格 JSON:
{{
  "reply": "你的回复内容（自然对话风格）",
  "identified_gaps": [
    {{
      "topic": "识别到的薄弱知识点",
      "dimension": "对应维度（如 transformer/rag/agent_framework 等）",
      "evidence": "从对话中判断的依据",
      "severity": "高/中/低",
      "suggestion": "建议怎么补"
    }}
  ],
  "follow_up_question": "可以继续追问的问题（可选）"
}}"""

    messages = [{"role": "system", "content": system_prompt}]
    if chat_history:
        for msg in chat_history[-10:]:  # 最近10轮
            messages.append(msg)
    messages.append({"role": "user", "content": user_message})

    result = call_llm_json(messages, temperature=0.4)

    if not result or not isinstance(result, dict):
        # fallback: 用纯文本回复
        raw = call_llm(messages, temperature=0.4)
        result = {
            "reply": raw or "抱歉，我暂时无法回复。",
            "identified_gaps": [],
            "follow_up_question": ""
        }

    return result


def generate_checklist(assessment_results: list[dict], chat_gaps: list[dict] = None, user_id: str = None) -> dict:
    """
    汇总所有测评结果，生成完整的薄弱点清单。
    assessment_results: evaluate_answer 的结果列表
    chat_gaps: 对话中识别的薄弱点
    """
    all_gaps = []

    # 从问答测评中提取
    for r in assessment_results:
        q = r.get("question", {})
        level = r.get("level", "一般")
        if level in ("薄弱", "不会"):
            all_gaps.append({
                "topic": q.get("dimension_name", q.get("dimension", "")),
                "dimension": q.get("dimension", ""),
                "score": r.get("score", 50),
                "level": level,
                "missing_points": r.get("missing_points", []),
                "suggestion": r.get("suggestion", ""),
                "source": "问答测评",
            })

    # 从对话中提取
    if chat_gaps:
        for g in chat_gaps:
            all_gaps.append({
                "topic": g.get("topic", ""),
                "dimension": g.get("dimension", ""),
                "level": "薄弱",
                "severity": g.get("severity", "中"),
                "evidence": g.get("evidence", ""),
                "suggestion": g.get("suggestion", ""),
                "source": "对话识别",
            })

    # 去重（同维度取最低分）
    dim_map = {}
    for g in all_gaps:
        dim = g.get("dimension", g.get("topic", ""))
        if dim not in dim_map or g.get("score", 0) < dim_map[dim].get("score", 100):
            dim_map[dim] = g

    # 生成维度总览
    dimension_summary = {}
    for r in assessment_results:
        q = r.get("question", {})
        dim = q.get("dimension_name", q.get("dimension", ""))
        level = r.get("level", "一般")
        score = r.get("score", 50)
        dimension_summary[dim] = {
            "dimension_id": q.get("dimension", ""),
            "level": level,
            "score": score,
            "status": "熟练" if level == "熟练" else "一般" if level == "一般" else "❌ 薄弱" if level == "薄弱" else "❌ 不会",
        }

    checklist = {
        "title": "AI Agent / LLM 知识薄弱点清单",
        "total_dimensions": len(KNOWLEDGE_DIMENSIONS),
        "weak_count": len(dim_map),
        "strong_count": sum(1 for v in dimension_summary.values() if v["level"] == "熟练"),
        "dimension_summary": dimension_summary,
        "weak_points": list(dim_map.values()),
        "all_results": assessment_results,
    }

    # 持久化
    _save_checklist(checklist, user_id)

    return checklist


def _save_checklist(checklist: dict, user_id: str = None) -> str:
    """保存清单到用户专属目录"""
    from datetime import datetime
    if user_id:
        user_dir = get_user_data_dir(user_id)
    else:
        user_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "data"
        )
    path = os.path.join(user_dir, "checklist_latest.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    checklist["updated_at"] = datetime.now().isoformat()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(checklist, f, ensure_ascii=False, indent=2)
    return path


def load_checklist(user_id: str = None) -> dict:
    """加载最新清单"""
    if user_id:
        user_dir = get_user_data_dir(user_id)
    else:
        user_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "data"
        )
    path = os.path.join(user_dir, "checklist_latest.json")
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def save_checklist(checklist: dict, user_id: str = None) -> str:
    """保存用户编辑后的清单"""
    return _save_checklist(checklist, user_id)


def _fallback_questions() -> list[dict]:
    """fallback 问题（当 LLM 生成失败时使用）"""
    return [
        {"id": 1, "dimension": "transformer", "dimension_name": "Transformer 架构",
         "question": "请简述 Transformer 中自注意力机制（Self-Attention）的计算过程，以及为什么它比 RNN 更适合并行计算？",
         "hint": "考虑 Q/K/V 矩阵和 softmax",
         "answer_points": ["Q/K/V 线性变换", "注意力分数计算", "并行性优势"], "difficulty": "进阶"},
        {"id": 2, "dimension": "prompt_engineering", "dimension_name": "Prompt Engineering",
         "question": "什么是 Chain-of-Thought (CoT) 提示？请举例说明它如何提升 LLM 的推理能力。",
         "hint": "思考 step-by-step",
         "answer_points": ["思维链定义", "推理步骤分解", "Few-shot CoT 示例"], "difficulty": "进阶"},
        {"id": 3, "dimension": "rag", "dimension_name": "RAG 检索增强生成",
         "question": "RAG 系统中，文档切块（Chunking）策略有哪些？如何选择合适的 chunk size？",
         "hint": "固定大小、语义切块、重叠",
         "answer_points": ["切块策略类型", "chunk size 权衡", "重叠窗口作用"], "difficulty": "进阶"},
        {"id": 4, "dimension": "agent_framework", "dimension_name": "Agent 框架设计",
         "question": "一个 AI Agent 系统通常包含哪些核心模块？请描述 ReAct 模式的工作流程。",
         "hint": "思考推理+行动的循环",
         "answer_points": ["核心模块：规划/工具/记忆", "ReAct 循环", "观察-思考-行动"], "difficulty": "进阶"},
        {"id": 5, "dimension": "tool_use", "dimension_name": "工具调用",
         "question": "LLM 是如何实现 Function Calling（工具调用）的？它和普通的文本生成有什么区别？",
         "hint": "结构化输出、API 调用",
         "answer_points": ["函数描述注入", "结构化参数生成", "执行与返回"], "difficulty": "进阶"},
    ]
