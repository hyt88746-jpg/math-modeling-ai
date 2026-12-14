"""OpenAI 兼容的 Chat Completions 客户端。

只依赖 requests。换服务商只需改环境变量：
- MM_API_KEY   API 密钥（必填，mock 模式除外）
- MM_BASE_URL  接口地址，默认 https://api.openai.com/v1
               DeepSeek 示例：https://api.deepseek.com
- MM_MODEL     模型名，默认 gpt-4o-mini
               DeepSeek 示例：deepseek-chat
"""

from __future__ import annotations

import os

import requests

DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_MODEL = "gpt-4o-mini"


class LLMError(RuntimeError):
    """LLM 调用失败（配置缺失、网络错误、接口返回错误等）。"""


class LLMClient:
    """最小化的 OpenAI 兼容客户端，只做一件事：chat。"""

    def __init__(self, api_key: str, base_url: str = DEFAULT_BASE_URL,
                 model: str = DEFAULT_MODEL, timeout: int = 180) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> "LLMClient":
        api_key = os.environ.get("MM_API_KEY", "").strip()
        if not api_key:
            raise LLMError(
                "未检测到环境变量 MM_API_KEY。\n"
                "请先设置 API 密钥，例如（Linux/macOS）：\n"
                "  export MM_API_KEY=\"你的密钥\"\n"
                "  export MM_BASE_URL=\"https://api.deepseek.com\"   # 用 DeepSeek 时\n"
                "  export MM_MODEL=\"deepseek-chat\"                  # 用 DeepSeek 时\n"
                "如果只是想先体验流程、还没有密钥，可以加 --mock 参数运行演示模式：\n"
                "  python -m mmai run examples/example_problem.md --mock"
            )
        return cls(
            api_key=api_key,
            base_url=os.environ.get("MM_BASE_URL", DEFAULT_BASE_URL).strip() or DEFAULT_BASE_URL,
            model=os.environ.get("MM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        )

    def chat(self, system: str, user: str) -> str:
        """发送一轮对话，返回助手回复文本。"""
        url = f"{self.base_url}/chat/completions"
        try:
            resp = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": 0.3,
                },
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise LLMError(f"连接 LLM 接口失败（{url}）：{exc}") from exc

        if resp.status_code != 200:
            snippet = resp.text[:500]
            raise LLMError(
                f"LLM 接口返回错误 HTTP {resp.status_code}（模型 {self.model}）：\n{snippet}\n"
                "请检查 MM_API_KEY / MM_BASE_URL / MM_MODEL 是否正确、账户余额是否充足。"
            )

        try:
            return resp.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"LLM 接口返回了无法解析的响应：{resp.text[:500]}") from exc
