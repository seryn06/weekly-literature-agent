"""用户认证服务 - 注册、登录、会话管理"""
from __future__ import annotations
import json
import os
import re
import uuid
import hashlib
from datetime import datetime

# 用户数据存储路径
DATA_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data"
)
USERS_FILE = os.path.join(DATA_DIR, "users.json")
TOKENS_FILE = os.path.join(DATA_DIR, "tokens.json")

SECRET_KEY = "weekly-lit-agent-secret-2026"


def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)


def _load_users() -> dict:
    """加载用户数据 {username: {id, username, password_hash, salt, created_at}}"""
    _ensure_data_dir()
    if os.path.isfile(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_users(users: dict):
    _ensure_data_dir()
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, ensure_ascii=False, indent=2)


def _load_tokens() -> dict:
    """加载 token -> user info 映射"""
    _ensure_data_dir()
    if os.path.isfile(TOKENS_FILE):
        with open(TOKENS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_tokens(tokens: dict):
    _ensure_data_dir()
    with open(TOKENS_FILE, "w", encoding="utf-8") as f:
        json.dump(tokens, f, ensure_ascii=False, indent=2)


def _hash_password(password: str, salt: str) -> str:
    """使用 SHA256 + salt 哈希密码"""
    return hashlib.sha256((salt + password + SECRET_KEY).encode()).hexdigest()


def _generate_token() -> str:
    """生成随机 token"""
    return uuid.uuid4().hex + uuid.uuid4().hex


def _safe_dirname(username: str) -> str:
    """
    将用户名转为安全的目录名。
    只保留字母、数字、中文、下划线和连字符，其余替换为下划线。
    """
    safe = re.sub(r'[^\w\u4e00-\u9fff\-]', '_', username.strip())
    return safe if safe else "user"


def get_user_data_dir(user_id: str, username: str = None) -> str:
    """
    获取用户专属数据目录。
    优先用 username 作为目录名（直观），如果没提供则回退到 user_id。
    目录结构: data/users/{username}/
    """
    if username:
        dirname = _safe_dirname(username)
    else:
        # 回退：从 users.json 查找 username
        users = _load_users()
        for uname, info in users.items():
            if info["id"] == user_id:
                dirname = _safe_dirname(uname)
                break
        else:
            dirname = user_id  # 最终回退

    user_dir = os.path.join(DATA_DIR, "users", dirname)
    os.makedirs(user_dir, exist_ok=True)
    # 确保子目录存在
    for sub in ["plans", "summaries", "reports"]:
        os.makedirs(os.path.join(user_dir, sub), exist_ok=True)
    return user_dir


def _is_valid_username(username: str) -> bool:
    """检查用户名是否合法（只允许字母、数字、中文、下划线、连字符）"""
    return bool(re.match(r'^[\w\u4e00-\u9fff\-]{2,20}$', username))


def register(username: str, password: str) -> dict:
    """
    注册新用户
    """
    if not username or not username.strip():
        return {"success": False, "message": "用户名不能为空"}
    if not password or len(password) < 4:
        return {"success": False, "message": "密码至少 4 个字符"}

    username = username.strip()

    if len(username) > 20:
        return {"success": False, "message": "用户名最多 20 个字符"}
    if not _is_valid_username(username):
        return {"success": False, "message": "用户名只能包含字母、数字、中文、下划线和连字符"}

    users = _load_users()

    if username in users:
        return {"success": False, "message": "用户名已存在"}

    # 创建用户
    salt = uuid.uuid4().hex[:16]
    user_id = uuid.uuid4().hex[:12]
    user = {
        "id": user_id,
        "username": username,
        "password_hash": _hash_password(password, salt),
        "salt": salt,
        "created_at": datetime.now().isoformat(),
    }
    users[username] = user
    _save_users(users)

    # 创建以用户名命名的数据目录
    get_user_data_dir(user_id, username)

    return {"success": True, "user": {"id": user_id, "username": username}}


def login(username: str, password: str) -> dict:
    """
    用户登录
    """
    if not username or not password:
        return {"success": False, "message": "用户名和密码不能为空"}

    username = username.strip()
    users = _load_users()

    if username not in users:
        return {"success": False, "message": "用户名或密码错误"}

    user = users[username]
    password_hash = _hash_password(password, user["salt"])
    if password_hash != user["password_hash"]:
        return {"success": False, "message": "用户名或密码错误"}

    # 生成 token，同时记录 username 以便后续查找目录
    token = _generate_token()
    tokens = _load_tokens()
    tokens[token] = {
        "user_id": user["id"],
        "username": user["username"],
        "created_at": datetime.now().isoformat(),
    }
    _save_tokens(tokens)

    return {
        "success": True,
        "token": token,
        "user": {"id": user["id"], "username": user["username"]},
    }


def verify_token(token: str) -> dict | None:
    """验证 token，返回用户信息或 None"""
    if not token:
        return None
    tokens = _load_tokens()
    if token not in tokens:
        return None
    return tokens[token]


def logout(token: str) -> bool:
    """登出，删除 token"""
    tokens = _load_tokens()
    if token in tokens:
        del tokens[token]
        _save_tokens(tokens)
        return True
    return False


def get_user_by_id(user_id: str) -> dict | None:
    """根据 user_id 获取用户信息"""
    users = _load_users()
    for username, user in users.items():
        if user["id"] == user_id:
            return {"id": user["id"], "username": username}
    return None


def update_username(token: str, user_id: str, new_username: str) -> dict:
    """
    修改用户的登录用户名。
    同步更新 users.json（key 和内部的 username）以及 tokens.json。
    """
    if not new_username or not new_username.strip():
        return {"success": False, "message": "用户名不能为空"}
    new_username = new_username.strip()

    if len(new_username) > 20:
        return {"success": False, "message": "用户名最多 20 个字符"}
    if not _is_valid_username(new_username):
        return {"success": False, "message": "用户名只能包含字母、数字、中文、下划线和连字符"}

    users = _load_users()

    # 找到旧用户名
    old_username = None
    for uname, info in users.items():
        if info["id"] == user_id:
            old_username = uname
            break

    if not old_username:
        return {"success": False, "message": "用户不存在"}

    if new_username == old_username:
        return {"success": True, "user": {"id": user_id, "username": new_username}}

    # 检查新用户名是否已被占用
    if new_username in users:
        return {"success": False, "message": "该用户名已被占用"}

    # 迁移 users.json：旧 key → 新 key
    user_data = users.pop(old_username)
    user_data["username"] = new_username
    users[new_username] = user_data
    _save_users(users)

    # 更新 tokens.json 中的 username
    tokens = _load_tokens()
    if token in tokens:
        tokens[token]["username"] = new_username
        _save_tokens(tokens)

    return {"success": True, "user": {"id": user_id, "username": new_username}}
