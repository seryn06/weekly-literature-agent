from __future__ import annotations
"""Agent 1: 文献获取 - 区分兴趣搜索和薄弱点定向搜索"""
from backend.services.academic_api import (
    fetch_semantic_scholar, fetch_arxiv, fetch_classic_papers, dedupe_papers,
    filter_ai_papers,
    fetch_serpapi_scholar, fetch_serpapi_youtube,
)
from backend.config import get_user_config


def fetch_weekly_papers(
    topics: list[str] = None,
    weak_topics: list[str] = None,
    max_per_topic: int = 5,
) -> list[dict]:
    """
    获取本周最新文献，区分来源：
    - search_purpose="interest": 用户兴趣关键词搜索的文献
    - search_purpose="weak_topic": 测评薄弱维度定向搜索的文献

    返回的每篇论文都有 search_purpose 和 search_keyword 字段。
    """
    if not topics:
        topics = get_user_config().get("interests", ["LLM agent"])

    all_papers = []  # 汇总用（去重）
    interest_papers = []
    weak_papers = []

    # ① 常规搜索：按用户兴趣关键词（Semantic Scholar + arXiv）
    for topic in topics:
        ss = fetch_semantic_scholar(topic, max_results=max_per_topic)
        ar = fetch_arxiv(topic, max_results=max_per_topic)
        for p in ss + ar:
            p["search_purpose"] = "interest"
            p["search_keyword"] = topic
            interest_papers.append(p)

    # ①+ SerpAPI 补充搜索：Google Scholar（需要 SERPAPI_KEY）
    for topic in topics[:3]:
        gs = fetch_serpapi_scholar(topic, max_results=3)
        for p in gs:
            p["search_purpose"] = "interest"
            p["search_keyword"] = topic
            interest_papers.append(p)

    # ② 定向搜索：根据测评薄弱维度补充论文
    if weak_topics:
        print(f"  🎯 根据测评薄弱维度定向搜索: {weak_topics}")
        for weak in weak_topics:
            ss = fetch_semantic_scholar(weak, max_results=3)
            ar = fetch_arxiv(weak, max_results=3)
            for p in ss + ar:
                p["search_purpose"] = "weak_topic"
                p["search_keyword"] = weak
                weak_papers.append(p)

    # 去重（优先保留兴趣搜索的，薄弱点搜索的如果重复则跳过）
    all_papers = interest_papers + weak_papers
    all_papers = dedupe_papers(all_papers)

    # 领域过滤：移除量子物理、化学、生物等不相关论文
    all_papers = filter_ai_papers(all_papers)

    # 统计
    interest_count = sum(1 for p in all_papers if p.get("search_purpose") == "interest")
    weak_count = sum(1 for p in all_papers if p.get("search_purpose") == "weak_topic")
    print(f"  -> 兴趣文献: {interest_count} 篇 | 薄弱点文献: {weak_count} 篇")

    # Fallback: 无新文献则推荐经典高引文献
    if not all_papers:
        print("⚠️ 无最新文献，推荐经典文献...")
        for topic in topics[:3]:
            papers = fetch_classic_papers(topic, max_results=3)
            for p in papers:
                p["search_purpose"] = "interest"
                p["search_keyword"] = topic
            all_papers.extend(papers)
        all_papers = dedupe_papers(all_papers)

    return all_papers


def fetch_video_resources(topics: list[str] = None, max_per_topic: int = 3) -> list[dict]:
    """获取 YouTube 视频学习资源（通过 SerpAPI）"""
    if not topics:
        topics = get_user_config().get("interests", ["LLM agent"])
    videos = []
    for topic in topics[:3]:
        yt = fetch_serpapi_youtube(topic, max_results=max_per_topic)
        for v in yt:
            v["search_purpose"] = "video_resource"
            v["search_keyword"] = topic
            videos.append(v)
    videos = dedupe_papers(videos)
    print(f"  -> 视频资源: {len(videos)} 条")
    return videos
