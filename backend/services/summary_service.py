"""学习总结服务 - CRUD + 文件上传/下载（支持多用户）"""
from __future__ import annotations
import json
import os
import uuid
from datetime import datetime
from backend.services.auth_service import get_user_data_dir


def _summaries_dir(user_id: str) -> str:
    d = os.path.join(get_user_data_dir(user_id), "summaries")
    os.makedirs(d, exist_ok=True)
    return d


def _ensure_dir(user_id: str):
    os.makedirs(_summaries_dir(user_id), exist_ok=True)


def _load_index(user_id: str) -> dict:
    """加载总结索引（date -> summary metadata）"""
    _ensure_dir(user_id)
    index_path = os.path.join(_summaries_dir(user_id), "_index.json")
    if os.path.isfile(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_index(user_id: str, index: dict):
    """保存总结索引"""
    _ensure_dir(user_id)
    index_path = os.path.join(_summaries_dir(user_id), "_index.json")
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)


def _summary_md_file(user_id: str, date_str: str) -> str:
    """获取指定日期的 md 文件路径"""
    return os.path.join(_summaries_dir(user_id), f"{date_str}.md")


def list_summaries(user_id: str, year: int = None, month: int = None) -> list:
    """获取总结列表，支持按年/月筛选"""
    index = _load_index(user_id)
    results = []
    for date_str, meta in sorted(index.items(), reverse=True):
        if year:
            d_parts = date_str.split("-")
            if len(d_parts) >= 1 and int(d_parts[0]) != year:
                continue
            if month and len(d_parts) >= 2 and int(d_parts[1]) != month:
                continue
        results.append({"date": date_str, **meta})
    return results


def get_summary(user_id: str, date_str: str) -> dict | None:
    """获取指定日期的总结内容"""
    index = _load_index(user_id)
    if date_str not in index:
        return None
    md_path = _summary_md_file(user_id, date_str)
    content = ""
    if os.path.isfile(md_path):
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read()
    return {
        "date": date_str,
        "content": content,
        **index[date_str]
    }


def create_summary(user_id: str, date_str: str, title: str, content: str, source: str = "online") -> dict:
    """创建学习总结"""
    _ensure_dir(user_id)
    summary_id = f"summary_{date_str}_{uuid.uuid4().hex[:6]}"
    now = datetime.now().isoformat()

    meta = {
        "id": summary_id,
        "title": title,
        "source": source,
        "created_at": now,
        "updated_at": now,
    }

    md_path = _summary_md_file(user_id, date_str)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(content)

    index = _load_index(user_id)
    index[date_str] = meta
    _save_index(user_id, index)

    return {"date": date_str, "content": content, **meta}


def update_summary(user_id: str, date_str: str, updates: dict) -> dict | None:
    """更新学习总结"""
    index = _load_index(user_id)
    if date_str not in index:
        return None

    meta = index[date_str]
    if "title" in updates:
        meta["title"] = updates["title"]
    if "content" in updates:
        md_path = _summary_md_file(user_id, date_str)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(updates["content"])
    # 支持更新 cnblogs_post_id
    if "cnblogs_post_id" in updates:
        meta["cnblogs_post_id"] = updates["cnblogs_post_id"]
    meta["updated_at"] = datetime.now().isoformat()
    index[date_str] = meta
    _save_index(user_id, index)

    content = ""
    md_path = _summary_md_file(user_id, date_str)
    if os.path.isfile(md_path):
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read()

    return {"date": date_str, "content": content, **meta}


def delete_summary(user_id: str, date_str: str) -> bool:
    """删除学习总结"""
    index = _load_index(user_id)
    if date_str not in index:
        return False

    del index[date_str]
    _save_index(user_id, index)

    md_path = _summary_md_file(user_id, date_str)
    if os.path.isfile(md_path):
        os.remove(md_path)
    return True


def upload_summary(user_id: str, date_str: str, filename: str, content: str) -> dict:
    """上传 md 文件作为学习总结"""
    title = filename.replace(".md", "").replace(".markdown", "")
    if not title:
        title = f"学习总结 {date_str}"
    return create_summary(user_id, date_str, title, content, source="upload")


def get_heatmap_data(user_id: str, year: int = None) -> dict:
    """聚合热力图数据：统计每天的学习活动强度"""
    if year is None:
        year = datetime.now().year

    heatmap = {}
    data_dir = get_user_data_dir(user_id)

    # 统计每日计划活动
    plans_dir = os.path.join(data_dir, "plans")
    if os.path.isdir(plans_dir):
        for fname in os.listdir(plans_dir):
            if not fname.endswith(".json"):
                continue
            d = fname.replace(".json", "")
            d_year = int(d.split("-")[0]) if "-" in d else 0
            if d_year != year:
                continue
            path = os.path.join(plans_dir, fname)
            with open(path, "r", encoding="utf-8") as f:
                plans = json.load(f)
            total = len(plans)
            completed = sum(1 for p in plans if p.get("status") == "completed")
            heatmap[d] = heatmap.get(d, {})
            heatmap[d]["plans_count"] = total
            heatmap[d]["completed_count"] = completed

    # 统计每日总结活动
    index = _load_index(user_id)
    for date_str, meta in index.items():
        d_year = int(date_str.split("-")[0]) if "-" in date_str else 0
        if d_year != year:
            continue
        md_path = _summary_md_file(user_id, date_str)
        word_count = 0
        if os.path.isfile(md_path):
            with open(md_path, "r", encoding="utf-8") as f:
                word_count = len(f.read())
        heatmap[date_str] = heatmap.get(date_str, {})
        heatmap[date_str]["summary_words"] = word_count
        heatmap[date_str]["has_summary"] = True

    # 计算每日综合分数
    for d, info in heatmap.items():
        score = 0
        score += info.get("plans_count", 0) * 1
        score += info.get("completed_count", 0) * 2
        if info.get("has_summary"):
            score += 2
        score += min(info.get("summary_words", 0) // 200, 3)
        info["total_score"] = score

    return heatmap
