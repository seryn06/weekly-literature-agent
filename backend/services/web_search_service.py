from __future__ import annotations
"""网络搜索服务 - 多源并行搜索学习资源
视频: Bilibili(限定计算机分区) + YouTube
博客: Medium + Dev.to + 掘金 + CSDN + 大厂技术博客
代码: GitHub
"""
import re
import json
import requests
from typing import Optional
from concurrent.futures import ThreadPoolExecutor, as_completed


# ======= Bilibili 配置 =======
_BILIBILI_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Origin": "https://www.bilibili.com",
}
_bilibili_session = None

# B站计算机/技术相关分区 tid
_BILIBILI_TECH_TIDS = [122, 231]  # 122=野生技术协会, 231=计算机技术

# 技术博客站点列表（中文 + 英文）
_BLOG_SITES = [
    # 英文
    ("medium.com", "Medium"),
    ("dev.to", "Dev.to"),
    ("towardsdatascience.com", "Towards Data Science"),
    ("huggingface.co/blog", "Hugging Face Blog"),
    # 中文
    ("juejin.cn", "掘金"),
    ("csdn.net", "CSDN"),
    ("segmentfault.com", "思否"),
    ("infoq.cn", "InfoQ"),
    # 大厂技术博客
    ("tech.meituan.com", "美团技术团队"),
    ("mp.weixin.qq.com", "微信公众号"),
    ("juejin.cn/post", "掘金"),
    ("cloud.tencent.com/developer", "腾讯云开发者"),
    ("developer.aliyun.com", "阿里云开发者"),
    ("z shipiu org/blog", "字节技术博客"),
]


def _get_bilibili_session():
    """获取带 cookie 的 Bilibili session"""
    global _bilibili_session
    if _bilibili_session is not None:
        return _bilibili_session
    import requests as _req
    _bilibili_session = _req.Session()
    _bilibili_session.headers.update({"User-Agent": _BILIBILI_HEADERS["User-Agent"]})
    try:
        _bilibili_session.get("https://www.bilibili.com", timeout=8)
        _bilibili_session.headers.update({
            "Referer": "https://www.bilibili.com",
            "Origin": "https://www.bilibili.com",
            "Accept": "application/json, text/plain, */*",
        })
        print(f"  ✅ Bilibili session 初始化成功")
    except Exception as e:
        print(f"  ⚠️ Bilibili session 初始化失败: {e}")
    return _bilibili_session


# ======= 资源类型搜索 =======

def _search_bilibili(query_zh: str, max_results: int = 2) -> list[dict]:
    """搜索 Bilibili，限定计算机/技术分区，中文关键词"""
    results = []
    try:
        session = _get_bilibili_session()
        # 限定技术分区
        for tid in _BILIBILI_TECH_TIDS:
            if len(results) >= max_results:
                break
            resp = session.get(
                "https://api.bilibili.com/x/web-interface/search/type",
                params={
                    "search_type": "video", "keyword": query_zh,
                    "page_size": max_results, "order": "totalrank", "tid": tid,
                },
                timeout=10,
            )
            resp.raise_for_status()
            items = (resp.json().get("data") or {}).get("result") or []
            for item in items:
                if len(results) >= max_results:
                    break
                # 二次过滤：排除游戏/娱乐等不相关内容
                typename = item.get("typename", "")
                title_raw = item.get("title", "")
                title = re.sub(r'<[^>]+>', '', title_raw).strip()
                tag = item.get("tag", "").lower()

                if _is_offtopic_bilibili(title, typename, tag):
                    continue

                bvid = item.get("bvid", "")
                url = f"https://www.bilibili.com/video/{bvid}" if bvid else ""
                if not url or url in [r["url"] for r in results]:
                    continue

                play = item.get("play", 0)
                likes = item.get("like", 0)
                favorites = item.get("favorites", 0)
                danmaku = item.get("video_review", 0)
                author = item.get("author", "")

                stats = []
                if play: stats.append(f"▶ {_format_count(play)}")
                if likes: stats.append(f"👍 {_format_count(likes)}")
                if favorites: stats.append(f"⭐ {_format_count(favorites)}")
                if danmaku: stats.append(f"💬 {_format_count(danmaku)}")

                snippet = f"UP: {author}" if author else ""
                if stats:
                    snippet += (" | " + " | ".join(stats)) if snippet else " | ".join(stats)

                results.append({
                    "title": title, "url": url, "snippet": snippet,
                    "platform": "Bilibili", "type": "video",
                    "play_count": play, "likes": likes, "favorites": favorites,
                })
    except Exception as e:
        print(f"  ⚠️ Bilibili 搜索失败: {e}")
    return results


def _is_offtopic_bilibili(title: str, typename: str, tag: str) -> bool:
    """过滤 B 站不相关的视频（游戏、娱乐等）"""
    off_typenames = ["单机游戏", "网络游戏", "电子竞技", "手机游戏",
                     "生活", "美食", "动物圈", "汽车", "时尚", "美妆",
                     "影视", "动画", "鬼畜"]
    if typename in off_typenames:
        return True
    # 关键词过滤
    text = (title + " " + tag).lower()
    off_keywords = ["游戏", "攻略", "直播", "英雄联盟", "原神", "王者荣耀",
                    "minecraft", "steam", "搞笑", "吃鸡", "剧本杀",
                    "美妆", "护肤", "穿搭", "宠物", "萌宠",
                    "电影", "动漫", "番剧", "综艺"]
    for kw in off_keywords:
        if kw in text:
            return True
    return False


def _search_youtube(query: str, max_results: int = 2) -> list[dict]:
    """搜索 YouTube 视频"""
    results = []
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            for item in ddgs.text(f"{query} tutorial site:youtube.com", max_results=max_results + 2):
                url = item.get("href", "") or item.get("url", "")
                title = item.get("title", "").strip()
                snippet = item.get("body", "").strip()
                if "youtube.com/watch" in url and title:
                    results.append({
                        "title": _clean_title(title), "url": url,
                        "snippet": snippet[:200],
                        "platform": "YouTube", "type": "video",
                    })
                    if len(results) >= max_results:
                        break
    except Exception as e:
        print(f"  ⚠️ YouTube 搜索失败: {e}")
    return results


def _search_blogs(query_en: str, max_results: int = 3) -> list[dict]:
    """搜索技术博客（多平台并行）"""
    results = []
    seen_urls = set()

    # 选择搜索的站点组合：英文 2 个 + 中文 2 个
    site_groups = [
        ("medium.com", "Medium"),
        ("dev.to", "Dev.to"),
        ("juejin.cn", "掘金"),
        ("csdn.net", "CSDN"),
    ]

    def search_one_site(site, platform):
        site_results = []
        try:
            from ddgs import DDGS
            with DDGS() as ddgs:
                for item in ddgs.text(f"{query_en} site:{site}", max_results=2):
                    url = item.get("href", "") or item.get("url", "")
                    title = item.get("title", "").strip()
                    snippet = item.get("body", "").strip()
                    if title and url:
                        site_results.append({
                            "title": _clean_title(title), "url": url,
                            "snippet": snippet[:200],
                            "platform": platform, "type": "blog",
                        })
        except Exception:
            pass
        return site_results

    with ThreadPoolExecutor(max_workers=min(len(site_groups), 4)) as pool:
        futures = {pool.submit(search_one_site, site, plat): plat for site, plat in site_groups}
        try:
            for future in as_completed(futures, timeout=20):
                try:
                    for r in future.result():
                        if r["url"] not in seen_urls:
                            seen_urls.add(r["url"])
                            results.append(r)
                except Exception:
                    pass
        except TimeoutError:
            # 部分站点超时，收集已完成的结果
            for future, plat in futures.items():
                if future.done():
                    try:
                        for r in future.result():
                            if r["url"] not in seen_urls:
                                seen_urls.add(r["url"])
                                results.append(r)
                    except Exception:
                        pass

    return results[:max_results]


def _search_github(query: str, max_results: int = 1) -> list[dict]:
    """搜索 GitHub 开源项目"""
    results = []
    try:
        resp = requests.get(
            "https://api.github.com/search/repositories",
            params={"q": f"{query} tutorial", "sort": "stars", "per_page": max_results},
            headers={"Accept": "application/vnd.github.v3+json"},
            timeout=10,
        )
        resp.raise_for_status()
        for repo in resp.json().get("items", []):
            results.append({
                "title": f"⭐ {repo.get('full_name', '')} ({repo.get('stargazers_count', 0)} stars)",
                "url": repo.get("html_url", ""),
                "snippet": (repo.get("description") or "")[:200],
                "platform": "GitHub", "type": "code",
            })
    except Exception as e:
        print(f"  ⚠️ GitHub 搜索失败: {e}")
    return results[:max_results]


# ======= 搜索入口 =======

def search_all_resources(query: str, max_results: int = 5) -> list[dict]:
    """
    并行搜索所有资源类型，确保每个计划拿到多种来源。
    Bilibili 用中文关键词，YouTube/博客/GitHub 用英文关键词。
    """
    # 自动构造中文搜索词
    query_zh = _to_chinese_query(query)

    all_resources = []
    seen_urls = set()

    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {
            pool.submit(_search_bilibili, query_zh, 2): "bilibili",
            pool.submit(_search_youtube, query, 2): "youtube",
            pool.submit(_search_blogs, query, 2): "blog",
            pool.submit(_search_github, query, 1): "github",
        }
        try:
            for future in as_completed(futures, timeout=35):
                source = futures[future]
                try:
                    for r in future.result():
                        if r["url"] not in seen_urls:
                            seen_urls.add(r["url"])
                            all_resources.append(r)
                except Exception as e:
                    print(f"  ⚠️ {source} 失败: {e}")
        except TimeoutError:
            # 收集已完成的结果
            for future, source in futures.items():
                if future.done():
                    try:
                        for r in future.result():
                            if r["url"] not in seen_urls:
                                seen_urls.add(r["url"])
                                all_resources.append(r)
                    except Exception:
                        pass

    # 确保来源多样性：每种类型最多保留 2 个
    return _diversify(all_resources, max_results)


def _diversify(resources: list[dict], max_results: int) -> list[dict]:
    """确保结果来自不同平台（每种类型最多2个，避免全是一个来源）"""
    by_type = {"video": [], "blog": [], "code": []}
    for r in resources:
        t = r.get("type", "blog")
        if t in by_type:
            by_type[t].append(r)

    result = []
    # 交替取：video → blog → code → video → blog → ...
    while len(result) < max_results:
        added = False
        for t in ["video", "blog", "code"]:
            items = by_type[t]
            if items and len([r for r in result if r.get("type") == t]) < 2:
                result.append(items.pop(0))
                added = True
                if len(result) >= max_results:
                    break
        if not added:
            break
    return result


def _to_chinese_query(query: str) -> str:
    """将英文搜索词转为更适合 B 站搜索的中文关键词"""
    # 技术关键词英→中映射
    translations = {
        "RAG": "RAG 检索增强生成",
        "retrieval-augmented": "RAG 检索增强",
        "LangChain": "LangChain 大模型",
        "multi-agent": "多智能体 agent",
        "multi agent": "多智能体 agent",
        "agent": "AI Agent 智能体",
        "prompt engineering": "提示词工程",
        "prompt": "提示词工程 AI",
        "reasoning": "推理 大模型",
        "chain-of-thought": "思维链 COT",
        "reinforcement learning": "强化学习",
        "RLHF": "RLHF 人类反馈",
        "fine-tuning": "微调 大模型",
        "LLM": "大语言模型 LLM",
        "large language model": "大语言模型",
        "transformer": "Transformer 模型",
        "tool use": "工具调用 agent",
        "tool-use": "工具调用 agent",
        "code generation": "代码生成 AI",
        "architecture": "系统架构 设计模式",
        "requirements analysis": "需求分析 软件",
        "testing": "测试 软件工程",
        "CrewAI": "CrewAI 多智能体",
        "AutoGen": "AutoGen 多智能体",
        "LangGraph": "LangGraph agent",
    }

    query_lower = query.lower()
    best_match = ""
    best_len = 0
    for eng, chn in translations.items():
        if eng.lower() in query_lower and len(eng) > best_len:
            best_match = chn
            best_len = len(eng)

    if best_match:
        # 用中文替换匹配到的英文部分，保留其他英文
        result = query
        for eng, chn in translations.items():
            if eng.lower() in query_lower:
                result = result.replace(eng, chn)
                break
        return result

    # 没有匹配到，追加 AI/技术 限定词
    return query + " AI 技术教程"


def batch_search_for_plan_topics(topics: list[str], max_per_topic: int = 4) -> dict:
    """为多个学习主题并行搜索资源"""
    all_results = {}

    with ThreadPoolExecutor(max_workers=min(len(topics), 4)) as pool:
        future_to_topic = {
            pool.submit(search_all_resources, topic, max_per_topic): topic
            for topic in topics
        }
        for future in as_completed(future_to_topic, timeout=60):
            topic = future_to_topic[future]
            try:
                all_results[topic] = future.result()
            except Exception as e:
                print(f"  ⚠️ 主题 \"{topic[:30]}\" 搜索失败: {e}")
                all_results[topic] = []

    for topic in topics:
        if topic not in all_results:
            all_results[topic] = []

    total = sum(len(r) for r in all_results.values())
    print(f"  🔍 资源搜索完成: {len(topics)} 个主题, 共 {total} 条资源")
    return all_results


# ======= 旧接口兼容 =======

def batch_search_for_weak_topics(weak_topics: list[str], max_per_topic: int = 3) -> list[dict]:
    all_results = []
    seen_urls = set()
    for topic in weak_topics:
        resources = search_learning_resources(topic, max_results=max_per_topic)
        github = _search_github(topic, max_results=2)
        merged = []
        for r in resources + github:
            if r["url"] not in seen_urls:
                seen_urls.add(r["url"])
                merged.append(r)
        if merged:
            all_results.append({"topic": topic, "resources": merged, "source": "web_search"})
    total = sum(len(r["resources"]) for r in all_results)
    print(f"  🔍 网络搜索完成: {len(all_results)} 个维度, 共 {total} 条资源")
    return all_results


def search_learning_resources(query: str, max_results: int = 5) -> list[dict]:
    results = []
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            for item in ddgs.text(f"{query} tutorial course", max_results=max_results):
                title = item.get("title", "").strip()
                url = item.get("href", "") or item.get("url", "")
                snippet = item.get("body", "").strip()
                if title and url:
                    results.append({"title": _clean_title(title), "url": url, "snippet": snippet[:200]})
        return results[:max_results]
    except Exception as e:
        print(f"  ⚠️ ddgs 搜索失败: {e}")
    return results


# ======= 工具函数 =======

def _clean_title(title: str) -> str:
    for suffix in [" - YouTube", " | Coursera", " - GitHub", " | Medium", " | Dev.to", " | ArXiv"]:
        title = title.replace(suffix, "")
    return title.strip()


def _format_count(n: int) -> str:
    if not isinstance(n, int):
        return str(n)
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    if n >= 1000:
        return f"{n / 1000:.1f}千"
    return str(n)


# ======= 公开别名（保持向后兼容）=======
def search_github_resources(query: str, max_results: int = 3) -> list[dict]:
    return _search_github(query, max_results)
