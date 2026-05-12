"""API routes for Weekly Literature Agent（支持多用户）"""
import json
from flask import Blueprint, jsonify, request, g
from backend.agents.pipeline import run_weekly_pipeline
from backend.agents.report_agent import load_report_history
from backend.agents.fetch_agent import fetch_weekly_papers
from backend.agents.interpret_agent import interpret_paper
from backend.config import get_config, get_user_config, save_user_config, load_config
from backend.agents.knowledge_agent import analyze_knowledge_gaps, update_knowledge_profile
from backend.agents.advisor_agent import generate_advice
from backend.agents.assessment_agent import (
    generate_assessment_questions, evaluate_answer, chat_assess,
    generate_checklist, load_checklist, save_checklist,
)
from backend.services.plan_service import (
    load_plans, add_plan, update_plan, delete_plan, generate_ai_plans,
    generate_ai_plans_stream,
)
from backend.services.summary_service import (
    list_summaries, get_summary, create_summary, update_summary,
    delete_summary, upload_summary, get_heatmap_data,
)
from backend.services.cnblogs_service import (
    get_cnblogs_config, save_cnblogs_config,
    push_to_cnblogs, test_cnblogs_connection,
)
from backend.services.weekly_data_service import aggregate_weekly_learning_data, get_recent_n_weeks_data


def _uid():
    """获取当前登录用户的 user_id"""
    return getattr(g, "user_id", None)


def _uname():
    """获取当前登录用户的 username"""
    return getattr(g, "username", None)


def _user_ctx():
    """获取当前用户的 (user_id, username)"""
    return _uid(), _uname()


api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "message": "Weekly Literature Agent is running"})


@api_bp.route("/config", methods=["GET"])
def get_config_api():
    cfg = get_config()
    user_cfg = get_user_config(_uid())
    return jsonify({"user": user_cfg, "server": cfg.get("server", {}),
                     "serpapi_key": cfg.get("serpapi", {}).get("key", "")})


@api_bp.route("/config", methods=["PUT"])
def update_config():
    data = request.json or {}
    uid = _uid()
    # 用户配置写入每用户独立文件
    user_updates = {}
    for key in ["name", "research_direction", "knowledge_level", "interests", "papers_read"]:
        if key in data:
            user_updates[key] = data[key]
    if user_updates:
        save_user_config(uid, user_updates)
    # SerpAPI key 仍写入全局 config.yaml
    if "serpapi_key" in data:
        cfg = load_config()
        if "serpapi" not in cfg:
            cfg["serpapi"] = {}
        cfg["serpapi"]["key"] = data["serpapi_key"]
        import yaml, os
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))), "config.yaml")
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump(cfg, f, allow_unicode=True, default_flow_style=False)
    return jsonify({"status": "ok", "config": get_user_config(uid)})


@api_bp.route("/weekly/run", methods=["POST"])
def run_weekly():
    try:
        user_profile = get_user_config(_uid())
        data = request.get_json(silent=True) or {}
        if data:
            user_profile.update(data)
        report = run_weekly_pipeline(user_profile, user_id=_uid())
        return jsonify({"status": "ok", "report": report})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/reports", methods=["GET"])
def list_reports():
    reports = load_report_history(user_id=_uid())
    return jsonify({"status": "ok", "reports": reports})


@api_bp.route("/papers/fetch", methods=["POST"])
def fetch_papers():
    try:
        from backend.services.paper_cache import get_cached_papers, save_cached_papers
        data = request.json or {}
        force = data.get("force", False)
        topics = data.get("topics") or get_user_config(_uid()).get("interests", [])

        # 构造缓存 key
        topic_key = ",".join(sorted(topics))
        cache_key = "search:" + topic_key

        if not force:
            cached = get_cached_papers(_uid(), cache_key)
            if cached is not None:
                return jsonify({"status": "ok", "papers": cached, "count": len(cached), "cached": True})

        papers = fetch_weekly_papers(topics=topics)
        save_cached_papers(_uid(), cache_key, papers)
        return jsonify({"status": "ok", "papers": papers, "count": len(papers), "cached": False})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/papers/interpret", methods=["POST"])
def interpret_single():
    try:
        data = request.json or {}
        paper = data.get("paper", {})
        if not paper.get("title"):
            return jsonify({"status": "error", "message": "Missing paper title"}), 400
        result = interpret_paper(paper, get_user_config(_uid()))
        return jsonify({"status": "ok", "interpretation": result})
    except Exception as e:
        return jsonify({"status": "error", "message": "文献解读失败: " + str(e)}), 500


@api_bp.route("/knowledge/analyze", methods=["POST"])
def analyze_knowledge():
    try:
        data = request.json or {}
        interpretations = data.get("interpretations", [])
        gaps = analyze_knowledge_gaps(interpretations, get_user_config(_uid()))
        update_knowledge_profile(gaps, user_id=_uid())
        return jsonify({"status": "ok", "gaps": gaps})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/advice", methods=["POST"])
def get_advice():
    try:
        data = request.json or {}
        gaps = data.get("knowledge_gaps", {})
        advice = generate_advice(gaps, get_user_config(_uid()))
        return jsonify({"status": "ok", "advice": advice})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ========== 知识测评 API ==========

@api_bp.route("/assessment/questions", methods=["POST"])
def get_assessment_questions():
    try:
        questions = generate_assessment_questions(get_user_config(_uid()))
        return jsonify({"status": "ok", "questions": questions, "count": len(questions)})
    except Exception as e:
        return jsonify({"status": "error", "message": "生成题目失败: " + str(e)}), 500


@api_bp.route("/assessment/evaluate", methods=["POST"])
def evaluate_assessment_answer():
    try:
        data = request.get_json(silent=True) or {}
        question = data.get("question", {})
        answer = data.get("answer", "")
        if not answer.strip():
            return jsonify({"status": "error", "message": "回答不能为空"}), 400
        result = evaluate_answer(question, answer)
        return jsonify({"status": "ok", "evaluation": result})
    except Exception as e:
        return jsonify({"status": "error", "message": "评估失败: " + str(e)}), 500


@api_bp.route("/assessment/chat", methods=["POST"])
def assessment_chat():
    try:
        data = request.get_json(silent=True) or {}
        message = data.get("message", "")
        history = data.get("history", [])
        if not message.strip():
            return jsonify({"status": "error", "message": "消息不能为空"}), 400
        result = chat_assess(message, history, get_user_config(_uid()))
        return jsonify({"status": "ok", "reply": result.get("reply", ""),
                         "gaps": result.get("identified_gaps", []),
                         "follow_up": result.get("follow_up_question", "")})
    except Exception as e:
        return jsonify({"status": "error", "message": "对话失败: " + str(e)}), 500


@api_bp.route("/assessment/checklist", methods=["POST"])
def build_checklist():
    try:
        data = request.get_json(silent=True) or {}
        results = data.get("results", [])
        chat_gaps = data.get("chat_gaps", [])
        checklist = generate_checklist(results, chat_gaps, user_id=_uid())
        return jsonify({"status": "ok", "checklist": checklist})
    except Exception as e:
        return jsonify({"status": "error", "message": "生成清单失败: " + str(e)}), 500


@api_bp.route("/assessment/checklist", methods=["GET"])
def get_checklist():
    checklist = load_checklist(user_id=_uid())
    if checklist:
        return jsonify({"status": "ok", "checklist": checklist})
    return jsonify({"status": "ok", "checklist": None})


@api_bp.route("/assessment/checklist", methods=["PUT"])
def update_checklist():
    try:
        checklist = request.get_json(silent=True) or {}
        path = save_checklist(checklist, user_id=_uid())
        return jsonify({"status": "ok", "path": path})
    except Exception as e:
        return jsonify({"status": "error", "message": "保存失败: " + str(e)}), 500


@api_bp.route("/assessment/checklist/download", methods=["POST"])
def download_checklist():
    try:
        checklist = request.get_json(silent=True) or {}
        md = _checklist_to_markdown(checklist)
        return jsonify({"status": "ok", "markdown": md, "filename": "knowledge_checklist.md"})
    except Exception as e:
        return jsonify({"status": "error", "message": "下载失败: " + str(e)}), 500


def _checklist_to_markdown(checklist: dict) -> str:
    md = f"# {checklist.get('title', '知识薄弱点清单')}\n\n"
    md += f"> 生成时间: {checklist.get('updated_at', '')}\n\n"
    md += "## 📊 维度总览\n\n"
    md += "| 知识维度 | 掌握程度 | 得分 |\n|---------|---------|------|\n"
    for name, info in checklist.get("dimension_summary", {}).items():
        md += f"| {name} | {info.get('status', '-')} | {info.get('score', '-')} |\n"
    md += "\n"
    weak = checklist.get("weak_points", [])
    if weak:
        md += "## ❌ 薄弱点详情\n\n"
        for i, w in enumerate(weak, 1):
            md += f"### {i}. {w.get('topic', '')}\n\n"
            md += f"- **来源**: {w.get('source', '')}\n"
            md += f"- **严重程度**: {w.get('severity', w.get('level', ''))}\n"
            if w.get('missing_points'):
                md += f"- **遗漏要点**: {', '.join(w['missing_points'])}\n"
            if w.get('suggestion'):
                md += f"- **学习建议**: {w['suggestion']}\n"
            if w.get('evidence'):
                md += f"- **判断依据**: {w['evidence']}\n"
            md += "\n"
    md += "---\n\n"
    md += f"总维度: {checklist.get('total_dimensions', 0)} | 熟练: {checklist.get('strong_count', 0)} | 薄弱: {checklist.get('weak_count', 0)}\n"
    return md


# ========== 推荐文献 API ==========

@api_bp.route("/papers/recommended", methods=["GET"])
def get_recommended_papers():
    try:
        from backend.services.paper_cache import get_cached_papers, save_cached_papers
        limit = request.args.get("limit", 5, type=int)
        force = request.args.get("force", "") == "1"

        if not force:
            cached = get_cached_papers(_uid(), "recommended")
            if cached is not None:
                return jsonify({"status": "ok", "papers": cached[:limit], "count": min(len(cached), limit), "cached": True})

        user_cfg = get_user_config(_uid())
        topics = user_cfg.get("interests", ["LLM agent"])
        all_papers = fetch_weekly_papers(topics=topics, max_per_topic=2)
        all_papers.sort(key=lambda x: x.get("citations", 0), reverse=True)
        save_cached_papers(_uid(), "recommended", all_papers)
        recommended = all_papers[:limit]
        return jsonify({"status": "ok", "papers": recommended, "count": len(recommended), "cached": False})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/papers/videos", methods=["GET"])
def get_video_resources():
    """获取 YouTube 视频学习资源（SerpAPI）"""
    try:
        from backend.agents.fetch_agent import fetch_video_resources
        limit = request.args.get("limit", 5, type=int)
        user_cfg = get_user_config(_uid())
        topics = user_cfg.get("interests", ["LLM agent"])
        videos = fetch_video_resources(topics=topics, max_per_topic=3)
        videos = videos[:limit]
        return jsonify({"status": "ok", "papers": videos, "count": len(videos)})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ========== 每日学习计划 API ==========

@api_bp.route("/plans", methods=["GET"])
def get_plans():
    try:
        date_str = request.args.get("date")
        if date_str:
            plans = load_plans(_uid(), date_str)
            return jsonify({"status": "ok", "date": date_str, "plans": plans})
        else:
            all_plans = load_plans(_uid())
            return jsonify({"status": "ok", "plans": all_plans})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/plans", methods=["POST"])
def create_plan():
    try:
        data = request.get_json(silent=True) or {}
        date_str = data.get("date")
        if not date_str:
            return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400
        plan_data = {
            "title": data.get("title", "新计划"),
            "description": data.get("description", ""),
            "tasks": data.get("tasks", []),
            "estimated_minutes": data.get("estimated_minutes", 30),
            "priority": data.get("priority", "medium"),
            "source": "manual",
        }
        plan = add_plan(_uid(), date_str, plan_data)
        return jsonify({"status": "ok", "plan": plan})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/plans/generate", methods=["POST"])
def generate_plans():
    from flask import Response, stream_with_context
    data = request.get_json(silent=True) or {}
    date_str = data.get("date")
    if not date_str:
        return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400

    uid = _uid()

    def event_stream():
        try:
            for event in generate_ai_plans_stream(uid, date_str):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"

    return Response(
        stream_with_context(event_stream()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@api_bp.route("/plans/<plan_id>", methods=["PUT"])
def update_plan_api(plan_id):
    try:
        data = request.get_json(silent=True) or {}
        date_str = data.get("date")
        if not date_str:
            return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400
        plan = update_plan(_uid(), date_str, plan_id, data)
        if plan:
            return jsonify({"status": "ok", "plan": plan})
        return jsonify({"status": "error", "message": "计划不存在"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/plans/<plan_id>", methods=["DELETE"])
def delete_plan_api(plan_id):
    try:
        data = request.get_json(silent=True) or {}
        date_str = data.get("date")
        if not date_str:
            return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400
        success = delete_plan(_uid(), date_str, plan_id)
        if success:
            return jsonify({"status": "ok"})
        return jsonify({"status": "error", "message": "计划不存在"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ========== 学习总结 API ==========

@api_bp.route("/summaries", methods=["GET"])
def get_summaries():
    try:
        year = request.args.get("year", type=int)
        month = request.args.get("month", type=int)
        date_str = request.args.get("date")
        if date_str:
            summary = get_summary(_uid(), date_str)
            if summary:
                return jsonify({"status": "ok", "summary": summary})
            return jsonify({"status": "ok", "summary": None})
        summaries = list_summaries(_uid(), year=year, month=month)
        return jsonify({"status": "ok", "summaries": summaries, "count": len(summaries)})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/summaries", methods=["POST"])
def create_summary_api():
    try:
        data = request.get_json(silent=True) or {}
        date_str = data.get("date")
        title = data.get("title", "")
        content = data.get("content", "")
        if not date_str:
            return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400
        summary = create_summary(_uid(), date_str, title, content, source="online")
        return jsonify({"status": "ok", "summary": summary})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/summaries/upload", methods=["POST"])
def upload_summary_api():
    try:
        date_str = request.form.get("date")
        if not date_str:
            return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400
        file = request.files.get("file")
        if not file:
            return jsonify({"status": "error", "message": "未找到上传文件"}), 400
        content = file.read().decode("utf-8", errors="replace")
        summary = upload_summary(_uid(), date_str, file.filename, content)
        return jsonify({"status": "ok", "summary": summary})
    except Exception as e:
        return jsonify({"status": "error", "message": "上传失败: " + str(e)}), 500


@api_bp.route("/summaries/<date_str>", methods=["PUT"])
def update_summary_api(date_str):
    try:
        data = request.get_json(silent=True) or {}
        summary = update_summary(_uid(), date_str, data)
        if summary:
            return jsonify({"status": "ok", "summary": summary})
        return jsonify({"status": "error", "message": "总结不存在"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/summaries/<date_str>", methods=["DELETE"])
def delete_summary_api(date_str):
    try:
        success = delete_summary(_uid(), date_str)
        if success:
            return jsonify({"status": "ok"})
        return jsonify({"status": "error", "message": "总结不存在"}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/summaries/<date_str>/download", methods=["GET"])
def download_summary_api(date_str):
    try:
        summary = get_summary(_uid(), date_str)
        if not summary:
            return jsonify({"status": "error", "message": "总结不存在"}), 404
        return jsonify({
            "status": "ok",
            "markdown": summary.get("content", ""),
            "filename": f"summary_{date_str}.md"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ========== 博客园同步 API ==========

@api_bp.route("/cnblogs/config", methods=["GET"])
def get_cnblogs_config_api():
    """获取博客园配置"""
    cfg = get_cnblogs_config(_uid())
    # 不返回 api_token 明文，只返回是否已配置
    has_token = bool(cfg.get("api_token"))
    return jsonify({
        "status": "ok",
        "cnblogs": {
            "username": cfg.get("username", ""),
            "has_token": has_token,
            "blog_url": cfg.get("blog_url", ""),
        },
    })


@api_bp.route("/cnblogs/config", methods=["PUT"])
def save_cnblogs_config_api():
    """保存博客园配置"""
    data = request.get_json(silent=True) or {}
    updates = {}
    if "username" in data:
        updates["username"] = data["username"].strip()
    if "api_token" in data:
        updates["api_token"] = data["api_token"].strip()
    if "blog_url" in data:
        updates["blog_url"] = data["blog_url"].strip()
    if not updates:
        return jsonify({"status": "error", "message": "无更新内容"}), 400
    cfg = save_cnblogs_config(_uid(), updates)
    return jsonify({
        "status": "ok",
        "cnblogs": {
            "username": cfg.get("username", ""),
            "has_token": bool(cfg.get("api_token")),
            "blog_url": cfg.get("blog_url", ""),
        },
    })


@api_bp.route("/cnblogs/test", methods=["POST"])
def test_cnblogs_api():
    """测试博客园连接"""
    result = test_cnblogs_connection(_uid())
    return jsonify({"status": "ok" if result["success"] else "error", **result})


@api_bp.route("/cnblogs/push", methods=["POST"])
def push_to_cnblogs_api():
    """将学习总结推送到博客园"""
    data = request.get_json(silent=True) or {}
    date_str = data.get("date")
    if not date_str:
        return jsonify({"status": "error", "message": "缺少日期参数 date"}), 400

    # 获取学习总结
    summary = get_summary(_uid(), date_str)
    if not summary:
        return jsonify({"status": "error", "message": "该日期暂无学习总结"}), 404

    title = summary.get("title") or f"学习总结 {date_str}"
    content = summary.get("content", "")
    if not content.strip():
        return jsonify({"status": "error", "message": "总结内容为空"}), 400

    # 检查是否已有 cnblogs_post_id（决定新建 or 更新）
    cnblogs_post_id = summary.get("cnblogs_post_id") or data.get("post_id")

    # 自定义分类和标签
    categories = data.get("categories", ["学习总结"])
    tags = data.get("tags", ["AI", "学习笔记"])

    # 访问权限: 0=公开, 1=仅登录用户, 2=只有我
    access = data.get("access", 0)
    if access not in (0, 1, 2):
        access = 0

    result = push_to_cnblogs(
        user_id=_uid(),
        title=title,
        content_md=content,
        post_id=cnblogs_post_id,
        categories=categories,
        tags=tags,
        access=access,
    )

    # 如果推送成功，将 cnblogs_post_id 写回总结元数据
    if result.get("success") and result.get("post_id"):
        update_summary(_uid(), date_str, {"cnblogs_post_id": result["post_id"]})

    return jsonify({"status": "ok" if result.get("success") else "error", **result})


# ========== 热力图 API ==========

@api_bp.route("/heatmap", methods=["GET"])
def get_heatmap():
    try:
        year = request.args.get("year", type=int)
        data = get_heatmap_data(_uid(), year)
        return jsonify({"status": "ok", "year": year or __import__("datetime").datetime.now().year, "heatmap": data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ========== 仪表盘 API ==========

@api_bp.route("/dashboard/weekly-learning", methods=["GET"])
def get_dashboard_weekly_learning():
    try:
        data = aggregate_weekly_learning_data(_uid())
        return jsonify({"status": "ok", "weekly_learning": data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/dashboard/trends", methods=["GET"])
def get_dashboard_trends():
    try:
        n = request.args.get("n", 4, type=int)
        data = get_recent_n_weeks_data(_uid(), min(n, 12))
        return jsonify({"status": "ok", "trends": data, "count": len(data)})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/dashboard/recent-summaries", methods=["GET"])
def get_dashboard_recent_summaries():
    try:
        limit = request.args.get("limit", 5, type=int)
        data = aggregate_weekly_learning_data(_uid())
        previews = data.get("summaries", {}).get("previews", [])
        return jsonify({"status": "ok", "summaries": previews[:limit]})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/dashboard/last-report", methods=["GET"])
def get_dashboard_last_report():
    try:
        reports = load_report_history(user_id=_uid())
        if not reports:
            return jsonify({"status": "ok", "report": None})
        latest = reports[0]
        content = latest.get("content", "")
        preview = content[:500]
        return jsonify({"status": "ok", "report": {
            "filename": latest.get("filename", ""),
            "preview": preview,
            "filepath": latest.get("filepath", ""),
        }})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/dashboard/trending-papers", methods=["GET"])
def get_dashboard_trending_papers():
    """全局热门/最新论文，不限于用户兴趣，覆盖 AI 领域热门方向"""
    try:
        from backend.services.paper_cache import get_cached_papers, save_cached_papers
        limit = request.args.get("limit", 5, type=int)
        force = request.args.get("force", "") == "1"

        if not force:
            cached = get_cached_papers(_uid(), "trending")
            if cached is not None:
                return jsonify({"status": "ok", "papers": cached[:limit], "count": min(len(cached), limit), "cached": True})

        global_topics = [
            "Large Language Model",
            "AI Agent",
            "Retrieval Augmented Generation",
            "Multi-Agent System",
            "Chain of Thought",
        ]
        all_papers = fetch_weekly_papers(topics=global_topics, max_per_topic=3)
        all_papers.sort(key=lambda x: x.get("citations", 0), reverse=True)
        save_cached_papers(_uid(), "trending", all_papers)
        trending = all_papers[:limit]
        return jsonify({"status": "ok", "papers": trending, "count": len(trending), "cached": False})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@api_bp.route("/scheduler/status", methods=["GET"])
def get_scheduler_status():
    try:
        import apscheduler
        return jsonify({
            "status": "ok", "scheduler": "running",
            "schedule": "每周六 18:00 自动生成周报", "has_apscheduler": True,
        })
    except ImportError:
        return jsonify({
            "status": "ok", "scheduler": "disabled", "schedule": "",
            "has_apscheduler": False, "message": "apscheduler 未安装",
        })
