"""配置管理模块
- 全局配置（LLM、server、serpapi）：config.yaml
- 用户配置（interests、level、direction）：data/users/{username}/config.json
"""
import os
import json
import yaml

_CONFIG = None
_USER_CONFIGS = {}  # 内存缓存

def load_config(config_path: str = None) -> dict:
    global _CONFIG
    if config_path is None:
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "config.yaml"
        )
    if os.path.isfile(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            _CONFIG = yaml.safe_load(f)
    else:
        _CONFIG = _default_config()
    return _CONFIG

def get_config() -> dict:
    global _CONFIG
    if _CONFIG is None:
        _CONFIG = load_config()
    return _CONFIG

def get_serpapi_key() -> str:
    """获取 SerpAPI 密钥"""
    return os.environ.get("SERPAPI_KEY", get_config().get("serpapi", {}).get("key", ""))


def get_llm_config() -> dict:
    return get_config().get("llm", {})

def get_server_config() -> dict:
    return get_config().get("server", {})

def _default_user_config() -> dict:
    """新用户的默认配置模板（来自 config.yaml 的 user 段）"""
    return get_config().get("user", {
        "name": "研究生",
        "research_direction": "AI Agent 与大语言模型应用",
        "knowledge_level": "进阶",
        "papers_read": 0,
        "interests": ["LLM agent", "multi-agent system", "RAG"],
    })


def _user_config_path(user_id: str) -> str:
    """获取用户配置文件路径"""
    try:
        from backend.services.auth_service import get_user_data_dir
        d = get_user_data_dir(user_id)
    except Exception:
        d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "data", "users", user_id)
        os.makedirs(d, exist_ok=True)
    return os.path.join(d, "config.json")


def get_user_config(user_id: str = None) -> dict:
    """获取用户配置。如果传入 user_id 则读取该用户的独立配置，否则读全局默认。"""
    if not user_id:
        return _default_user_config()

    # 内存缓存
    if user_id in _USER_CONFIGS:
        return _USER_CONFIGS[user_id]

    path = _user_config_path(user_id)
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            _USER_CONFIGS[user_id] = cfg
            return cfg
        except Exception:
            pass

    # 首次访问：用默认模板创建
    cfg = dict(_default_user_config())
    _save_user_config_file(user_id, cfg)
    _USER_CONFIGS[user_id] = cfg
    return cfg


def save_user_config(user_id: str, updates: dict) -> dict:
    """更新用户配置（合并），返回更新后的完整配置"""
    cfg = get_user_config(user_id)
    cfg.update(updates)
    _save_user_config_file(user_id, cfg)
    _USER_CONFIGS[user_id] = cfg
    return cfg


def _save_user_config_file(user_id: str, cfg: dict):
    path = _user_config_path(user_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def _default_config() -> dict:
    return {
        "llm": {
            "api_key": os.environ.get("DASHSCOPE_API_KEY", ""),
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "model": "qwen3-32b",
            "temperature": 0.2,
        },
        "user": {
            "name": "研究生",
            "research_direction": "AI Agent 与大语言模型应用",
            "knowledge_level": "进阶",
            "papers_read": 0,
            "interests": ["LLM agent", "multi-agent system", "RAG"],
        },
        "server": {"host": "0.0.0.0", "port": 5000, "debug": True},
    }
