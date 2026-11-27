"""
TextModel - 文本模型，OpenAI 兼容 chat.completions.create
"""
import json
import time
from typing import Dict, Any, Generator, Optional
import requests
from .base import BaseLLM


class TextModel(BaseLLM):
    """文本模型，使用 OpenAI 兼容 chat.completions.create API"""

    def __init__(self, model_config: Dict[str, Any]):
        super().__init__(model_config)
        self.support_stream = True

    # ────────────────────────────────────────────────
    # 非流式
    # ────────────────────────────────────────────────
    def generate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        """非流式对话，返回 {'text', 'reasoning', 'usage', ...}"""
        try:
            payload = self._build_payload(prompt, stream=False, **kwargs)
            response = self._http_post(f'{self.endpoint}/chat/completions', payload)
            if response.status_code != 200:
                return self._extract_error(response)
            data = response.json()
            choices = data.get('choices', [])
            if not choices:
                return {'error': '响应中没有 choices'}
            choice = choices[0]
            message = choice.get('message', {})
            text = message.get('content', '') or ''
            reasoning = message.get('reasoning_content', '') or ''
            return {
                'text': text,
                'reasoning': reasoning,
                'finish_reason': choice.get('finish_reason'),
                'usage': data.get('usage', {}),
            }
        except Exception as e:
            return {'error': str(e)}

    # ────────────────────────────────────────────────
    # 流式
    # ────────────────────────────────────────────────
    def stream_generate(self, prompt: str, **kwargs) -> Generator[Dict[str, Any], None, None]:
        payload = self._build_payload(prompt, stream=True, **kwargs)
        response = self._http_post(f'{self.endpoint}/chat/completions', payload, stream=True)
        if response.status_code != 200:
            yield self._extract_error(response)
            return

        # 直接按行读取，避免 resp.iter_lines() 在某些代理下阻塞
        for raw in response.iter_lines():
            if not raw:
                continue
            try:
                line = raw.decode('utf-8')
            except UnicodeDecodeError:
                continue
            line = line.lstrip('\ufeff').strip()
            if not line.startswith('data:'):
                continue
            data_str = line[5:].strip()
            if data_str == '[DONE]':
                yield {'done': True, 'content': '', 'reasoning_content': ''}
                return
            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            choices = chunk.get('choices', [])
            if not choices:
                continue
            delta = choices[0].get('delta', {}) or {}
            content = delta.get('content', '') or ''
            reasoning = delta.get('reasoning_content', '') or ''
            if content or reasoning:
                yield {'content': content, 'reasoning_content': reasoning}

    # ────────────────────────────────────────────────
    # 带 messages 的 chat
    # ────────────────────────────────────────────────
    def generate_with_messages(self, messages: list, **kwargs) -> Dict[str, Any]:
        if not messages:
            return {'error': 'messages 不能为空'}
        payload = self._build_payload_with_messages(messages, stream=False)
        if payload is None:
            return {'error': 'messages 构建失败'}
        response = self._http_post(f'{self.endpoint}/chat/completions', payload)
        if response.status_code != 200:
            return self._extract_error(response)
        data = response.json()
        choices = data.get('choices', [])
        if not choices:
            return {'error': '响应中没有 choices'}
        message = choices[0].get('message', {})
        return {
            'text': message.get('content', '') or '',
            'reasoning': message.get('reasoning_content', '') or '',
            'finish_reason': choices[0].get('finish_reason'),
            'usage': data.get('usage', {}),
        }

    # ────────────────────────────────────────────────
    # 助手
    # ────────────────────────────────────────────────
    def _build_payload(self, prompt: str, stream: bool = False, **kwargs) -> Dict[str, Any]:
        """构造 chat.completions 请求体"""
        temperature = kwargs.get('temperature', self.temperature)
        max_tokens = kwargs.get('max_tokens', self.max_tokens)
        messages = [{'role': 'user', 'content': prompt}]
        payload = {
            'model': self.model_name,
            'messages': messages,
            'temperature': temperature,
            'max_tokens': int(max_tokens) if max_tokens is not None else None,
            'stream': stream,
        }
        self._apply_extreme_settings(payload, stream=stream)
        return {k: v for k, v in payload.items() if v is not None}

    def _build_payload_with_messages(self, messages: list, stream: bool = False, **kwargs) -> Optional[Dict[str, Any]]:
        try:
            if isinstance(messages, str):
                messages = json.loads(messages)
        except Exception:
            return None

        processed_messages = []
        for m in messages:
            new_m = {**m}
            if isinstance(new_m.get('content'), str):
                new_m['content'] = new_m['content']
            elif isinstance(new_m.get('content'), list):
                parts = []
                for p in new_m['content']:
                    if isinstance(p, dict):
                        if p.get('type') == 'image_url' and p.get('image_url', {}).get('url'):
                            url = p['image_url']['url']
                            if url.startswith('data:image'):
                                parts.append(p)
                        elif p.get('type') == 'text' and 'text' in p:
                            parts.append(p)
                        else:
                            parts.append(p)
                    else:
                        parts.append({'type': 'text', 'text': str(p)})
                new_m['content'] = parts
            processed_messages.append(new_m)

        while processed_messages and not self._extract_text_content(processed_messages[-1].get('content', '')) \
                and processed_messages[-1].get('role') == 'assistant':
            processed_messages.pop()
        if not processed_messages or not self._extract_text_content(processed_messages[0].get('content', '')):
            if not processed_messages:
                return None
            if not self._extract_text_content(processed_messages[0].get('content', '')):
                # 首条为空时强制追加 prompt
                processed_messages.insert(0, {'role': 'system', 'content': ''})

        payload = {
            'model': self.model_name,
            'messages': processed_messages,
            'temperature': kwargs.get('temperature', self.temperature),
            'max_tokens': int(kwargs.get('max_tokens', self.max_tokens)),
            'stream': stream,
        }
        self._apply_extreme_settings(payload, stream=stream)
        return {k: v for k, v in payload.items() if v is not None}

    def _apply_extreme_settings(self, payload: Dict[str, Any], stream: bool = False):
        """按 enable_deep_thinking 极端化 reasoning 参数
        - True: 走 'deep_thinking'（强制）或 'thinking'（建议）
        - False: 走 'no_thinking'（强制）或 'disable_thinking'（建议）
        仅当对应当前 provider 时设置；参数名带 ext 表示 provider 私有字段
        """
        if self.enable_deep_thinking:
            if self.provider in ('star', 'dashscope', 'aliyun', 'baidu'):
                payload['ext'] = {'deep_thinking': True}
            elif self.provider in ('deepseek',):
                payload['thinking'] = True
        else:
            if self.provider in ('star', 'dashscope', 'aliyun', 'baidu'):
                payload['ext'] = {'no_thinking': True}
            elif self.provider in ('deepseek',):
                payload['thinking'] = False
