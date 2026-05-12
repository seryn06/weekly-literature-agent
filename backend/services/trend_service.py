"""行业趋势抓取服务 - 从多个来源获取本周 AI/Agent 领域的行业动态"""
from __future__ import annotations
import json
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime


_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
}


def fetch_industry_trends(topics: list[str] = None, max_results: int = 5) -> list[dict]:
    """
    从多个来源获取本周 AI/Agent 行业动态。
    
    返回:
    [
        {
            "title": "OpenAI 发布 GPT-5...",
            "source": "HuggingFace Blog",
            "url": "https://...",
            "snippet": "摘要内容...",
            "date": "2026-05-08",
            "category": "industry_news" | "tech_breakthrough" | "open_source" | "product_update"
        }
    ]
    """
    if not topics:
        topics = ["AI Agent", "LLM", "large language model", "artificial intelligence"]

    results = []
    seen_titles = set()

    def _dedupe(items):
        unique = []
        for item in items:
            title = item.get("title", "").strip()
            if title and title not in seen_titles:
                seen_titles.add(title)
                unique.append(item)
        return unique

    # ===== 1. Hugging Face Blog 最新文章 =====
    try:
        hf_posts = _fetch_huggingface_blog(topics, max_results)
        results.extend(hf_posts)
    except Exception as e:
        print(f"  ⚠️ HuggingFace Blog 抓取失败: {e}")

    # ===== 2. GitHub Trending AI 仓库 =====
    try:
        gh_trending = _fetch_github_trending_ai(max_results)
        results.extend(gh_trending)
    except Exception as e:
        print(f"  ⚠️ GitHub Trending 抓取失败: {e}")

    # ===== 3. Semantic Scholar 高引新论文（本周） =====
    try:
        ss_trending = _fetch_semantic_scholar_trending(topics, max_results)
        results.extend(ss_trending)
    except Exception as e:
        print(f"  ⚠️ Semantic Scholar Trending 抓取失败: {e}")

    # ===== 4. arXiv 最新热门论文 =====
    try:
        arxiv_trending = _fetch_arxiv_trending(topics, max_results)
        results.extend(arxiv_trending)
    except Exception as e:
        print(f"  ⚠️ arXiv Trending 抓取失败: {e}")

    # 去重 + 排序（按日期）
    results = _dedupe(results)
    results.sort(key=lambda x: x.get("date", ""), reverse=True)

    return results[:max_results * 2]


def _fetch_huggingface_blog(topics: list[str], max_results: int) -> list[dict]:
    """抓取 Hugging Face Blog 最新文章"""
    results = []
    try:
        resp = requests.get(
            "https://huggingface.co/api/blog",
            headers=_HEADERS,
            timeout=10,
        )
        if resp.status_code == 200:
            posts = resp.json()
            for post in posts[:max_results * 2]:
                title = post.get("title", "")
                slug = post.get("slug", "")
                # 过滤 AI/LLM/Agent 相关
                if any(kw.lower() in title.lower() for kw in ["ai", "llm", "agent", "model", "language", "ml", "transformer", "rag", "generation"]):
                    results.append({
                        "title": title,
                        "source": "HuggingFace Blog",
                        "url": f"https://huggingface.co/blog/{slug}",
                        "snippet": post.get("description", title)[:200],
                        "date": post.get("publishedAt", "")[:10],
                        "category": "tech_breakthrough",
                    })
    except Exception:
        pass
    return results[:max_results]


def _fetch_github_trending_ai(max_results: int) -> list[dict]:
    """抓取 GitHub 上 AI/LLM 相关热门仓库"""
    results = []
    try:
        # 使用 GitHub search API 查找最近一周高 star 的 AI 仓库
        since = datetime.now().strftime("%Y-%m-%d")
        resp = requests.get(
            "https://api.github.com/search/repositories",
            params={
                "q": f"AI agent LLM language model created:>2026-01-01",
                "sort": "stars",
                "order": "desc",
                "per_page": max_results,
            },
            headers=_HEADERS,
            timeout=10,
        )
        if resp.status_code == 200:
            data = resp.json()
            for repo in data.get("items", [])[:max_results]:
                results.append({
                    "title": "⭐ " + repo.get("full_name", ""),
                    "source": "GitHub",
                    "url": repo.get("html_url", ""),
                    "snippet": (repo.get("description", "") or "")[:200],
                    "date": repo.get("updated_at", "")[:10],
                    "category": "open_source",
                    "stars": repo.get("stargazers_count", 0),
                })
    except Exception:
        pass
    return results


def _fetch_semantic_scholar_trending(topics: list[str], max_results: int) -> list[dict]:
    """从 Semantic Scholar 获取本周高引论文"""
    results = []
    try:
        # 取第一个话题搜索
        topic = topics[0] if topics else "AI agent"
        resp = requests.get(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={
                "query": topic,
                "limit": max_results,
                "fields": "title,url,citationCount,year,abstract,publicationDate",
                "year": "2026",
            },
            headers=_HEADERS,
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            for paper in data.get("data", []):
                title = paper.get("title", "")
                if title:
                    results.append({
                        "title": title,
                        "source": "Semantic Scholar",
                        "url": paper.get("url", ""),
                        "snippet": (paper.get("abstract", "") or "")[:200],
                        "date": paper.get("publicationDate", "")[:10],
                        "category": "tech_breakthrough",
                        "citations": paper.get("citationCount", 0),
                    })
    except Exception:
        pass
    return results


def _fetch_arxiv_trending(topics: list[str], max_results: int) -> list[dict]:
    """从 arXiv API 获取最新论文"""
    results = []
    try:
        import xml.etree.ElementTree as ET

        query = " OR ".join([f'all:"{t}"' for t in topics[:3]])
        resp = requests.get(
            "http://export.arxiv.org/api/query",
            params={
                "search_query": query,
                "start": 0,
                "max_results": max_results,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
            },
            headers=_HEADERS,
            timeout=15,
        )
        if resp.status_code == 200:
            root = ET.fromstring(resp.text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns):
                title = entry.find("atom:title", ns)
                summary = entry.find("atom:summary", ns)
                link = entry.find("atom:id", ns)
                published = entry.find("atom:published", ns)

                if title is not None:
                    title_text = title.text.strip().replace("\n", " ")
                    results.append({
                        "title": title_text,
                        "source": "arXiv",
                        "url": link.text if link is not None else "",
                        "snippet": (summary.text.strip()[:200] if summary is not None else ""),
                        "date": (published.text[:10] if published is not None else ""),
                        "category": "tech_breakthrough",
                    })
    except Exception:
        pass
    return results
