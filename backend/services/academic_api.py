from __future__ import annotations
"""学术 API 服务层 - 对应本项目 rag.py 中 fetch_tc_symbol_doi_info() 等 API 调用

数据源：
  - Semantic Scholar (免费，无需 key)
  - arXiv (免费，无需 key)
  - SerpAPI Google Scholar (需要 SERPAPI_KEY)
  - SerpAPI YouTube (需要 SERPAPI_KEY)
"""
import os
import requests
import feedparser
from datetime import datetime, timedelta


def _get_serpapi_key() -> str:
    """获取 SerpAPI 密钥，未配置则返回空字符串"""
    try:
        from backend.config import get_serpapi_key
        return get_serpapi_key()
    except Exception:
        return os.environ.get("SERPAPI_KEY", "")


# ======= 领域限定：只在 AI / 计算机科学范围内搜索 =======

# arXiv 计算机科学子分类（覆盖 AI、NLP、ML、多智能体等）
_ARXIV_CS_CATEGORIES = [
    "cs.AI",   # Artificial Intelligence
    "cs.CL",   # Computation and Language (NLP)
    "cs.LG",   # Machine Learning
    "cs.MA",   # Multiagent Systems
    "cs.IR",   # Information Retrieval
    "cs.SE",   # Software Engineering
    "cs.CV",   # Computer Vision
    "cs.RO",   # Robotics
    "cs.HC",   # Human-Computer Interaction
    "cs.CY",   # Computers and Society
]


def _is_ai_domain_paper(title: str, abstract: str) -> bool:
    """安全网：兜底过滤，防止漏网的非 CS 论文"""
    text = (title + " " + (abstract or "")).lower()
    offtopic_flags = [
        "quantum", "qubit", "superconducting",
        "catalyst", "polymer", "nanoparticle",
        "clinical trial", "pathology", "pharmacology",
        "gravitational wave", "dark matter", "neutrino",
    ]
    # 只有在不包含任何 AI 关键词的前提下，出现了明确不相关领域的标志才过滤
    ai_flags = [
        "language model", "llm", "agent", "transformer", "neural network",
        "machine learning", "deep learning", "nlp", "artificial intelligence",
        "prompt", "reasoning", "generation", "embedding", "fine-tun",
        "reinforcement learning", "classification", "token",
    ]
    has_ai = any(kw in text for kw in ai_flags)
    has_offtopic = any(kw in text for kw in offtopic_flags)
    if has_offtopic and not has_ai:
        return False
    return True


def filter_ai_papers(papers: list[dict]) -> list[dict]:
    """安全网过滤（兜底）"""
    filtered = [p for p in papers if _is_ai_domain_paper(p.get("title", ""), p.get("abstract", ""))]
    removed = len(papers) - len(filtered)
    if removed > 0:
        print(f"  🔍 兜底过滤: 移除 {removed} 篇非 AI/CS 领域论文")
    return filtered


def fetch_semantic_scholar(topic: str, max_results: int = 5) -> list[dict]:
    """从 Semantic Scholar 获取最新论文，限定 Computer Science 领域"""
    try:
        params = {
            "query": topic,
            "limit": max_results,
            "fields": "title,year,citationCount,url,externalIds,abstract,publicationDate,authors,journal,publicationVenue,fieldsOfStudy",
            # 🔑 核心：限定领域为 Computer Science
            "fieldsOfStudy": "Computer Science",
        }
        resp = requests.get(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params=params, timeout=30,
        )
        resp.raise_for_status()
        data = resp.json().get("data", [])
        papers = []
        for p in data:
            if not p.get("title"):
                continue
            # 提取作者列表
            authors = []
            for a in (p.get("authors") or []):
                name = a.get("name", "")
                if name:
                    authors.append(name)
            # 提取期刊/发表场所
            journal_name = ""
            j = p.get("journal") or {}
            if j and j.get("name"):
                journal_name = j["name"]
            if not journal_name:
                pv = p.get("publicationVenue") or {}
                if pv and pv.get("name"):
                    journal_name = pv["name"]
            papers.append({
                "title": p["title"],
                "doi": (p.get("externalIds") or {}).get("DOI"),
                "abstract": p.get("abstract", ""),
                "year": str(p.get("year", "")),
                "publicationDate": p.get("publicationDate", ""),
                "authors": authors,
                "journal": journal_name,
                "citations": p.get("citationCount", 0),
                "url": p.get("url", ""),
                "source": "semantic_scholar",
            })
        return papers
    except Exception as e:
        print(f"Semantic Scholar error: {e}")
        return []


def fetch_arxiv(topic: str, max_results: int = 5) -> list[dict]:
    """从 arXiv 获取最新预印本，限定计算机科学分类"""
    try:
        # 🔑 核心：构建限定 cs.* 分类的搜索查询
        # 格式: (all:topic) AND (cat:cs.AI OR cat:cs.CL OR ...)
        cat_query = " OR ".join(_ARXIV_CS_CATEGORIES)
        search_query = f"(all:{topic}) AND ({cat_query})"

        resp = requests.get(
            "http://export.arxiv.org/api/query",
            params={"search_query": search_query, "sortBy": "submittedDate",
                    "sortOrder": "descending", "max_results": max_results},
            timeout=30,
        )
        feed = feedparser.parse(resp.text)
        papers = []
        for entry in feed.entries:
            # 提取作者
            authors = []
            for a in (entry.get("authors") or []):
                name = a.get("name", "")
                if name:
                    authors.append(name)
            # 提取发表日期
            published = entry.get("published", "")
            papers.append({
                "title": entry.get("title", "").replace("\n", " ").strip(),
                "doi": None,
                "arxiv_id": entry.id.split("/")[-1] if entry.get("id") else None,
                "abstract": entry.get("summary", ""),
                "year": published[:4] if published else "",
                "publicationDate": published[:10] if published else "",
                "authors": authors,
                "journal": "arXiv preprint",
                "citations": 0,
                "url": entry.get("id", ""),
                "source": "arxiv",
            })
        return papers
    except Exception as e:
        print(f"arXiv error: {e}")
        return []


def fetch_classic_papers(topic: str, max_results: int = 5) -> list[dict]:
    """获取经典高引论文（fallback策略），限定 Computer Science 领域"""
    try:
        resp = requests.get(
            "https://api.semanticscholar.org/graph/v1/paper/search",
            params={
                "query": topic, "limit": max_results * 3,
                "fields": "title,year,citationCount,url,externalIds,abstract,authors,journal,publicationVenue,fieldsOfStudy",
                # 🔑 核心：限定领域为 Computer Science
                "fieldsOfStudy": "Computer Science",
            },
            timeout=30,
        )
        data = resp.json().get("data", [])
        papers = []
        for p in sorted(data, key=lambda x: x.get("citationCount", 0), reverse=True):
            if not p.get("title"):
                continue
            authors = []
            for a in (p.get("authors") or []):
                name = a.get("name", "")
                if name:
                    authors.append(name)
            journal_name = ""
            j = p.get("journal") or {}
            if j and j.get("name"):
                journal_name = j["name"]
            if not journal_name:
                pv = p.get("publicationVenue") or {}
                if pv and pv.get("name"):
                    journal_name = pv["name"]
            papers.append({
                "title": p["title"],
                "doi": (p.get("externalIds") or {}).get("DOI"),
                "abstract": p.get("abstract", ""),
                "year": str(p.get("year", "")),
                "authors": authors,
                "journal": journal_name,
                "citations": p.get("citationCount", 0),
                "url": p.get("url", ""),
                "source": "semantic_scholar_classic",
            })
            if len(papers) >= max_results:
                break
        return papers
    except Exception as e:
        print(f"Classic papers error: {e}")
        return []


# ============================================================
# SerpAPI 数据源
# ============================================================

def fetch_serpapi_scholar(topic: str, max_results: int = 5) -> list[dict]:
    """通过 SerpAPI Google Scholar 获取学术论文，需要 SERPAPI_KEY 环境变量"""
    api_key = _get_serpapi_key()
    if not api_key:
        return []
    try:
        import re
        params = {
            "engine": "google_scholar",
            "q": topic + " AI machine learning",
            "num": max_results,
            "hl": "en",
            "api_key": api_key,
        }
        resp = requests.get(
            "https://serpapi.com/search",
            params=params, timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        results = data.get("organic_results", [])
        papers = []
        for r in results:
            if not r.get("title"):
                continue
            abstract = ""
            snippet = r.get("snippet", "")
            pub_info = r.get("publication_info", {})
            if isinstance(pub_info, dict):
                abstract = pub_info.get("summary", snippet)
            else:
                abstract = snippet
            authors = []
            year = ""
            summary_str = pub_info.get("summary", "") if isinstance(pub_info, dict) else ""
            if summary_str:
                parts = summary_str.split(" - ")
                if parts:
                    authors = [a.strip() for a in parts[0].split(",") if a.strip()]
                year_match = re.search(r"\b(19|20)\d{2}\b", summary_str)
                if year_match:
                    year = year_match.group()
            cited_by = r.get("inline_links", {}).get("cited_by", {})
            citations = cited_by.get("total", 0) if isinstance(cited_by, dict) else 0
            url = r.get("link", "")
            resource = r.get("resources", [{}])
            pdf_link = resource[0].get("link", "") if resource else ""
            paper = {
                "title": r["title"],
                "abstract": abstract,
                "year": year,
                "authors": authors[:5],
                "citations": citations,
                "url": url or "https://scholar.google.com",
                "source": "google_scholar",
            }
            if pdf_link:
                paper["pdf_url"] = pdf_link
            papers.append(paper)
        print(f"  SerpAPI Scholar: '{topic}' -> {len(papers)} 篇")
        return papers
    except Exception as e:
        print(f"SerpAPI Scholar error: {e}")
        return []


def fetch_serpapi_youtube(topic: str, max_results: int = 5) -> list[dict]:
    """通过 SerpAPI YouTube 获取相关视频资源，需要 SERPAPI_KEY 环境变量"""
    api_key = _get_serpapi_key()
    if not api_key:
        return []
    try:
        import re
        params = {
            "engine": "youtube",
            "search_query": topic + " AI tutorial explained",
            "num": max_results,
            "api_key": api_key,
        }
        resp = requests.get(
            "https://serpapi.com/search",
            params=params, timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        results = data.get("video_results", [])
        videos = []
        for r in results:
            if not r.get("title"):
                continue
            duration = r.get("length", "") or r.get("duration", "")
            channel = r.get("channel", {})
            channel_name = channel.get("name", "") if isinstance(channel, dict) else str(channel)
            views_str = r.get("views", "")
            views = 0
            if isinstance(views_str, (int, float)):
                views = int(views_str)
            elif isinstance(views_str, str):
                num_match = re.search(r"[\d,]+", views_str)
                if num_match:
                    views = int(num_match.group().replace(",", ""))
            videos.append({
                "title": r["title"],
                "abstract": (r.get("description", "") or "")[:300],
                "year": "",
                "authors": [channel_name] if channel_name else [],
                "citations": views,
                "url": r.get("link", ""),
                "source": "youtube",
                "duration": duration,
                "channel": channel_name,
                "views": views,
            })
        print(f"  SerpAPI YouTube: '{topic}' -> {len(videos)} 条")
        return videos
    except Exception as e:
        print(f"SerpAPI YouTube error: {e}")
        return []


def dedupe_papers(papers: list[dict]) -> list[dict]:
    """去重 - 对应本项目 rag.py 的 dedupe_preserve_order"""
    seen = set()
    unique = []
    for p in papers:
        key = p.get("doi") or p.get("arxiv_id") or p.get("title")
        if key and key not in seen:
            seen.add(key)
            unique.append(p)
    return unique
