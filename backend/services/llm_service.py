"""LLM 服务层 - 调用 GLM-5 (智谱AI)"""
import json
from typing import Optional, Union
from openai import OpenAI
from backend.config import get_llm_config


def _get_client() -> OpenAI:
    cfg = get_llm_config()
    return OpenAI(api_key=cfg.get("api_key", ""), base_url=cfg.get("base_url", ""))


def call_llm(messages: list, temperature: float = None) -> str:
    """调用 LLM，返回纯文本"""
    cfg = get_llm_config()
    client = _get_client()
    resp = client.chat.completions.create(
        model=cfg.get("model", "glm-5"),
        messages=messages,
        temperature=temperature or cfg.get("temperature", 0.2),
    )
    return (resp.choices[0].message.content or "").strip()


def call_llm_json(messages: list, temperature: float = None) -> Optional[Union[dict, list]]:
    """调用 LLM 并解析 JSON 输出"""
    raw = call_llm(messages, temperature)
    if not raw:
        return None
    text = raw.strip()
    try:
        if "[" in text and text.find("[") < text.find("{"):
            start, end = text.find("["), text.rfind("]") + 1
            return json.loads(text[start:end])
        start, end = text.find("{"), text.rfind("}") + 1
        if start != -1 and end > start:
            return json.loads(text[start:end])
        return json.loads(text)
    except Exception:
        return None