"""
BaseLLM - 抽象基类
统一各种模型的接口语义，底层使用 OpenAI 兼容 HTTP API（requests + RESTful）：
- chat.completions.create        (text / vision / audio-as-chat)
- embeddings.create              (embedding)
- TTS / audio.speech             (audio 转文本)
- /rerank                        (rerank，Cohere/DashScope/Zhipu 兼容)
"""
import requests
from abc import ABC, abstractmethod
from typing import Dict, Any, Generator, Optional
from pathlib import Path


class BaseLLM(ABC):
    """所有模型类型的基础类 - 使用 OpenAI 兼容接口

    model_config 必传字段:
        - name        (str)  实际传递给 OpenAI SDK 的 model 名（例如 'qwen-max'）
        - api_key     (str)  API Key
        - endpoint    (str)  API Base URL，例如 https://dashscope.aliyuncs.com/compatible-mode/v1
        - provider    (str)  provider 标识（alibaba/openai/tencent/local/...）
    可选字段:
        - temperature, max_tokens, top_p, top_k, do_sample, frequency_penalty,
          presence_penalty, enable_deep_thinking, support_image
    """

    def __init__(self, model_config: Dict[str, Any]):
        self.model_name = model_config.get('name', '')
        self.api_key = model_config.get('api_key', '')
        self.endpoint = (model_config.get('endpoint') or '').rstrip('/')
        self.provider = model_config.get('provider', '')

        # 通用推理参数
        self.temperature = model_config.get('temperature', 0.7)
        self.max_tokens = int(model_config.get('max_tokens', 4096) or 4096)
        self.top_p = model_config.get('top_p', 0.9)
        self.top_k = model_config.get('top_k', 20)
        self.do_sample = model_config.get('do_sample', False)
        self.frequency_penalty = model_config.get('frequency_penalty', 0)
        self.presence_penalty = model_config.get('presence_penalty', 0)
        self.enable_deep_thinking = model_config.get('enable_deep_thinking', False)
        self.support_image = model_config.get('support_image', False)

        # 行为开关
        self.support_stream = True
        self.support_messages = True
        self.support_function_calling = False
        self.support_tool_calls = False
        self.enable_thinking = self.enable_deep_thinking

        # 请求超时
        self.timeout = (600, 1200)

    # ────────────────────────────────────────────────
    # 公共方法（抽象）
    # ────────────────────────────────────────────────

    @abstractmethod
    def generate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """生成响应（阻塞）"""
        pass

    @abstractmethod
    def stream_generate(self, prompt: str, **kwargs) -> Generator[Dict[str, Any], None, None]:
        """流式生成响应（生成器，每块返回一条增量）"""
        pass

    def generate_with_messages(self, messages: list, **kwargs) -> Dict[str, Any]:
        """带 messages 的生成（默认包装成 user prompt 调用 generate）"""
        if not messages:
            return {'error': 'messages 不能为空'}
        last_user = next(
            (m for m in reversed(messages) if m.get('role') == 'user'),
            None
        )
        prompt = self._extract_text_content(last_user.get('content', '')) if last_user else ''
        return self.generate(prompt, **kwargs)

    def stream_generate_with_messages(self, messages: list, **kwargs) -> Generator[Dict[str, Any], None, None]:
        """带 messages 的流式生成（默认包装成 user prompt 调用 stream_generate）"""
        if not messages:
            yield {'error': 'messages 不能为空'}
            return
        last_user = next(
            (m for m in reversed(messages) if m.get('role') == 'user'),
            None
        )
        prompt = self._extract_text_content(last_user.get('content', '')) if last_user else ''
        yield from self.stream_generate(prompt, **kwargs)

    def get_model_info(self) -> Dict[str, Any]:
        return {
            'model_name': self.model_name,
            'provider': self.provider,
            'temperature': self.temperature,
            'max_tokens': self.max_tokens,
            'top_p': self.top_p,
            'support_image': self.support_image,
            'enable_deep_thinking': self.enable_deep_thinking,
        }

    # ────────────────────────────────────────────────
    # 公共方法（HTTP）
    # ────────────────────────────────────────────────

    def _build_headers(self) -> Dict[str, str]:
        return {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }

    def _http_post(self, url: str, payload: Dict[str, Any], stream: bool = False) -> requests.Response:
        try:
            resp = requests.post(
                url,
                headers=self._build_headers(),
                json=payload,
                timeout=self.timeout,
                stream=stream
            )
            return resp
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"HTTP 请求失败: {e}")

    @staticmethod
    def _extract_text_content(content) -> str:
        """从 str 或 list-of-parts 中提取纯文本"""
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            texts = [p.get('text', '') for p in content if isinstance(p, dict) and p.get('type') == 'text']
            return '\n'.join(texts)
        return str(content or '')

    @staticmethod
    def _extract_error(response) -> Dict[str, Any]:
        try:
            data = response.json()
        except Exception:
            data = {}
        detail = data.get('error') or data.get('message') or (data if isinstance(data, dict) else {})
        if isinstance(detail, dict):
            detail = detail.get('message') or detail.get('error') or str(detail)
        return {'error': f"HTTP {response.status_code}: {detail or response.text[:300]}"}

    # ────────────────────────────────────────────────
    # 行为标志
    # ────────────────────────────────────────────────

    @property
    def model_info(self) -> Dict[str, Any]:
        return {
            'name': self.model_name,
            'provider': self.provider,
        }
