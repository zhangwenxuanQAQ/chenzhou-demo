"""
VisionModel - 视觉模型，OpenAI 兼容 chat.completions.create + image_url
"""
import base64
from typing import Dict, Any, Generator, List, Optional
from .base import BaseLLM


class VisionModel(BaseLLM):
    """视觉模型，使用 OpenAI 兼容接口，content 为 parts 数组（type: text / image_url）"""

    def __init__(self, model_config: Dict[str, Any]):
        super().__init__(model_config)
        self.support_image = True  # vision 模型默认支持图片
        self.support_stream = True

    # ────────────────────────────────────────────────
    # 非流式
    # ────────────────────────────────────────────────
    def generate(self, prompt: str, **kwargs) -> Dict[str, Any]:
        try:
            payload = self._build_payload(prompt, stream=False, **kwargs)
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
        except Exception as e:
            return {'error': str(e)}

    # ────────────────────────────────────────────────
    # 流式（视觉模型常用场景）
    # ────────────────────────────────────────────────
    def stream_generate(self, prompt: str, **kwargs) -> Generator[Dict[str, Any], None, None]:
        payload = self._build_payload(prompt, stream=True, **kwargs)
        response = self._http_post(f'{self.endpoint}/chat/completions', payload, stream=True)
        if response.status_code != 200:
            yield self._extract_error(response)
            return
        import json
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
        """构造视觉模型的 chat.completions 请求体
        可选 kwargs:
          - image        (str base64 或 file)
          - image_base64 (str base64)
          - image_url    (str URL 或 data URL)
        """
        temperature = kwargs.get('temperature', self.temperature)
        max_tokens = kwargs.get('max_tokens', self.max_tokens)
        content: List[Dict[str, Any]] = [{'type': 'text', 'text': prompt}]

        # 收集所有图片部分
        image_parts = []
        if kwargs.get('image'):
            image_parts.append(kwargs['image'])
        if kwargs.get('image_base64'):
            base64_str = kwargs['image_base64']
            if not base64_str.startswith('data:'):
                base64_str = f'data:image/jpeg;base64,{base64_str}'
            image_parts.append(base64_str)
        if kwargs.get('image_url'):
            image_parts.append(kwargs['image_url'])

        for img in image_parts:
            if img.startswith('data:'):
                url = img
            elif img.startswith('http') or img.startswith('https'):
                url = img
            else:
                # 当既不是 base64 也不是 URL，尝试读为 base64
                try:
                    with open(img, 'rb') as f:
                        b64 = base64.b64encode(f.read()).decode('utf-8')
                    url = f'data:image/jpeg;base64,{b64}'
                except Exception:
                    continue
            content.append({'type': 'image_url', 'image_url': {'url': url}})

        payload = {
            'model': self.model_name,
            'messages': [{'role': 'user', 'content': content}],
            'temperature': temperature,
            'max_tokens': int(max_tokens) if max_tokens is not None else None,
            'stream': stream,
        }
        return {k: v for k, v in payload.items() if v is not None}

    def _build_payload_with_messages(self, messages: list, stream: bool = False, **kwargs) -> Optional[Dict[str, Any]]:
        import json
        if isinstance(messages, str):
            try:
                messages = json.loads(messages)
            except Exception:
                return None
        payload = {
            'model': self.model_name,
            'messages': messages,
            'temperature': kwargs.get('temperature', self.temperature),
            'max_tokens': int(kwargs.get('max_tokens', self.max_tokens)),
            'stream': stream,
        }
        return {k: v for k, v in payload.items() if v is not None}
