"""LLM configuration management for Mahjong AI"""

import json
import os
from typing import Dict, Optional

CONFIG_PATH = os.path.expanduser("~/.mahjong_llm_config.json")

LLM_PRESETS: Dict[str, Dict] = {
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "qwen": {
        "name": "通义千问",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-turbo",
    },
    "glm": {
        "name": "智谱GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
    },
    "custom": {
        "name": "自定义",
        "base_url": "",
        "model": "",
    },
}

PRESET_KEYS = ["deepseek", "qwen", "glm", "custom"]


def load_config() -> Dict:
    """Load LLM config from disk"""
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "provider": "deepseek",
        "api_key": "",
        "base_url": "",
        "model": "",
    }


def save_config(config: Dict) -> None:
    """Save LLM config to disk"""
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)


def get_effective_config(config: Dict) -> Dict:
    """Resolve config: use preset defaults if custom values are empty"""
    provider = config.get("provider", "deepseek")
    preset = LLM_PRESETS.get(provider, LLM_PRESETS["deepseek"])
    return {
        "api_key": config.get("api_key", ""),
        "base_url": config.get("base_url") or preset["base_url"],
        "model": config.get("model") or preset["model"],
        "provider": provider,
        "name": preset["name"],
    }


def test_connection(config: Dict) -> tuple:
    """Test LLM API connection. Returns (success: bool, message: str)"""
    effective = get_effective_config(config)
    if not effective["api_key"]:
        return (False, "API Key 未设置")
    if not effective["base_url"]:
        return (False, "Base URL 未设置")
    if not effective["model"]:
        return (False, "模型名称未设置")

    try:
        import requests
        url = f"{effective['base_url'].rstrip('/')}/chat/completions"
        resp = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {effective['api_key']}",
                "Content-Type": "application/json",
            },
            json={
                "model": effective["model"],
                "messages": [{"role": "user", "content": "你好，请回复OK"}],
                "max_tokens": 10,
                "temperature": 0,
            },
            timeout=15,
        )
        if resp.status_code == 200:
            data = resp.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            return (True, f"连接成功: {content[:30]}")
        else:
            err = resp.json().get("error", {}).get("message", resp.text[:100])
            return (False, f"错误({resp.status_code}): {err}")
    except ImportError:
        return (False, "缺少 requests 库，请运行: pip3 install requests")
    except Exception as e:
        return (False, f"连接失败: {e}")
