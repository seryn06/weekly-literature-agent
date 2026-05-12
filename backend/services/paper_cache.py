"""文献缓存服务 - 避免频繁调用外部 API

缓存结构：data/users/{username}/paper_cache.json
{
    "papers": { "topic_hash": { "papers": [...], "fetched_at": "ISO时间" } },
    "trending": { "papers": [...], "fetched_at": "ISO时间" },
    "recommended": { "papers": [...], "fetched_at": "ISO时间" }
}
"""
from __future__ import annotations
import os
import json
import time
from typing import Optional
from backend.services.auth_service import get_user_data_dir

CACHE_FILE = "paper_cache.json"
DEFAULT_TTL = 30 * 60  # 30 分钟


def _cache_path(user_id: str) -> str:
    d = get_user_data_dir(user_id)
    return os.path.join(d, CACHE_FILE)


def _load_cache(user_id: str) -> dict:
    path = _cache_path(user_id)
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_cache(user_id: str, cache: dict):
    path = _cache_path(user_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def _is_expired(fetched_at: str, ttl: int = DEFAULT_TTL) -> bool:
    """检查缓存是否过期"""
    if not fetched_at:
        return True
    try:
        fetched_time = float(fetched_at)
        return (time.time() - fetched_time) > ttl
    except (ValueError, TypeError):
        return True


def get_cached_papers(user_id: str, key: str, ttl: int = DEFAULT_TTL) -> Optional[list]:
    """读取缓存的文献列表，过期或不存在返回 None

    key: "trending" | "recommended" | "search:xxx" 等
    """
    cache = _load_cache(user_id)
    entry = cache.get(key)
    if not entry:
        return None
    if _is_expired(entry.get("fetched_at", ""), ttl):
        return None
    return entry.get("papers", [])


def save_cached_papers(user_id: str, key: str, papers: list[dict]):
    """保存文献到缓存"""
    cache = _load_cache(user_id)
    cache[key] = {
        "papers": papers,
        "fetched_at": str(time.time()),
    }
    _save_cache(user_id, cache)
